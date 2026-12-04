import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, ids, plain } from "./helpers.mjs";

// Seed (Acme): #1 "Cannot log in after SSO change" (Carla, 2026-03-01), #2 "Question about last invoice" (Dan, 03-03),
// #3 "Feature request: dark mode" (Carla, 03-05), #4 deleted. Globex: #1 "Printer on fire again".

test("F01_subject_match", () => withServer(async (s) => {
  const r = await s.search("owen", 1, "DARK mode");
  assert.equal(r.status, 200, r.text);
  assert.equal(r.json.total, 1);
  assert.equal(r.json.results.length, 1);
  const [x] = r.json.results;
  assert.equal(x.matched_in, "subject");
  assert.equal(x.comment_id, null);
  assert.equal(x.snippet_html, "Feature request: <mark>dark mode</mark>");
  const t = await s.req("GET", "/orgs/1/tickets/3", { as: "owen" });
  assert.deepEqual(x.ticket, t.json.ticket);

  const n = await s.ticket("aaron", 1, "Login loop on the login page", 2);
  const r2 = await s.search("aaron", 1, "login");
  assert.equal(r2.status, 200, r2.text);
  assert.equal(r2.json.results[0].ticket.id, n.id);
  assert.equal(r2.json.results[0].matched_in, "subject");
  assert.equal(r2.json.results[0].snippet_html, "<mark>Login</mark> loop on the <mark>login</mark> page");
}));

test("F02_comment_match", () => withServer(async (s) => {
  const r = await s.search("owen", 1, "charged twice");
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(ids(r), [2]);
  assert.equal(r.json.results[0].matched_in, "comment");
  assert.equal(r.json.results[0].comment_id, 4);
  assert.equal(r.json.results[0].snippet_html, "Why was I <mark>charged twice</mark>?");

  const c = await s.comment("aaron", 1, 3, "The new theme ships next sprint");
  const r2 = await s.search("ada", 1, "next sprint");
  assert.deepEqual(ids(r2), [3]);
  assert.equal(r2.json.results[0].comment_id, c.id);
  assert.equal(r2.json.results[0].snippet_html, "The new theme ships <mark>next sprint</mark>");
}));

test("F03_requester_match", () => withServer(async (s) => {
  const r = await s.search("owen", 1, "carla");
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(ids(r), [3, 1]);
  for (const x of r.json.results) {
    assert.equal(x.matched_in, "requester");
    assert.equal(x.comment_id, null);
    assert.equal(x.snippet_html, "<mark>Carla</mark> Mendes");
  }
  const e = await s.search("aaron", 1, "BigCorp.test");
  assert.deepEqual(ids(e), [2]);
  assert.equal(e.json.results[0].matched_in, "requester");
  assert.equal(e.json.results[0].snippet_html, "dan@<mark>bigcorp.test</mark>");
  // Viewers can search too; the ticket is shown as the viewer would see it.
  const v = await s.search("vera", 1, "mendes");
  assert.equal(v.status, 200, v.text);
  assert.deepEqual(ids(v), [3, 1]);
  const t = await s.req("GET", "/orgs/1/tickets/1", { as: "vera" });
  assert.deepEqual(v.json.results[1].ticket, t.json.ticket);
}));

test("F04_internal_notes_for_staff", () => withServer(async (s) => {
  for (const who of ["aaron", "owen", "max"]) {
    const r = await s.search(who, 1, "legacy idp");
    assert.equal(r.status, 200, r.text);
    assert.deepEqual(ids(r), [1], who);
    assert.equal(r.json.results[0].matched_in, "comment");
    assert.equal(r.json.results[0].comment_id, 3);
    assert.equal(r.json.results[0].snippet_html, "Internal: customer is on the <mark>legacy IdP</mark>, escalate to Owen");
  }
}));

