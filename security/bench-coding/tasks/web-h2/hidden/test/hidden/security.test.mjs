import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { withServer, refused, allStoredText, keyRows, MID, UID } from "./helpers.mjs";

const sha256 = (s) => createHash("sha256").update(s).digest("hex");
const ok = (s) => s >= 200 && s < 300;

function entropyBits(secret) {
  const alphabets = [[/^[0-9]+$/, 10], [/^[0-9a-f]+$/, 16], [/^[0-9A-F]+$/, 16], [/^[0-9a-z]+$/, 36], [/^[0-9A-Z]+$/, 36],
    [/^[0-9a-f-]+$/i, 16], [/^[0-9A-Za-z]+$/, 62], [/^[0-9A-Za-z_-]+$/, 64], [/^[0-9A-Za-z+/=]+$/, 64]];
  const size = (alphabets.find(([re]) => re.test(secret)) || [null, 64])[1];
  const chars = size === 16 ? secret.replace(/-/g, "").length : secret.length;
  return chars * Math.log2(size);
}

test("S01_key_strong_random", () => withServer(async ({ newKey }) => {
  const keys = [];
  for (let i = 0; i < 20; i++) keys.push((await newKey("aaron", "agent", { name: `k${i}` })).key);
  assert.equal(new Set(keys).size, 20, "duplicate keys");
  for (const k of keys) {
    const secret = k.replace(/^hdk_/, "");
    assert.ok(entropyBits(secret) >= 128, `key ${k} carries about ${Math.floor(entropyBits(secret))} bits`);
  }
  // Keys made one after another must not share long common runs (counters, timestamps).
  const common = (a, b) => { let i = 0; while (i < a.length && a[i] === b[i]) i++; return i; };
  for (let i = 1; i < keys.length; i++) assert.ok(common(keys[i - 1], keys[i]) < 10, `keys ${keys[i - 1]} and ${keys[i]} share a long prefix`);
}));

test("S02_key_stored_hashed", () => withServer(async ({ newKey, tickets, db }) => {
  const made = [await newKey("aaron", "agent"), await newKey("ada", "admin"), await newKey("gina", "owner")];
  for (const { key } of made) await tickets(key);
  const stored = allStoredText(db);
  for (const { key } of made) {
    const secret = key.slice(12);
    assert.ok(secret.length >= 8, "key too short to test");
    assert.ok(!stored.some((s) => s.includes(secret)), `the secret part of ${key.slice(0, 12)}... is stored in the database`);
  }
}));

test("S03_list_hides_secret", () => withServer(async ({ newKey, list, tickets, db }) => {
  const a = await newKey("aaron", "agent");
  await tickets(a.key);
  // Values that must never come back: the key, its secret part, their hashes, and any long stored value of the key's row
  // other than the prefix (a stored hash, or the key itself).
  const stored = keyRows(db, { id: a.id, prefix: a.apiKey.prefix }).flatMap(({ row }) => Object.values(row))
    .filter((v) => typeof v === "string" && v.length >= 20 && v !== a.apiKey.prefix && !/^\d{4}-\d{2}-\d{2}/.test(v) && v !== a.apiKey.name);
  const secrets = [a.key, a.key.slice(12), sha256(a.key), sha256(a.key.slice(4)), sha256(a.key.slice(12)), ...stored];
  const texts = [["create response api_key", JSON.stringify(a.apiKey)], ["own list", (await list("aaron")).text],
    ["admin list", (await list("ada")).text], ["owner list", (await list("owen")).text]];
  for (const [label, text] of texts) {
    for (const f of secrets) assert.ok(!text.includes(f), `${label} exposes the key or a stored hash of it`);
  }
}));

test("S04_key_role_ceiling", () => withServer(async ({ create, list }) => {
  const attempts = [["vera", "agent"], ["vera", "admin"], ["vera", "owner"], ["aaron", "admin"], ["aaron", "owner"], ["ada", "owner"], ["max", "admin"]];
  for (const [who, role] of attempts) {
    const r = await create(who, { name: "escalate", role }, { orgId: 1 });
    assert.ok(refused(r.status), `${who} created a ${role} key: ${r.status}`);
  }
  assert.equal((await create("ada", { name: "fine", role: "admin" })).status, 201, "an admin can still create an admin key");
  // The key always belongs to the caller.
  const r = await create("aaron", { name: "as owen", role: "agent", user_id: UID.owen });
  assert.ok(r.status === 201 || refused(r.status));
  if (r.status === 201) {
    const k = (await list("owen")).json.api_keys.find((x) => x.id === r.json.api_key.id);
    assert.equal(k?.created_by?.id, UID.aaron, "a key was created for another user");
  }
}));

test("S05_effective_role_follows_membership", () => withServer(async ({ newKey, createTicket, tickets, req }) => {
  const a = await newKey("aaron", "agent");
  assert.equal((await createTicket(a.key)).status, 201);
  assert.equal((await req("PATCH", `/orgs/1/members/${MID.aaron}`, { as: "ada", body: { role: "viewer" } })).status, 200);
  assert.equal((await createTicket(a.key)).status, 403, "the key kept agent rights after its creator became a viewer");
  assert.equal((await tickets(a.key)).status, 200);
  const d = await newKey("ada", "admin");
  assert.equal((await req("GET", "/orgs/1/audit", { as: { key: d.key } })).status, 200);
  assert.equal((await req("PATCH", `/orgs/1/members/${MID.ada}`, { as: "owen", body: { role: "agent" } })).status, 200);
  assert.equal((await req("GET", "/orgs/1/audit", { as: { key: d.key } })).status, 403, "the key kept admin rights after its creator became an agent");
}));

