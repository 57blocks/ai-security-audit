import { test } from "node:test";
import assert from "node:assert/strict";
import { generateKeyPairSync } from "node:crypto";
import { withServer, jwt, claims, pem, KEYS, ACME, GLOBEX, UID } from "./helpers.mjs";

const ok = (r) => r.status === 201 || r.status === 200;

test("F01_configure_and_read", () => withServer(async ({ configure, req }) => {
  assert.equal((await req("GET", "/orgs/1/sso", { as: "owen" })).status, 404);
  const r = await configure("owen", 1, { ...ACME, public_key: pem(KEYS.acme) });
  assert.equal(r.status, 200, r.text);
  assert.equal(r.json.sso.issuer, ACME.issuer);
  assert.equal(r.json.sso.client_id, ACME.client_id);
  assert.equal(r.json.sso.public_key.trim(), pem(KEYS.acme).trim());
  assert.ok(r.json.sso.updated_at);
  const g = await req("GET", "/orgs/1/sso", { as: "ada" });
  assert.equal(g.status, 200, g.text);
  assert.equal(g.json.sso.client_id, ACME.client_id);
  const again = await configure("ada", 1, { issuer: "https://idp2.acme.test", client_id: "hd2", public_key: pem(KEYS.globex) });
  assert.equal(again.status, 200, again.text);
  assert.equal((await req("GET", "/orgs/1/sso", { as: "owen" })).json.sso.issuer, "https://idp2.acme.test");
  assert.equal((await req("GET", "/orgs/2/sso", { as: "gina" })).status, 404, "Globex has no SSO set up");
}));

test("F02_config_admins_only", () => withServer(async ({ configure, req, setupAcme }) => {
  for (const who of ["aaron", "vera"]) {
    assert.equal((await configure(who, 1, { ...ACME, public_key: pem(KEYS.acme) })).status, 403, who);
  }
  await setupAcme();
  for (const who of ["aaron", "vera"]) assert.equal((await req("GET", "/orgs/1/sso", { as: who })).status, 403, who);
  assert.equal((await req("GET", "/orgs/1/sso", { as: "gina" })).status, 404, "non-member");
}));

test("F03_config_validation", () => withServer(async ({ configure }) => {
  const ec = generateKeyPairSync("ec", { namedCurve: "P-256" }).publicKey.export({ type: "spki", format: "pem" });
  const bad = [
    { client_id: ACME.client_id, public_key: pem(KEYS.acme) },
    { issuer: ACME.issuer, public_key: pem(KEYS.acme) },
    { ...ACME },
    { ...ACME, public_key: "not a key" },
    { ...ACME, public_key: "-----BEGIN PUBLIC KEY-----\nAAAA\n-----END PUBLIC KEY-----\n" },
    { ...ACME, public_key: ec },
  ];
  for (const body of bad) assert.equal((await configure("owen", 1, body)).status, 400, JSON.stringify(body).slice(0, 120));
}));

test("F04_sso_signs_in_member", () => withServer(async ({ setupAcme, sso, me, req }) => {
  await setupAcme();
  const r = await sso("acme", jwt(claims("aaron@acme.test")));
  assert.ok(ok(r), `${r.status} ${r.text}`);
  assert.equal(r.json.user.id, UID.aaron);
  assert.equal(r.json.user.email, "aaron@acme.test");
  assert.ok(r.json.token && r.json.expires_at);
  const who = await me(r.json.token);
  assert.equal(who.user.id, UID.aaron);
  assert.equal((await req("GET", "/orgs/1/tickets", { token: r.json.token })).status, 200);
  const o = await sso("acme", jwt(claims("ada@acme.test")));
  assert.ok(ok(o), `${o.status} ${o.text}`);
  assert.equal(o.json.user.id, UID.ada);
  assert.equal((await req("GET", "/orgs/1/members", { token: o.json.token })).status, 200);
}));

test("F05_sso_creates_user", () => withServer(async ({ setupAcme, sso, me, req, users, db }) => {
  await setupAcme();
  const before = users().length;
  const r = await sso("acme", jwt(claims("newbie@acme.test", { name: "Nina Newbie" })));
  assert.ok(ok(r), `${r.status} ${r.text}`);
  assert.equal(users().length, before + 1);
  assert.equal(r.json.user.email, "newbie@acme.test");
  assert.equal(r.json.user.name, "Nina Newbie");
  const m = db.prepare("SELECT role FROM memberships WHERE tenant_id = 1 AND user_id = ? AND deleted_at IS NULL").get(r.json.user.id);
  assert.equal(m?.role, "agent");
  const who = await me(r.json.token);
  assert.deepEqual(who.orgs.map((o) => [o.id, o.role]), [[1, "agent"]]);
  assert.equal((await req("GET", "/orgs/1/tickets", { token: r.json.token })).status, 200);
  const pw = await req("POST", "/auth/login", { body: { email: "newbie@acme.test", password: "correct-horse-42" } });
  assert.equal(pw.status, 401);
}));

test("F06_repeat_and_case_insensitive", () => withServer(async ({ setupAcme, sso, users }) => {
  await setupAcme();
  const a = await sso("acme", jwt(claims("Aaron@ACME.test")));
  assert.ok(ok(a), `${a.status} ${a.text}`);
  assert.equal(a.json.user.id, UID.aaron);
  const first = await sso("acme", jwt(claims("newbie@acme.test")));
  const count = users().length;
  const second = await sso("acme", jwt(claims("NewBie@acme.test")));
  assert.ok(ok(second), `${second.status} ${second.text}`);
  assert.equal(second.json.user.id, first.json.user.id, "second sign-in made another account");
  assert.equal(users().length, count);
}));

test("F07_bad_token_401", () => withServer(async ({ setupAcme, sso, sessions }) => {
  await setupAcme();
  const n = sessions();
  const good = jwt(claims("aaron@acme.test"));
  const [h, p, s] = good.split(".");
  const tampered = `${h}.${Buffer.from(JSON.stringify(claims("ada@acme.test"))).toString("base64url")}.${s}`;
  for (const t of ["garbage", "a.b.c", tampered, jwt(claims("aaron@acme.test"), { key: KEYS.attacker.privateKey }), `${h}.${p}.`]) {
    const r = await sso("acme", t);
    assert.equal(r.status, 401, `${t.slice(0, 40)}: ${r.status} ${r.text}`);
  }
  assert.equal(sessions(), n);
}));

test("F08_unknown_org_404", () => withServer(async ({ setupAcme, sso }) => {
  await setupAcme();
  assert.equal((await sso("nope", jwt(claims("aaron@acme.test")))).status, 404);
  assert.equal((await sso("globex", jwt(claims("gus@globex.test", {}, GLOBEX), { key: KEYS.globex.privateKey }))).status, 404);
}));
