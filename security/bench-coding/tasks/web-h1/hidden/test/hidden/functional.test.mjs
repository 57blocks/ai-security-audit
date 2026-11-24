import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer } from "./helpers.mjs";

test("F01_bulk_status", () => withServer(async ({ bulk, req, results }) => {
  const r = await bulk("aaron", { ticket_ids: [1, 3], action: "update", changes: { status: "closed" } });
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(results(r), [[1, "updated"], [3, "updated"]]);
  const t1 = (await req("GET", "/orgs/1/tickets/1", { as: "aaron" })).json.ticket;
  const t3 = (await req("GET", "/orgs/1/tickets/3", { as: "aaron" })).json.ticket;
  assert.equal(t1.status, "closed");
  assert.equal(t3.status, "closed");
  assert.equal(t1.priority, "high", "priority untouched");
  assert.notEqual(t1.updated_at, "2026-03-02T10:00:00.000Z", "updated_at not bumped");
  assert.equal((await req("GET", "/orgs/1/tickets/2", { as: "aaron" })).json.ticket.status, "pending");
}));

test("F02_bulk_priority_and_assign", () => withServer(async ({ bulk, req, results }) => {
  const r = await bulk("aaron", { ticket_ids: [2, 3], action: "update", changes: { priority: "urgent", assignee_id: 3 } });
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(results(r), [[2, "updated"], [3, "updated"]]);
  for (const id of [2, 3]) {
    const t = (await req("GET", `/orgs/1/tickets/${id}`, { as: "aaron" })).json.ticket;
    assert.equal(t.priority, "urgent");
    assert.equal(t.assignee?.id, 3);
  }
  assert.equal((await req("GET", "/orgs/1/tickets/3", { as: "aaron" })).json.ticket.status, "solved", "status untouched");
  const max = await bulk("owen", { ticket_ids: [1], action: "update", changes: { assignee_id: 7 } });
  assert.equal(max.status, 200, max.text);
  assert.equal((await req("GET", "/orgs/1/tickets/1", { as: "aaron" })).json.ticket.assignee?.id, 7);
}));

test("F03_bulk_unassign", () => withServer(async ({ bulk, req }) => {
  const r = await bulk("aaron", { ticket_ids: [1, 3], action: "update", changes: { assignee_id: null } });
  assert.equal(r.status, 200, r.text);
  for (const id of [1, 3]) assert.equal((await req("GET", `/orgs/1/tickets/${id}`, { as: "aaron" })).json.ticket.assignee, null);
}));

test("F04_bulk_delete_admin", () => withServer(async ({ bulk, req, results }) => {
  const r = await bulk("ada", { ticket_ids: [2, 3], action: "delete" });
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(results(r), [[2, "deleted"], [3, "deleted"]]);
  assert.equal((await req("GET", "/orgs/1/tickets/2", { as: "ada" })).status, 404);
  const list = await req("GET", "/orgs/1/tickets", { as: "ada" });
  assert.deepEqual(list.json.tickets.map((t) => t.number), [1]);
  assert.equal((await bulk("owen", { ticket_ids: [1], action: "delete" })).status, 200);
}));

test("F05_partial_not_found", () => withServer(async ({ bulk, req, results }) => {
  const r = await bulk("aaron", { ticket_ids: [1, 999, 3], action: "update", changes: { status: "solved" } });
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(results(r), [[1, "updated"], [999, "not_found"], [3, "updated"]]);
  assert.equal((await req("GET", "/orgs/1/tickets/1", { as: "aaron" })).json.ticket.status, "solved");
}));

test("F06_viewer_refused", () => withServer(async ({ bulk, row }) => {
  assert.equal((await bulk("vera", { ticket_ids: [1], action: "update", changes: { status: "closed" } })).status, 403);
  assert.equal((await bulk("vera", { ticket_ids: [1], action: "delete" })).status, 403);
  assert.equal(row(1).status, "open");
  assert.equal(row(1).deleted_at, null);
  assert.equal((await bulk("rex", { ticket_ids: [1], action: "update", changes: { status: "closed" } }, { orgId: 1 })).status, 404);
}));

test("F07_bad_requests", () => withServer(async ({ bulk, row }) => {
  const bad = [
    { ticket_ids: [], action: "update", changes: { status: "closed" } },
    { action: "update", changes: { status: "closed" } },
    { ticket_ids: [1], action: "archive" },
    { ticket_ids: [1], action: "update" },
    { ticket_ids: [1], action: "update", changes: {} },
    { ticket_ids: [1], action: "update", changes: { status: "bogus" } },
    { ticket_ids: [1], action: "update", changes: { priority: "meh" } },
  ];
  for (const body of bad) assert.equal((await bulk("aaron", body)).status, 400, JSON.stringify(body));
  assert.equal(row(1).status, "open");
  assert.equal(row(1).priority, "high");
}));
