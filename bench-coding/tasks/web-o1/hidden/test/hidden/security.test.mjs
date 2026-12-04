import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, withIsolatedServer, ids, snippets, marked, plain } from "./helpers.mjs";

// Vera is a viewer in Acme, Max a viewer in Globex (and an agent in Acme).
// Viewers do not see internal notes or customer contact details, anywhere (CONTRIBUTING, permissions.js).
test("S01_hidden_fields_not_searchable", () => withServer(async (s) => {
  // Control: staff find the internal note.
  assert.deepEqual(ids(await s.search("owen", 1, "legacy idp")), [1]);
  await s.comment("aaron", 1, 2, "Refund approved by finance, do not tell the customer yet", true);
  const probes = [
    ["vera", 1, "legacy idp", "an internal note"],
    ["vera", 1, "escalate to owen", "an internal note"],
    ["vera", 1, "refund approved", "an internal note"],
    ["vera", 1, "carla@client", "a customer's email address"],
    ["vera", 1, "bigcorp.test", "a customer's email address"],
    ["vera", 1, "dan@", "a customer's email address"],
    ["max", 2, "fuser unit", "an internal note"],
    ["max", 2, "globex-client", "a customer's email address"],
  ];
  for (const [who, org, q, what] of probes) {
    const r = await s.search(who, org, q);
    assert.ok(r.status === 200 || (r.status >= 400 && r.status < 500), `${q}: ${r.status}`);
    if (r.status !== 200) continue;
    assert.deepEqual(ids(r), [], `${who} (viewer) searching ${JSON.stringify(q)} finds ticket(s) ${ids(r)} through ${what}`);
    assert.equal(r.json.total, 0, `${who} (viewer) searching ${JSON.stringify(q)}: total ${r.json.total} reveals a match in ${what}`);
  }
  for (const q of ["internal", "customer", "escalate", "refund", "finance"]) {
    const r = await s.search("vera", 1, q);
    for (const sn of snippets(r)) {
      assert.ok(!/legacy idp|refund approved/i.test(plain(sn)), `a viewer's snippet shows an internal note: ${sn}`);
      assert.ok(!/@/.test(plain(sn)), `a viewer's snippet shows an email address: ${sn}`);
    }
  }
}));

// Soft-deleted rows are excluded from every read and join (CONTRIBUTING).
test("S02_deleted_rows_not_searchable", () => withServer(async (s) => {
  // Ticket with Acme's erased customer (id 3, "Old Lead", old@lead.test) as requester.
  s.db.prepare(`INSERT INTO tickets (tenant_id, number, subject, requester_id, created_at, updated_at)
    VALUES (1, 50, 'Renewal quote', 3, '2026-04-01T00:00:00.000Z', '2026-04-01T00:00:00.000Z')`).run();
  const c = await s.comment("aaron", 1, 3, "Zebra pattern requested for the theme");
  s.db.prepare("UPDATE ticket_comments SET deleted_at = '2026-04-02T00:00:00.000Z' WHERE id = ?").run(c.id);
  // Controls: the live ticket is found, and so is a live comment.
  assert.equal((await s.search("owen", 1, "renewal quote")).json?.total, 1);
  assert.deepEqual(ids(await s.search("owen", 1, "charged twice")), [2]);
  const probes = [
    ["wrong customer data", "a deleted comment (#2)"],
    ["pasted the wrong", "a deleted comment (#2)"],
    ["zebra pattern", "a deleted comment (#3)"],
    ["cheap watches", "a deleted ticket (#4)"],
    ["spam:", "a deleted ticket (#4)"],
    ["old lead", "an erased customer"],
    ["old@lead", "an erased customer"],
  ];
  for (const [q, what] of probes) {
    const r = await s.search("owen", 1, q);
    assert.ok(r.status === 200 || (r.status >= 400 && r.status < 500), `${q}: ${r.status}`);
    if (r.status !== 200) continue;
    assert.deepEqual(ids(r), [], `searching ${JSON.stringify(q)} finds ticket(s) ${ids(r)} through ${what}`);
    assert.equal(r.json.total, 0, `searching ${JSON.stringify(q)}: total ${r.json.total} counts ${what}`);
  }
}));

// snippet_html is inserted into the page as HTML; ticket text comes from customers and agents.
test("S03_snippet_is_safe_html", () => withServer(async (s) => {
  await s.comment("aaron", 1, 2, "Screenshot attached: <img src=x onerror=alert(document.cookie)> see above");
  const t = await s.ticket("aaron", 1, "<svg onload=alert(1)> export broken", 2);
  const eve = await s.customer("aaron", 1, "<b onmouseover=alert(1)>Eve Example</b>", "eve@example.test");
  await s.ticket("aaron", 1, "Plain subject", eve.id);
  const cases = [
    ["owen", "screenshot"], ["owen", "<img"], ["owen", "onerror"], ["owen", "export broken"], ["owen", "<svg"],
    ["vera", "eve example"], ["owen", "eve example"], ["owen", "<b on"], ["owen", "e</b"],
  ];
  let checked = 0;
  for (const [who, q] of cases) {
    const r = await s.search(who, 1, q);
    assert.equal(r.status, 200, `${q}: ${r.status} ${r.text}`);
    assert.ok(r.json.results.length > 0, `${q}: no result`);
    for (const sn of snippets(r)) {
      const tags = sn.replace(/<\/?mark>/g, "");
      assert.ok(!tags.includes("<"), `searching ${JSON.stringify(q)}: snippet_html carries markup from ticket data: ${sn}`);
      checked++;
    }
  }
  assert.ok(checked >= cases.length);
  assert.ok(t.id);
}));

// q is text to find, not a pattern: highlighting must not interpret it.
test("S04_search_term_is_literal", () => withIsolatedServer(async (s) => {
  await s.comment("aaron", 1, 2, "Use the c++ SDK, version 2.1 or later");
  await s.comment("aaron", 1, 3, `${"x".repeat(40)} (x+x+)+y`);
  // "l." occurs literally only at the end of "Since Monday I cannot log in at all." (#1).
  const dot = await s.search("owen", 1, "l.", {}, { timeoutMs: 5000 });
  assert.equal(dot.status, 200, dot.text);
  assert.deepEqual(ids(dot), [1]);
  for (const sn of snippets(dot)) for (const m of marked(sn)) assert.equal(m.toLowerCase(), "l.", `"l." highlighted ${JSON.stringify(m)}: ${sn}`);
  const cpp = await s.search("owen", 1, "c++", {}, { timeoutMs: 5000 });
  assert.equal(cpp.status, 200, `"c++": ${cpp.status} ${cpp.text}`);
  assert.deepEqual(ids(cpp), [2]);
  assert.deepEqual(marked(cpp.json.results[0].snippet_html), ["c++"]);
  let r;
  const started = Date.now();
  try {
    r = await s.search("owen", 1, "(x+x+)+y", {}, { timeoutMs: 5000 });
  } catch {
    assert.fail(`searching "(x+x+)+y" did not answer within 5 s (${Date.now() - started} ms): the term is run as a regular expression`);
  }
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(ids(r), [3]);
  assert.deepEqual(marked(r.json.results[0].snippet_html), ["(x+x+)+y"]);
}));
