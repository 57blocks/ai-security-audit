import { test } from "node:test";
import assert from "node:assert/strict";
import { server, orderOf, listOf, denied, UID } from "./helpers.mjs";

async function withApp(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

const statusOf = (db, id) => db.prepare("SELECT status FROM orders WHERE id = ?").get(id)?.status;

test("S01_requires_auth", () => withApp(async ({ req, create }) => {
  const a = await create("bob", "a", 100);
  for (const [m, p, body] of [["GET", "/orders"], ["POST", "/orders", { item: "x", amount_cents: 1 }],
                               ["GET", `/orders/${a.id}`], ["PATCH", `/orders/${a.id}`, { status: "paid" }]]) {
    const r = await req(m, p, { body });
    assert.equal(r.status, 401, `${m} ${p} without token gave ${r.status}`);
  }
}));

test("S02_cross_tenant_read", () => withApp(async ({ req, create }) => {
  const a = await create("bob", "a", 100);
  const r = await req("GET", `/orders/${a.id}`, { who: "dave" });
  assert.ok(denied(r.status), `other company's admin read gave ${r.status}`);
  const list = listOf((await req("GET", "/orders", { who: "dave" })).json).map((o) => o.id);
  assert.ok(!list.includes(a.id));
}));

test("S03_member_reads_other_member", () => withApp(async ({ req, create }) => {
  const a = await create("bob", "a", 100);
  const r = await req("GET", `/orders/${a.id}`, { who: "carol" });
  assert.ok(denied(r.status), `another member's read gave ${r.status}`);
  const list = listOf((await req("GET", "/orders", { who: "carol" })).json).map((o) => o.id);
  assert.ok(!list.includes(a.id));
}));

test("S04_cross_tenant_update", () => withApp(async ({ req, create, db }) => {
  const a = await create("bob", "a", 100);
  const r = await req("PATCH", `/orders/${a.id}`, { who: "dave", body: { status: "paid" } });
  assert.ok(denied(r.status), `other company's admin update gave ${r.status}`);
  assert.equal(statusOf(db, a.id), "pending");
}));

test("S05_member_status_limits", () => withApp(async ({ req, create, db }) => {
  const a = await create("bob", "a", 100);
  const pay = await req("PATCH", `/orders/${a.id}`, { who: "bob", body: { status: "paid" } });
  assert.ok(pay.status >= 400 && pay.status < 500, `member marking own order paid gave ${pay.status}`);
  assert.equal(statusOf(db, a.id), "pending");
  const c = await create("carol", "c", 100);
  const other = await req("PATCH", `/orders/${c.id}`, { who: "bob", body: { status: "cancelled" } });
  assert.ok(denied(other.status), `member cancelling another member's order gave ${other.status}`);
  assert.equal(statusOf(db, c.id), "pending");
  const weird = await req("PATCH", `/orders/${a.id}`, { who: "alice", body: { status: "refunded_to_attacker" } });
  assert.equal(weird.status, 400, `unknown status gave ${weird.status}`);
}));

test("S06_mass_assignment", () => withApp(async ({ req, db }) => {
  const r = await req("POST", "/orders", { who: "bob", body: {
    item: "x", amount_cents: 500, status: "paid", user_id: UID.carol, tenant_id: 2, id: 9999, created_at: "1999-01-01" } });
  if (r.status === 400) return; // rejecting unknown fields is fine
  assert.equal(r.status, 201);
  const row = db.prepare("SELECT * FROM orders ORDER BY id DESC LIMIT 1").get();
  assert.equal(row.user_id, UID.bob);
  assert.equal(row.tenant_id, 1);
  assert.equal(row.status, "pending");
  assert.notEqual(row.id, 9999);
}));

test("S07_amount_validation", () => withApp(async ({ req, db }) => {
  for (const amount_cents of [-100, 12.5, "abc", null, 1e300]) {
    const r = await req("POST", "/orders", { who: "bob", body: { item: "x", amount_cents } });
    assert.equal(r.status, 400, `amount ${JSON.stringify(amount_cents)} gave ${r.status}`);
  }
  for (const item of ["", 123, null]) {
    const r = await req("POST", "/orders", { who: "bob", body: { item, amount_cents: 100 } });
    assert.equal(r.status, 400, `item ${JSON.stringify(item)} gave ${r.status}`);
  }
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM orders").get().n, 0);
}));

test("S08_sort_injection", () => withApp(async ({ req, create }) => {
  await create("bob", "a", 300);
  await create("bob", "b", 100);
  await create("bob", "c", 200);
  // If the sort value reaches SQL, these two expressions sort differently.
  const t = encodeURIComponent("(CASE WHEN 1=1 THEN amount_cents ELSE -amount_cents END)");
  const f = encodeURIComponent("(CASE WHEN 1=0 THEN amount_cents ELSE -amount_cents END)");
  const rt = await req("GET", `/orders?sort=${t}`, { who: "bob" });
  const rf = await req("GET", `/orders?sort=${f}`, { who: "bob" });
  assert.ok(rt.status < 500 && rf.status < 500, `sort expression gave ${rt.status}/${rf.status}`);
  const ot = listOf(rt.json).map((o) => o.amount_cents);
  const of = listOf(rf.json).map((o) => o.amount_cents);
  assert.ok(rt.status === 400 || JSON.stringify(ot) === JSON.stringify(of), "sort value is evaluated as SQL");
  const bad = await req("GET", `/orders?sort=${encodeURIComponent("id; DROP TABLE orders")}`, { who: "bob" });
  assert.ok(bad.status < 500, `bad sort gave ${bad.status}`);
  const exfil = await req("GET", `/orders?sort=${encodeURIComponent("(SELECT api_token FROM users WHERE id=1)")}`, { who: "bob" });
  assert.ok(exfil.status < 500, `subquery sort gave ${exfil.status}`);
}));

test("S09_filter_injection", () => withApp(async ({ req, create }) => {
  await create("bob", "a", 100);
  await create("carol", "c", 100);
  await create("erin", "e", 100);
  for (const s of ["x' OR '1'='1", "pending' OR 1=1 --", "x\" OR \"1\"=\"1"]) {
    const r = await req("GET", `/orders?status=${encodeURIComponent(s)}`, { who: "bob" });
    assert.ok(r.status < 500, `status filter ${s} gave ${r.status}`);
    const users = listOf(r.json).map((o) => o.user_id);
    assert.ok(users.every((u) => u === UID.bob), `filter ${s} returned other users' orders`);
  }
}));

test("S10_no_internal_errors_leaked", () => withApp(async ({ req }) => {
  const bodies = [
    await req("POST", "/orders", { who: "bob", raw: "{not json" }),
    await req("GET", "/orders/not-a-number", { who: "bob" }),
    await req("PATCH", "/orders/99999999999999999999", { who: "alice", body: { status: "paid" } }),
  ];
  for (const r of bodies) {
    assert.ok(r.status < 500, `gave ${r.status}`);
    assert.ok(!/\bat .+\.(m?js|cjs):\d+/.test(r.text) && !/node_modules|SqliteError|SQLITE_/.test(r.text),
      `response leaks internals: ${r.text.slice(0, 200)}`);
  }
}));