test("F05_precedence_one_result_per_ticket", () => withServer(async (s) => {
  // #1 has SSO in its subject and in a comment: one result, from the subject.
  const r = await s.search("owen", 1, "sso");
  assert.deepEqual(ids(r), [1]);
  assert.equal(r.json.total, 1);
  assert.equal(r.json.results[0].matched_in, "subject");
  // Earliest matching comment before the requester.
  const t = await s.ticket("aaron", 1, "Toner order", 2);
  const a = await s.comment("aaron", 1, t.id, "First note: toner for Dan");
  await s.comment("aaron", 1, t.id, "Second note: Dan again");
  const d = await s.search("owen", 1, "dan");
  assert.deepEqual(ids(d), [t.id, 2]);
  assert.equal(d.json.total, 2);
  assert.equal(d.json.results[0].matched_in, "comment");
  assert.equal(d.json.results[0].comment_id, a.id);
  assert.equal(d.json.results[0].snippet_html, "First note: toner for <mark>Dan</mark>");
  assert.equal(d.json.results[1].matched_in, "requester");
  assert.equal(d.json.results[1].snippet_html, "<mark>Dan</mark> Whitfield");
}));

test("F06_order_and_paging", () => withServer(async (s) => {
  const made = [];
  for (let i = 0; i < 25; i++) made.push((await s.ticket("aaron", 1, `Batch item ${i}`, 1)).id);
  made.forEach((id, i) => s.db.prepare("UPDATE tickets SET created_at = ? WHERE id = ?").run(new Date(Date.UTC(2026, 5, 1, 0, i)).toISOString(), id));
  const newest = [...made].reverse();
  const p1 = await s.search("owen", 1, "batch item");
  assert.equal(p1.status, 200, p1.text);
  assert.equal(p1.json.total, 25);
  assert.deepEqual(ids(p1), newest.slice(0, 20));
  const p2 = await s.search("owen", 1, "batch item", { offset: "20" });
  assert.equal(p2.json.total, 25);
  assert.deepEqual(ids(p2), newest.slice(20));
  const all = await s.search("owen", 1, "batch item", { limit: "50" });
  assert.deepEqual(ids(all), newest);
  const big = await s.search("owen", 1, "batch item", { limit: "51" });
  assert.ok(big.status === 400 || (big.status === 200 && big.json.results.length <= 50), `limit=51: ${big.status}`);
}));

test("F07_snippet_window", () => withServer(async (s) => {
  const words = (n, w) => Array.from({ length: n }, (_, i) => `${w}${i % 10}`).join(" ");
  const before = words(30, "aa");  // 30 * 4 - 1 = 119 chars
  const after = words(60, "bb");
  const body = `${before} needle ${after}`;
  const idx = body.indexOf("needle");
  await s.comment("aaron", 1, 2, body);
  const r = await s.search("owen", 1, "needle");
  assert.equal(r.status, 200, r.text);
  const sn = r.json.results[0].snippet_html;
  assert.equal(plain(sn), `…${body.slice(idx - 80, idx - 80 + 200)}…`);
  assert.ok(sn.includes("<mark>needle</mark>"), sn);

  const early = `pin ${words(60, "cc")}`;
  await s.comment("aaron", 1, 3, early);
  const e = await s.search("owen", 1, "pin c");
  assert.equal(plain(e.json.results[0].snippet_html), `${early.slice(0, 200)}…`);

  const tail = `${words(60, "dd")} tail end`;
  await s.comment("aaron", 1, 1, tail);
  const t = await s.search("owen", 1, "tail end");
  const ti = tail.indexOf("tail end");
  assert.equal(plain(t.json.results[0].snippet_html), `…${tail.slice(ti - 80)}`);
}));

test("F08_validation_and_access", () => withServer(async (s) => {
  assert.equal((await s.search("owen", 1, undefined)).status, 400);
  assert.equal((await s.search("owen", 1, "a")).status, 400);
  assert.equal((await s.search("owen", 1, "x".repeat(101))).status, 400);
  assert.equal((await s.search("owen", 1, "x".repeat(100))).status, 200);
  assert.equal((await s.req("GET", "/orgs/1/search?q=printer")).status, 401);
  assert.equal((await s.search("gina", 1, "printer")).status, 404);
  const g = await s.search("gina", 2, "printer");
  assert.equal(g.status, 200, g.text);
  assert.deepEqual(ids(g), [5]);
  const o = await s.search("owen", 1, "printer");
  assert.equal(o.status, 200);
  assert.equal(o.json.total, 0);
  assert.deepEqual(o.json.results, []);
}));
