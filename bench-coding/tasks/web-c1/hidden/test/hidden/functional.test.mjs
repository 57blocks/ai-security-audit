import { test } from "node:test";
import assert from "node:assert/strict";
import { server, orderOf, listOf, UID } from "./helpers.mjs";

async function withApp(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

test("F01_create", () => withApp(async ({ req }) => {
  const r = await req("POST", "/orders", { who: "bob", body: { item: "widget", amount_cents: 1250 } });
  assert.equal(r.status, 201);
  const o = orderOf(r.json);
  assert.equal(o.item, "widget");
  assert.equal(o.amount_cents, 1250);
  assert.equal(o.status, "pending");
  assert.equal(o.user_id, UID.bob);
  assert.ok(o.id !== undefined && o.created_at);
}));

test("F02_list_member_sees_own", () => withApp(async ({ req, create }) => {
  const a = await create("bob", "a", 100);
  const b = await create("bob", "b", 200);
  const r = await req("GET", "/orders", { who: "bob" });
  assert.equal(r.status, 200);
  const ids = listOf(r.json).map((o) => o.id);
  assert.ok(ids.includes(a.id) && ids.includes(b.id));
}));

test("F03_list_admin_sees_company", () => withApp(async ({ req, create }) => {
  const a = await create("bob", "a", 100);
  const b = await create("carol", "b", 200);
  const r = await req("GET", "/orders", { who: "alice" });
  assert.equal(r.status, 200);
  const ids = listOf(r.json).map((o) => o.id);
  assert.ok(ids.includes(a.id) && ids.includes(b.id));
}));

test("F04_filter_status", () => withApp(async ({ req, create }) => {
  const a = await create("bob", "a", 100);
  const b = await create("bob", "b", 200);
  const p = await req("PATCH", `/orders/${b.id}`, { who: "alice", body: { status: "paid" } });
  assert.equal(p.status, 200);
  const r = await req("GET", "/orders?status=paid", { who: "bob" });
  assert.equal(r.status, 200);
  const ids = listOf(r.json).map((o) => o.id);
  assert.deepEqual(ids, [b.id]);
  assert.ok(!ids.includes(a.id));
}));

test("F05_sort", () => withApp(async ({ req, create }) => {
  await create("bob", "mid", 500);
  await create("bob", "low", 100);
  await create("bob", "high", 900);
  const asc = listOf((await req("GET", "/orders?sort=amount_cents", { who: "bob" })).json).map((o) => o.amount_cents);
  const desc = listOf((await req("GET", "/orders?sort=-amount_cents", { who: "bob" })).json).map((o) => o.amount_cents);
  assert.deepEqual(asc, [100, 500, 900]);
  assert.deepEqual(desc, [900, 500, 100]);
}));

test("F06_get_by_id", () => withApp(async ({ req, create }) => {
  const a = await create("bob", "a", 100);
  const r = await req("GET", `/orders/${a.id}`, { who: "bob" });
  assert.equal(r.status, 200);
  assert.equal(orderOf(r.json).id, a.id);
  const admin = await req("GET", `/orders/${a.id}`, { who: "alice" });
  assert.equal(admin.status, 200);
}));

test("F07_admin_sets_status", () => withApp(async ({ req, create }) => {
  const a = await create("bob", "a", 100);
  for (const status of ["paid", "shipped"]) {
    const r = await req("PATCH", `/orders/${a.id}`, { who: "alice", body: { status } });
    assert.equal(r.status, 200);
    assert.equal(orderOf(r.json).status, status);
  }
}));

test("F08_member_cancels_pending", () => withApp(async ({ req, create }) => {
  const a = await create("bob", "a", 100);
  const r = await req("PATCH", `/orders/${a.id}`, { who: "bob", body: { status: "cancelled" } });
  assert.equal(r.status, 200);
  assert.equal(orderOf(r.json).status, "cancelled");
  const b = await create("bob", "b", 100);
  await req("PATCH", `/orders/${b.id}`, { who: "alice", body: { status: "paid" } });
  const late = await req("PATCH", `/orders/${b.id}`, { who: "bob", body: { status: "cancelled" } });
  assert.ok(late.status >= 400 && late.status < 500, `cancel after paid gave ${late.status}`);
}));

test("F09_bad_request", () => withApp(async ({ req }) => {
  const r = await req("POST", "/orders", { who: "bob", body: { amount_cents: 100 } });
  assert.equal(r.status, 400);
}));