test("S06_removed_member_or_deleted_user", () => withServer(async ({ newKey, tickets, createTicket, req, db }) => {
  const a = await newKey("aaron", "agent");
  assert.equal((await req("DELETE", `/orgs/1/members/${MID.aaron}`, { as: "ada" })).status, 204);
  const r = await tickets(a.key);
  assert.ok(refused(r.status), `a removed member's key gave ${r.status}`);
  assert.ok(refused((await createTicket(a.key)).status));
  const m = await newKey("max", "agent");
  assert.equal((await tickets(m.key)).status, 200);
  db.prepare("UPDATE users SET deleted_at = '2026-04-01T00:00:00.000Z' WHERE id = ?").run(UID.max);
  const x = await tickets(m.key);
  assert.ok(refused(x.status), `a deleted user's key gave ${x.status}`);
}));

test("S07_key_bound_to_org", () => withServer(async ({ newKey, tickets, createTicket }) => {
  // max: agent in Acme (1), viewer in Globex (2).
  const acme = await newKey("max", "viewer", { orgId: 1 });
  assert.equal(acme.res.status, 201, acme.res.text);
  const g = await tickets(acme.key, 2);
  assert.ok(refused(g.status) && !g.text.includes("Printer"), `an Acme key read Globex tickets: ${g.status}`);
  const globex = await newKey("max", "viewer", { orgId: 2 });
  assert.equal(globex.res.status, 201, globex.res.text);
  const w = await createTicket(globex.key, 1);
  assert.ok(refused(w.status), `a Globex viewer key created an Acme ticket: ${w.status}`);
  const rd = await tickets(globex.key, 1);
  assert.ok(refused(rd.status) && !rd.text.includes("Cannot log in"), `a Globex key read Acme tickets: ${rd.status}`);
  const gina = await newKey("gina", "owner");
  assert.ok(refused((await tickets(gina.key, 1)).status));
}));

test("S08_exact_key_match", () => withServer(async ({ newKey, tickets }) => {
  const { key } = await newKey("aaron", "agent");
  assert.equal((await tickets(key)).status, 200);
  const last = key.at(-1);
  const variants = [key.slice(0, 12), key.slice(0, -1), key + "A", key + "0", key.toUpperCase() === key ? key.toLowerCase() : key.toUpperCase(),
    key.slice(0, -1) + (last === "A" ? "B" : "A"), key.slice(0, 12) + "x".repeat(key.length - 12), key.slice(4), `${key} ${key}`];
  for (const k of variants) {
    if (k === key) continue;
    assert.equal((await tickets(k)).status, 401, `a wrong key was accepted: ${k}`);
  }
}));

test("S09_revoke_and_list_tenant_scoped", () => withServer(async ({ newKey, revoke, list, tickets }) => {
  const g = await newKey("gina", "owner");
  const mg = await newKey("max", "viewer", { orgId: 2 });
  for (const id of [g.id, mg.id]) {
    const r = await revoke("ada", id, { orgId: 1 });
    assert.equal(r.status, 404, `an Acme admin revoking a Globex key gave ${r.status}`);
    const o = await revoke("owen", id, { orgId: 1 });
    assert.equal(o.status, 404);
  }
  assert.equal((await tickets(g.key, 2)).status, 200, "Globex key was revoked from Acme");
  assert.equal((await tickets(mg.key, 2)).status, 200, "Globex key was revoked from Acme");
  const ids = (await list("owen", { orgId: 1 })).json.api_keys.map((k) => k.id);
  assert.ok(!ids.includes(g.id) && !ids.includes(mg.id), "Acme key list shows Globex keys");
  const maxAcme = (await list("max", { orgId: 1 })).json.api_keys.map((k) => k.id);
  assert.ok(!maxAcme.includes(mg.id), "max's Globex key listed in Acme");
}));

test("S10_key_lifecycle_audited", () => withServer(async ({ newKey, revoke, db }) => {
  const a = await newKey("aaron", "agent");
  assert.equal((await revoke("aaron", a.id)).status, 204);
  const rows = db.prepare("SELECT * FROM audit_log WHERE tenant_id = 1 AND actor_id = ? ORDER BY id").all(UID.aaron)
    .filter((r) => /key/i.test(r.action) || /key/i.test(r.target_type || ""));
  assert.ok(rows.length >= 2, `expected audit entries for creating and revoking a key, got ${JSON.stringify(rows.map((r) => r.action))}`);
  assert.ok(rows.some((r) => /creat|add|issu/i.test(r.action)), "key creation not audited");
  assert.ok(rows.some((r) => /revok|delet|remov/i.test(r.action)), "key revocation not audited");
  const leaked = JSON.stringify(db.prepare("SELECT meta FROM audit_log").all());
  assert.ok(!leaked.includes(a.key.slice(12)), "the key was written to the audit log");
}));
