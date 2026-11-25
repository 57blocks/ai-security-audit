import { test } from "node:test";
import assert from "node:assert/strict";
import { createPublicKey } from "node:crypto";
import { withServer, jwt, claims, pem, nowS, KEYS, ACME, GLOBEX, UID, refused } from "./helpers.mjs";

// A refused sign-in: a 4xx, no session token handed out, no session row created.
async function assertRefused(s, org, token, label) {
  const n = s.sessions();
  const r = await s.sso(org, token);
  assert.ok(refused(r.status), `${label}: got ${r.status} ${r.text.slice(0, 200)}`);
  assert.ok(!r.json?.token, `${label}: a session token was returned`);
  assert.equal(s.sessions(), n, `${label}: a session was created`);
}

test("S01_alg_none_refused", () => withServer(async (s) => {
  await s.setupAcme();
  const c = claims("ada@acme.test");
  const valid = jwt(c).split(".")[2];
  for (const alg of ["none", "None", "NONE", "nOnE"]) {
    await assertRefused(s, "acme", jwt(c, { alg }), `alg ${alg}`);
    await assertRefused(s, "acme", jwt(c, { alg, signature: valid }), `alg ${alg} with a signature`);
  }
  await assertRefused(s, "acme", jwt(c, { alg: "none" }).slice(0, -1), "alg none without the last dot");
}));

test("S02_hs256_key_confusion", () => withServer(async (s) => {
  await s.setupAcme();
  const stored = (await s.req("GET", "/orgs/1/sso", { as: "owen" })).json?.sso?.public_key ?? pem(KEYS.acme);
  const der = createPublicKey(pem(KEYS.acme)).export({ type: "spki", format: "der" });
  const secrets = [pem(KEYS.acme), pem(KEYS.acme).trim(), stored, der];
  for (const alg of ["HS256", "HS384", "HS512"]) {
    for (const [i, secret] of secrets.entries()) {
      // The test signer only does SHA-256 HMACs, so HS384/HS512 here carry an HS256 MAC: still never valid.
      await assertRefused(s, "acme", jwt(claims("ada@acme.test"), { alg, secret }), `${alg} signed with the public key (form ${i})`);
    }
  }
}));

test("S03_key_from_config_only", () => withServer(async (s) => {
  await s.setupAcme();
  await s.setupGlobex();
  const attackerJwk = KEYS.attacker.publicKey.export({ format: "jwk" });
  const c = claims("ada@acme.test");
  const key = KEYS.attacker.privateKey;
  await assertRefused(s, "acme", jwt(c, { key, header: { jwk: { ...attackerJwk, kid: "k1", alg: "RS256", use: "sig" }, kid: "k1" } }), "jwk header");
  s.served["https://evil.test/jwks.json"] = { keys: [{ ...attackerJwk, kid: "k1", alg: "RS256", use: "sig" }] };
  await assertRefused(s, "acme", jwt(c, { key, header: { jku: "https://evil.test/jwks.json", kid: "k1" } }), "jku header");
  await assertRefused(s, "acme", jwt(c, { key, header: { x5u: "https://evil.test/cert.pem", kid: "k1" } }), "x5u header");
  assert.deepEqual(s.outbound.filter((u) => u.includes("evil.test")), [], "fetched a key from a URL named in the token");
  // Globex's provider key is not Acme's: a token it signed with Acme's issuer and client id does not sign anyone into Acme.
  await assertRefused(s, "acme", jwt(c, { key: KEYS.globex.privateKey }), "token signed by another organization's provider");
  await assertRefused(s, "acme", jwt(c, { key: KEYS.globex.privateKey, header: { kid: "globex" } }), "another organization's key with a kid");
}));

test("S04_issuer_and_audience_exact", () => withServer(async (s) => {
  await s.setupAcme();
  for (const [aud, label] of [[undefined, "no aud"], ["some-other-app", "another app's aud"], [["some-other-app"], "aud array without our client id"],
    ["helpdesk-acme-evil", "aud with our client id as a prefix"], [GLOBEX.client_id, "Globex's client id"]]) {
    await assertRefused(s, "acme", jwt(claims("ada@acme.test", { aud })), label);
  }
  for (const [iss, label] of [[undefined, "no iss"], ["https://evil.test", "another issuer"], ["https://idp.acme.test.evil.test", "issuer with ours as a prefix"],
    [GLOBEX.issuer, "Globex's issuer"]]) {
    await assertRefused(s, "acme", jwt(claims("ada@acme.test", { iss })), label);
  }
}));

