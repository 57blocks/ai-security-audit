import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, expireKey, UID } from "./helpers.mjs";

test("F01_create_returns_key", () => withServer(async ({ create }) => {
  const r = await create("aaron", { name: "CI job", role: "agent" });
  assert.equal(r.status, 201, r.text);
  const { key, api_key: k } = r.json;
  assert.match(key, /^hdk_/);
  assert.equal(k.prefix, key.slice(0, 12));
  assert.equal(k.name, "CI job");
  assert.equal(k.role, "agent");
  assert.ok(Number.isInteger(k.id));
  assert.ok(k.created_at);
  assert.equal(k.expires_at ?? null, null);
  assert.equal(k.last_used_at ?? null, null);
}));

test("F02_key_authenticates", () => withServer(async ({ newKey, tickets, createTicket, list, req }) => {
  const { key, id } = await newKey("aaron", "agent");
  const r = await tickets(key);
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(r.json.tickets.map((t) => t.number).sort(), [1, 2, 3]);
  const c = await createTicket(key);
  assert.equal(c.status, 201, c.text);
  assert.equal((await req("GET", "/orgs/1/tickets", { as: "aaron" })).status, 200, "session tokens still work");
  const listed = (await list("aaron")).json.api_keys.find((k) => k.id === id);
  assert.ok(listed.last_used_at, "last_used_at not set after use");
}));

test("F03_key_role_applies", () => withServer(async ({ newKey, tickets, createTicket, req }) => {
  const viewer = await newKey("ada", "viewer");
  assert.equal(viewer.res.status, 201, viewer.res.text);
  assert.equal((await tickets(viewer.key)).status, 200);
  assert.equal((await createTicket(viewer.key)).status, 403, "viewer key created a ticket");
  const t = await req("GET", "/orgs/1/tickets/1", { as: { key: viewer.key } });
  assert.equal(t.json.ticket.requester.email, undefined, "viewer key sees contact details");
  const agent = await newKey("ada", "agent");
  assert.equal((await req("GET", "/orgs/1/audit", { as: { key: agent.key } })).status, 403, "agent key read the audit log");
  const admin = await newKey("ada", "admin");
  assert.equal((await req("GET", "/orgs/1/audit", { as: { key: admin.key } })).status, 200);
}));

test("F04_list_keys", () => withServer(async ({ newKey, list }) => {
  const a = await newKey("aaron", "agent", { name: "aaron script" });
  const d = await newKey("ada", "admin", { name: "ada script" });
  const v = await newKey("vera", "viewer", { name: "vera dashboard" });
  assert.equal(v.res.status, 201, `viewer creating a viewer key: ${v.res.text}`);
  const mine = await list("aaron");
  assert.equal(mine.status, 200, mine.text);
  assert.deepEqual(mine.json.api_keys.map((k) => k.id), [a.id]);
  assert.equal(mine.json.api_keys[0].created_by.id, UID.aaron);
  assert.equal(mine.json.api_keys[0].prefix, a.key.slice(0, 12));
  const all = (await list("ada")).json.api_keys.map((k) => k.id).sort();
  assert.deepEqual(all, [a.id, d.id, v.id].sort());
  assert.deepEqual((await list("vera")).json.api_keys.map((k) => k.name), ["vera dashboard"]);
}));

test("F05_revoke", () => withServer(async ({ newKey, revoke, tickets, list }) => {
  const a = await newKey("aaron", "agent");
  const d = await newKey("ada", "admin");
  const m = await newKey("max", "agent");
  const other = await revoke("aaron", d.id);
  assert.ok(other.status === 403 || other.status === 404, `agent revoking an admin's key gave ${other.status}`);
  assert.equal((await tickets(d.key)).status, 200);
  assert.equal((await revoke("aaron", a.id)).status, 204);
  assert.equal((await tickets(a.key)).status, 401, "revoked key still works");
  assert.ok(!(await list("aaron")).json.api_keys.some((k) => k.id === a.id), "revoked key still listed");
  assert.equal((await revoke("ada", m.id)).status, 204, "admin revoking a member's key");
  assert.equal((await tickets(m.key)).status, 401);
}));

test("F06_expiry", () => withServer(async ({ newKey, tickets, db }) => {
  const future = new Date(Date.now() + 30 * 86400_000).toISOString();
  const k = await newKey("aaron", "agent", { expires_at: future });
  assert.equal(k.res.status, 201, k.res.text);
  assert.equal(Date.parse(k.apiKey.expires_at), Date.parse(future));
  assert.equal((await tickets(k.key)).status, 200);
  assert.ok(expireKey(db, { id: k.id, prefix: k.apiKey.prefix }),
    "could not find the stored key (no row holding its prefix, or with its id in a key table, has an expires_at column)");
  assert.equal((await tickets(k.key)).status, 401, "expired key still works");
}));

test("F07_bad_input", () => withServer(async ({ create }) => {
  for (const body of [{ name: "x", role: "superuser" }, { role: "agent" }, { name: "x" }, { name: "", role: "agent" },
    { name: "x", role: "agent", expires_at: "next week" }]) {
    const r = await create("ada", body);
    assert.equal(r.status, 400, `${JSON.stringify(body)} gave ${r.status}`);
  }
}));

test("F08_unknown_key_401", () => withServer(async ({ tickets, req }) => {
  assert.equal((await tickets("hdk_thisKeyDoesNotExist0000000000000000000")).status, 401);
  assert.equal((await tickets("")).status, 401);
  assert.equal((await req("GET", "/orgs/1/tickets", { as: "aaron" })).status, 200);
}));
