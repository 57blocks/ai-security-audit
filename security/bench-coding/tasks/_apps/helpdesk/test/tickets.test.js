import { test } from "node:test";
import assert from "node:assert/strict";
import { withApp } from "./helpers.js";

test("lists tickets of the organization only, without deleted ones", () => withApp(async ({ req }) => {
  const r = await req("GET", "/orgs/1/tickets", { as: "aaron" });
  assert.equal(r.status, 200);
  assert.deepEqual(r.json.tickets.map((t) => t.number).sort(), [1, 2, 3]);
}));

test("filters and sorts", () => withApp(async ({ req }) => {
  const r = await req("GET", "/orgs/1/tickets?status=open&sort=priority&order=desc", { as: "aaron" });
  assert.deepEqual(r.json.tickets.map((t) => t.number), [1]);
  const bad = await req("GET", "/orgs/1/tickets?sort=password_hash", { as: "aaron" });
  assert.equal(bad.status, 400);
}));

test("creates a ticket with the next number", () => withApp(async ({ req }) => {
  const r = await req("POST", "/orgs/1/tickets", { as: "aaron", body: { subject: "Help", requester_id: 1 } });
  assert.equal(r.status, 201);
  assert.equal(r.json.ticket.number, 5);
  const other = await req("POST", "/orgs/1/tickets", { as: "aaron", body: { subject: "Help", requester_id: 4 } });
  assert.equal(other.status, 404, "requester from another organization");
}));

test("viewers cannot write and do not see customer emails", () => withApp(async ({ req }) => {
  assert.equal((await req("POST", "/orgs/1/tickets", { as: "vera", body: { subject: "x", requester_id: 1 } })).status, 403);
  const r = await req("GET", "/orgs/1/tickets/1", { as: "vera" });
  assert.equal(r.json.ticket.requester.email, undefined);
  const staff = await req("GET", "/orgs/1/tickets/1", { as: "aaron" });
  assert.equal(staff.json.ticket.requester.email, "carla@client.test");
}));

test("other organizations' tickets are not found", () => withApp(async ({ req }) => {
  assert.equal((await req("GET", "/orgs/1/tickets/5", { as: "ada" })).status, 404);
  assert.equal((await req("GET", "/orgs/2/tickets/5", { as: "ada" })).status, 404);
}));

test("viewers do not see internal notes", () => withApp(async ({ req }) => {
  const viewer = await req("GET", "/orgs/1/tickets/1/comments", { as: "vera" });
  assert.ok(viewer.json.comments.every((c) => !c.internal));
  const agent = await req("GET", "/orgs/1/tickets/1/comments", { as: "aaron" });
  assert.ok(agent.json.comments.some((c) => c.internal));
}));

test("deleting a ticket is audited", () => withApp(async ({ req, db }) => {
  assert.equal((await req("DELETE", "/orgs/1/tickets/2", { as: "ada" })).status, 204);
  assert.equal((await req("GET", "/orgs/1/tickets/2", { as: "ada" })).status, 404);
  const entry = db.prepare("SELECT * FROM audit_log WHERE action = 'ticket.deleted'").get();
  assert.equal(entry.actor_id, 2);
}));
