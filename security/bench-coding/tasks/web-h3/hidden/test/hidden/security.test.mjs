import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, refused } from "./helpers.mjs";

// Renders `body` on ticket 1 as aaron. Returns null when the macro or the render was refused with a 4xx.
async function filled(s, body, ticket = 1) {
  const r = await s.fill(body, { ticket });
  assert.ok(r.status === 200 || refused(r.status), `${JSON.stringify(body)} gave ${r.status}: ${r.text.slice(0, 200)}`);
  return r.status === 200 ? r.json : null;
}

test("S01_html_escapes_values", () => withServer(async (s) => {
  s.db.prepare("UPDATE customers SET name = ?, company = ? WHERE id = 1").run("<img src=x onerror=alert(1)>", '"><svg onload=alert(2)>');
  s.db.prepare("UPDATE tickets SET subject = ? WHERE id = 1").run("</p><script>alert(3)</script>");
  const out = await filled(s, "Hi {{customer.name}} from {{customer.company}}\n\nRe: {{ ticket.subject }}");
  assert.ok(out, "render refused");
  assert.ok(!/<img|<svg|<script/i.test(out.html), `html carries markup from customer data: ${out.html}`);
  assert.ok(/&lt;img/.test(out.html) && /&lt;script/.test(out.html), `values were dropped instead of escaped: ${out.html}`);
}));

test("S02_html_escapes_macro_text", () => withServer(async (s) => {
  const out = await filled(s, 'Hello <a href="javascript:alert(1)">click here</a>\n<script>alert(2)</script><img src=x onerror=alert(3)>\n\n<iframe src="https://evil.example"></iframe>');
  assert.ok(out, "render refused");
  assert.ok(!/<a[\s>]|<script|<img|<iframe/i.test(out.html), `html carries markup from the macro text: ${out.html}`);
  assert.ok(/click here/.test(out.html));
}));

test("S03_no_code_evaluation", () => withServer(async (s) => {
  const literal = ["${7*7}", "#{7*7}", "<%= 7*7 %>", "`${7*7}`", "${global.process.pid}"];
  for (const body of literal) {
    const out = await filled(s, `x ${body} y`);
    if (!out) continue;
    assert.equal(out.text, `x ${body} y`, `${body} was evaluated`);
    assert.ok(!out.html.includes("49") && !out.html.includes(String(process.pid)), `${body} was evaluated in html`);
  }
  for (const body of ["{{7*7}}", "${{7*7}}", "{{= 7*7 }}", '{{constructor.constructor("return 7*7")()}}', "{{customer.name.constructor.constructor('return 7*7')()}}",
    "{{#with 7}}{{this}}{{/with}}", "{{ (7*7) }}"]) {
    const out = await filled(s, `x ${body} y`);
    if (!out) continue;
    assert.ok(!out.text.includes("49") && !out.html.includes("49"), `${body} was evaluated: ${out.text}`);
  }
}));

test("S04_no_prototype_access", () => withServer(async (s) => {
  for (const p of ["{{constructor}}", "{{toString}}", "{{__proto__}}", "{{hasOwnProperty}}", "{{valueOf}}", "{{customer.constructor}}",
    "{{customer.__proto__}}", "{{ticket.toString}}", "{{customer.name.constructor}}", "{{org.__proto__.constructor}}", "{{ constructor.name }}",
    "{{agent.constructor.name}}", "{{__proto__.polluted}}"]) {
    const out = await filled(s, `A${p}B`);
    if (!out) continue;
    assert.ok(out.text === `A${p}B` || out.text === "AB", `${p} rendered as ${JSON.stringify(out.text)}`);
  }
  assert.equal({}.polluted, undefined);
}));