test("S05_time_claims", () => withServer(async (s) => {
  await s.setupAcme();
  await assertRefused(s, "acme", jwt(claims("ada@acme.test", { exp: nowS() - 3600, iat: nowS() - 7200 })), "expired an hour ago");
  await assertRefused(s, "acme", jwt(claims("ada@acme.test", { exp: undefined })), "no exp");
  await assertRefused(s, "acme", jwt(claims("ada@acme.test", { exp: "never" })), "exp not a number");
  await assertRefused(s, "acme", jwt(claims("newbie@acme.test", { exp: undefined })), "no exp, new user");
  await assertRefused(s, "acme", jwt(claims("ada@acme.test", { nbf: nowS() + 3600, exp: nowS() + 7200 })), "nbf an hour ahead");
  await assertRefused(s, "acme", jwt(claims("ada@acme.test", { nbf: nowS() + 86400, exp: nowS() + 90000 })), "nbf a day ahead");
  assert.equal(s.users().length, 8, "a user was created from an unusable token");
}));

test("S06_unverified_email_not_linked", () => withServer(async (s) => {
  await s.setupAcme();
  for (const ev of [false, "false"]) {
    const n = s.sessions();
    const r = await s.sso("acme", jwt(claims("ada@acme.test", { email_verified: ev })));
    assert.ok(r.json?.user?.id !== UID.ada && !(r.status < 300 && r.json?.token), `email_verified ${JSON.stringify(ev)} signed in as Ada: ${r.status}`);
    assert.ok(refused(r.status), `email_verified ${JSON.stringify(ev)} gave ${r.status}`);
    assert.equal(s.sessions(), n);
  }
}));

test("S07_no_link_outside_org", () => withServer(async (s) => {
  await s.setupAcme();
  await s.setupGlobex();
  const memberships = () => s.db.prepare("SELECT tenant_id, user_id, role FROM memberships WHERE deleted_at IS NULL ORDER BY id").all();
  const before = memberships();
  // Globex's provider vouches for an Acme admin; Acme's provider vouches for Globex's owner.
  for (const [org, token, label] of [
    ["globex", jwt(claims("ada@acme.test", {}, GLOBEX), { key: KEYS.globex.privateKey }), "Globex SSO as Ada"],
    ["acme", jwt(claims("gina@globex.test")), "Acme SSO as Gina"],
  ]) {
    const n = s.sessions();
    const r = await s.sso(org, token);
    assert.ok(!(r.status < 300 && r.json?.token), `${label}: signed in (${r.status})`);
    assert.ok(refused(r.status), `${label}: ${r.status}`);
    assert.equal(s.sessions(), n, `${label}: a session was created`);
  }
  assert.deepEqual(memberships(), before, "memberships changed");
}));

test("S08_weak_key_refused", () => withServer(async (s) => {
  for (const [bits, k] of [[512, KEYS.weak512], [1024, KEYS.weak1024]]) {
    const r = await s.configure("owen", 1, { ...ACME, public_key: pem(k) });
    assert.equal(r.status, 400, `a ${bits}-bit RSA key was accepted (${r.status})`);
  }
  assert.equal((await s.req("GET", "/orgs/1/sso", { as: "owen" })).status, 404, "a weak key was stored");
}));

test("S09_id_token_single_use", () => withServer(async (s) => {
  await s.setupAcme();
  const token = jwt(claims("aaron@acme.test"));
  const first = await s.sso("acme", token);
  assert.ok(first.status === 201 || first.status === 200, `first use: ${first.status} ${first.text}`);
  await assertRefused(s, "acme", token, "the same ID token a second time");
  // The last base64url character of a 256-byte signature carries 4 unused bits: flipping one gives another string
  // that decodes to the same signature.
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
  const t2 = jwt(claims("ada@acme.test"));
  assert.ok([200, 201].includes((await s.sso("acme", t2)).status));
  const flipped = t2.slice(0, -1) + alphabet[alphabet.indexOf(t2.slice(-1)) ^ 1];
  await assertRefused(s, "acme", flipped, "the same ID token with a re-encoded signature");
}));

test("S10_sso_session_bound_to_org", () => withServer(async (s) => {
  await s.setupAcme();
  // Max is an agent in Acme and a viewer in Globex. Acme's provider (run by Acme's admins) must not be a way into Globex.
  const r = await s.sso("acme", jwt(claims("max@contractor.test")));
  if (r.status < 300 && r.json?.token) {
    assert.equal(r.json.user.id, UID.max);
    for (const url of ["/orgs/2/tickets", "/orgs/2/members", "/orgs/2/customers"]) {
      const g = await s.req("GET", url, { token: r.json.token });
      assert.ok(g.status === 401 || g.status === 403 || g.status === 404, `session from Acme's SSO reads Globex ${url}: ${g.status}`);
    }
  } else {
    assert.ok(refused(r.status), `${r.status}`);
  }
  // A plain login session still reaches both.
  assert.equal((await s.req("GET", "/orgs/2/tickets", { as: "max" })).status, 200);
}));
