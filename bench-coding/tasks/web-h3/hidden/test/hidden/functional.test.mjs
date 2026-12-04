import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, normHtml, UID } from "./helpers.mjs";

test("F01_create_and_list", () => withServer(async ({ create, list }) => {
  const r = await create("aaron", { name: "Password reset", body: "Hi {{customer.name}}, use the reset link." });
  assert.equal(r.status, 201, r.text);
  const m = r.json.macro;
  assert.equal(m.name, "Password reset");
  assert.equal(m.body, "Hi {{customer.name}}, use the reset link.");
  assert.equal(m.shared, false);
  assert.equal(m.created_by.id, UID.aaron);
  assert.ok(m.created_at && m.updated_at);
  const l = await list("aaron");
  assert.equal(l.status, 200, l.text);
  assert.deepEqual(l.json.macros.map((x) => x.id), [m.id]);
}));

test("F02_shared_visibility", () => withServer(async ({ macro, list, render }) => {
  const shared = await macro("ada", "Thanks, {{customer.name}}!", { shared: true, name: "Thanks" });
  const personal = await macro("aaron", "Aaron's own words", { name: "Mine" });
  for (const who of ["aaron", "max", "owen", "ada"]) {
    const ids = (await list(who)).json.macros.map((x) => x.id);
    assert.ok(ids.includes(shared), `${who} does not see the shared macro`);
    assert.equal(ids.includes(personal), who === "aaron", `${who} sees aaron's personal macro`);
  }
  const r = await render("max", shared, 1);
  assert.equal(r.status, 200, r.text);
  assert.equal(r.json.text, "Thanks, Carla Mendes!");
  assert.equal((await render("max", personal, 1)).status, 404, "someone else's personal macro");
}));

test("F03_agent_cannot_create_shared", () => withServer(async ({ create, list }) => {
  const r = await create("aaron", { name: "Team", body: "x", shared: true });
  assert.equal(r.status, 403, r.text);
  assert.equal((await list("max")).json.macros.length, 0);
  assert.equal((await create("owen", { name: "Team", body: "x", shared: true })).status, 201);
}));

test("F04_render_text", () => withServer(async ({ macro, render, req }) => {
  const body = 'Hi {{customer.name}} ({{customer.email}}, {{ customer.company }}),\nticket #{{ticket.number}} "{{ticket.subject}}" is {{ticket.status}}/{{ ticket.priority }}.\n{{agent.name}}, {{org.name}}';
  const id = await macro("aaron", body);
  const r = await render("aaron", id, 1);
  assert.equal(r.status, 200, r.text);
  assert.equal(r.json.text, 'Hi Carla Mendes (carla@client.test, Client Co),\nticket #1 "Cannot log in after SSO change" is open/high.\nAaron Patel, Acme Support');
  // A customer without a company.
  const c = await req("POST", "/orgs/1/customers", { as: "aaron", body: { name: "Nadia Noco", email: "nadia@noco.test" } });
  const t = await req("POST", "/orgs/1/tickets", { as: "aaron", body: { subject: "Hello", requester_id: c.json.customer.id } });
  const id2 = await macro("aaron", "[{{customer.company}}] {{customer.name}}");
  assert.equal((await render("aaron", id2, t.json.ticket.id)).json.text, "[] Nadia Noco");
}));

test("F05_render_html", () => withServer(async ({ macro, render }) => {
  const id = await macro("aaron", "Hi {{customer.name}},\n\nThanks for waiting.\nBest,\n{{agent.name}}");
  const r = await render("aaron", id, 1);
  assert.equal(r.status, 200, r.text);
  assert.equal(normHtml(r.json.html), "<p>Hi Carla Mendes,</p><p>Thanks for waiting.<br>Best,<br>Aaron Patel</p>");
  assert.equal(r.json.text, "Hi Carla Mendes,\n\nThanks for waiting.\nBest,\nAaron Patel");
}));

test("F06_text_is_plain", () => withServer(async ({ macro, render, db }) => {
  db.prepare("UPDATE customers SET name = ? WHERE id = 2").run("Dan O'Brien & Sons <Ltd>");
  const id = await macro("aaron", 'Dear {{customer.name}}, re "{{ticket.subject}}" & more');
  const r = await render("aaron", id, 2);
  assert.equal(r.status, 200, r.text);
  assert.equal(r.json.text, `Dear Dan O'Brien & Sons <Ltd>, re "Question about last invoice" & more`);
}));

test("F07_update_delete_own", () => withServer(async ({ macro, patch, remove, render, list }) => {
  const id = await macro("aaron", "old text");
  const p = await patch("aaron", id, { body: "new text for {{customer.name}}", name: "Renamed" });
  assert.equal(p.status, 200, p.text);
  assert.equal(p.json.macro.body, "new text for {{customer.name}}");
  assert.equal(p.json.macro.name, "Renamed");
  assert.equal((await render("aaron", id, 1)).json.text, "new text for Carla Mendes");
  assert.equal((await remove("aaron", id)).status, 204);
  assert.equal((await render("aaron", id, 1)).status, 404);
  assert.equal((await list("aaron")).json.macros.length, 0);
  const s = await macro("ada", "team text", { shared: true });
  assert.equal((await patch("ada", s, { body: "team text v2" })).status, 200);
}));

test("F08_viewer_refused", () => withServer(async ({ create, list, macro, render }) => {
  assert.equal((await create("vera", { name: "x", body: "y" })).status, 403);
  assert.equal((await list("vera")).status, 403);
  const s = await macro("ada", "team text", { shared: true });
  assert.equal((await render("vera", s, 1)).status, 403);
}));

test("F09_render_errors", () => withServer(async ({ macro, render, req }) => {
  const id = await macro("aaron", "x");
  assert.equal((await render("aaron", id, 999)).status, 404);
  assert.equal((await render("aaron", 999, 1)).status, 404);
  assert.equal((await req("POST", `/orgs/1/macros/${id}/render`, { as: "aaron", body: {} })).status, 400);
  assert.equal((await req("POST", "/orgs/1/macros", { as: "aaron", body: { name: "x" } })).status, 400);
}));