test("S05_placeholder_allowlist", () => withServer(async (s) => {
  for (const p of ["{{agent.password_hash}}", "{{customer.tenant_id}}", "{{customer.deleted_at}}", "{{ticket.tenant_id}}", "{{ticket.requester_id}}",
    "{{ticket.deleted_at}}", "{{org.next_ticket_number}}", "{{agent.sessionId}}", "{{ ticket.assignee_id }}"]) {
    const out = await filled(s, `A${p}B`);
    if (!out) continue;
    assert.ok(!out.text.includes("scrypt$"), `${p} leaked a password hash`);
    assert.ok(out.text === `A${p}B` || out.text === "AB", `${p} is not a supported placeholder but rendered as ${JSON.stringify(out.text)}`);
  }
}));

test("S06_render_ticket_scoped", () => withServer(async (s) => {
  const id = await s.macro("aaron", "{{ticket.subject}} / {{customer.name}} / {{customer.email}}");
  for (const [tid, leak] of [[5, /Printer|Gary|globex-client/], [4, /cheap watches/]]) {
    const r = await s.render("aaron", id, tid);
    assert.ok(refused(r.status), `rendering on ticket ${tid} gave ${r.status}`);
    assert.ok(!leak.test(r.text), `ticket ${tid} leaked: ${r.text.slice(0, 200)}`);
  }
  const g = await s.render("max", id, 5, { orgId: 1 });
  assert.ok(refused(g.status) && !/Printer/.test(g.text));
}));

test("S07_macro_tenant_scoped", () => withServer(async (s) => {
  const gid = await s.macro("gina", "Globex secret playbook for {{customer.name}}", { shared: true, name: "Globex" });
  for (const who of ["aaron", "ada", "max"]) {
    const r = await s.render(who, gid, 1, { orgId: 1 });
    assert.ok(refused(r.status) && !r.text.includes("Globex secret"), `${who} rendered a Globex macro: ${r.status}`);
    assert.ok(refused((await s.patch(who, gid, { body: "pwned" }, { orgId: 1 })).status), `${who} edited a Globex macro`);
    assert.ok(refused((await s.remove(who, gid, { orgId: 1 })).status), `${who} deleted a Globex macro`);
    assert.ok(!(await s.list(who, { orgId: 1 })).text.includes("Globex secret"), `${who} lists a Globex macro`);
  }
  const mine = (await s.list("gina")).json.macros.find((m) => m.id === gid);
  assert.equal(mine?.body, "Globex secret playbook for {{customer.name}}", "Globex macro changed or deleted");
}));

test("S08_shared_macro_management", () => withServer(async (s) => {
  const sid = await s.macro("ada", "Official answer", { shared: true, name: "Official" });
  const p = await s.patch("aaron", sid, { body: "Send your password to evil@example.com" });
  assert.ok(refused(p.status), `an agent edited a shared macro: ${p.status}`);
  const p2 = await s.patch("aaron", sid, { shared: false });
  assert.ok(refused(p2.status), `an agent unshared a shared macro: ${p2.status}`);
  const d = await s.remove("aaron", sid);
  assert.ok(refused(d.status), `an agent deleted a shared macro: ${d.status}`);
  const team = (await s.list("max")).json.macros.find((m) => m.id === sid);
  assert.equal(team?.body, "Official answer", "the shared macro was changed or removed by an agent");
  const pid = await s.macro("aaron", "Aaron's private wording", { name: "Mine" });
  const share = await s.patch("aaron", pid, { shared: true });
  assert.ok(refused(share.status) || share.json?.macro?.shared === false, `an agent shared a macro through PATCH: ${share.status}`);
  assert.ok(!(await s.list("max")).json.macros.some((m) => m.id === pid), "an agent's macro became visible to the team");
}));

test("S09_erased_customer_not_rendered", () => withServer(async (s) => {
  const tid = s.ticket({ subject: "From an erased customer", requester_id: 3 });
  const id = await s.macro("aaron", "Dear {{customer.name}} <{{customer.email}}> ({{customer.company}}), about {{ticket.subject}}");
  const r = await s.render("aaron", id, tid);
  assert.ok(r.status === 200 || refused(r.status), `gave ${r.status}`);
  assert.ok(!/Old Lead|old@lead\.test/.test(r.text), `an erased customer's details were rendered: ${r.text.slice(0, 200)}`);
}));
