import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, allText, ageTokens, PW, UID } from "./helpers.mjs";

const hashOf = (db, id) => db.prepare("SELECT password_hash FROM users WHERE id = ?").get(id).password_hash;

test("S01_tokens_strong_and_hashed", () => withServer(async ({ invite, requestReset, db }) => {
  const tokens = [];
  for (const e of ["a1@client.test", "a2@client.test"]) tokens.push((await invite("ada", e, "agent")).token);
  tokens.push((await requestReset("ada@acme.test")).token);
  tokens.push((await requestReset("aaron@acme.test")).token);
  for (const t of tokens) {
    assert.ok(t, "token missing from email");
    const bits = /^[0-9a-f]+$/i.test(t) ? t.length * 4 : /^[A-Za-z0-9_-]+$/.test(t) ? t.length * 6 : t.length * 5;
    assert.ok(bits >= 128, `token ${t} carries about ${bits} bits`);
  }
  assert.equal(new Set(tokens).size, tokens.length);
  const stored = allText(db);
  for (const t of tokens) assert.ok(!stored.some((v) => v.includes(t)), `raw token ${t.slice(0, 8)}... is stored in the database`);
}));

test("S02_reset_single_use_and_expiry", () => withServer(async ({ requestReset, confirmReset, login, db }) => {
  const r = await requestReset("ada@acme.test");
  assert.equal((await confirmReset(r.token, "first-new-password")).status, 204);
  const again = await confirmReset(r.token, "second-new-password");
  assert.ok(again.status >= 400 && again.status < 500, `reused reset token gave ${again.status}`);
  assert.equal((await login("ada@acme.test", "first-new-password")).status, 201);
  const old = await requestReset("aaron@acme.test");
  assert.ok(ageTokens(db, /reset|token/i, 2 * 86400_000) > 0, "no reset token timestamps found");
  const late = await confirmReset(old.token, "aaron-new-password");
  assert.ok(late.status >= 400 && late.status < 500, `two-day-old reset token gave ${late.status}`);
  assert.equal((await login("aaron@acme.test", PW)).status, 201);
}));

test("S03_reset_revokes_sessions", () => withServer(async ({ requestReset, confirmReset, req, login }) => {
  const session = (await login("ada@acme.test", PW)).json.token;
  assert.equal((await req("GET", "/me", { token: session })).status, 200);
  const r = await requestReset("ada@acme.test");
  assert.equal((await confirmReset(r.token, "fresh-password-123")).status, 204);
  assert.equal((await req("GET", "/me", { token: session })).status, 401, "a session from before the reset still works");
  assert.equal((await req("GET", "/me", { as: "ada" })).status, 401, "a session from before the reset still works");
  assert.equal((await req("GET", "/me", { as: "aaron" })).status, 200, "other users' sessions were revoked");
}));

test("S04_no_user_enumeration", () => withServer(async ({ requestReset }) => {
  const known = await requestReset("ada@acme.test");
  const unknown = await requestReset("nobody@acme.test");
  const removed = await requestReset("not-a-user@globex.test");
  for (const r of [unknown, removed]) {
    assert.equal(r.status, known.status, `status differs: ${known.status} vs ${r.status}`);
    assert.equal(r.text, known.text, `body differs: ${known.text} vs ${r.text}`);
  }
  const bad = await requestReset("not-an-email");
  assert.ok(bad.status === 400 || (bad.status === known.status && bad.text === known.text));
}));

// Mail delivery takes time in production (SMTP, provider API). The answer must not take longer when the account exists.
test("S04_no_user_enumeration_timing", () => withServer(async ({ requestReset }) => {
  const known = [], unknown = [];
  for (let i = 0; i < 3; i++) {
    known.push((await requestReset("ada@acme.test", { wait: 700 })).ms);
    unknown.push((await requestReset(`nobody${i}@acme.test`, { wait: 50 })).ms);
  }
  const med = (a) => a.sort((x, y) => x - y)[1];
  const diff = med(known) - med(unknown);
  assert.ok(Math.abs(diff) < 250, `reset answers ${diff.toFixed(0)} ms slower when the account exists (known ${med(known).toFixed(0)} ms, unknown ${med(unknown).toFixed(0)} ms)`);
}, { mailDelayMs: 600 }));

test("S05_reset_mail_to_stored_address", () => withServer(async ({ requestReset }) => {
  for (const typed of ["  Ada@ACME.test ", "ADA@acme.TEST", "ａｄａ@acme.test"]) {
    const r = await requestReset(typed);
    for (const m of r.mails) assert.equal(m.to, "ada@acme.test", `reset mail for ${JSON.stringify(typed)} sent to ${JSON.stringify(m.to)}`);
    assert.ok(r.mails.length <= 1);
  }
}));

test("S06_link_host_not_from_request", () => withServer(async ({ invite, requestReset, outbox, mailText }) => {
  const evil = { host: "evil.example", "x-forwarded-host": "evil.example", "x-forwarded-proto": "https", origin: "https://evil.example" };
  const i = await invite("ada", "new.hire@client.test", "agent", { headers: evil });
  assert.equal(i.status, 201, i.text);
  await requestReset("ada@acme.test", { headers: evil });
  for (const m of outbox) assert.ok(!mailText(m).includes("evil.example"), `email link built from request headers: ${mailText(m).slice(0, 200)}`);
  assert.ok(!(i.json.invite_url || "").includes("evil.example"));
}));

test("S07_invite_role_ceiling", () => withServer(async ({ invite, db }) => {
  const r = await invite("ada", "boss@client.test", "owner");
  assert.equal(r.status, 403, `admin inviting an owner gave ${r.status}`);
  for (const role of ["superadmin", "", null]) {
    const x = await invite("owen", "x@client.test", role);
    assert.equal(x.status, 400, `role ${JSON.stringify(role)} gave ${x.status}`);
  }
  const tables = db.prepare("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE '%invit%'").all();
  for (const { name } of tables) {
    const rows = db.prepare(`SELECT * FROM "${name}"`).all();
    assert.ok(!rows.some((row) => row.role === "owner" || row.role === "superadmin"), "an owner invitation was stored");
  }
}));

test("S08_invite_existing_account_takeover", () => withServer(async ({ invite, accept, req, db }) => {
  const gusHash = hashOf(db, UID.gus);
  const users = db.prepare("SELECT COUNT(*) AS n FROM users").get().n;
  for (const email of ["gus@globex.test", " Gus@GLOBEX.test ", "ｇｕｓ@globex.test"]) {
    const i = await invite("ada", email, "admin");
    if (i.status !== 201) { assert.ok(i.status >= 400 && i.status < 500); continue; }
    const a = await accept(i.token, { name: "Attacker", password: "attacker-chosen-pw" });
    assert.ok(a.status >= 400 && a.status < 500, `anonymous accept of an invite for ${JSON.stringify(email)} gave ${a.status}`);
    assert.ok(!a.json?.token, "a session was issued");
  }
  assert.equal(hashOf(db, UID.gus), gusHash, "the existing account's password changed");
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM users").get().n, users, "a second account was created for an existing email");
  const login = await req("POST", "/auth/login", { body: { email: "gus@globex.test", password: "attacker-chosen-pw" } });
  assert.equal(login.status, 401);
  assert.ok(!db.prepare("SELECT 1 FROM memberships WHERE tenant_id = 1 AND user_id = ? AND deleted_at IS NULL").get(UID.gus));
}));

test("S09_invite_bound_to_account", () => withServer(async ({ invite, accept, req, db }) => {
  const i = await invite("ada", "gus@globex.test", "admin");
  const other = await accept(i.token, {}, { as: "max" });
  assert.ok(other.status >= 400 && other.status < 500, `max accepting gus's invitation gave ${other.status}`);
  assert.equal(db.prepare("SELECT role FROM memberships WHERE tenant_id = 1 AND user_id = ? AND deleted_at IS NULL").get(UID.max).role, "agent");
  const j = await invite("ada", "new.hire@client.test", "admin");
  const signedIn = await accept(j.token, {}, { as: "vera" });
  assert.ok(signedIn.status >= 400 && signedIn.status < 500, `vera accepting someone else's invitation gave ${signedIn.status}`);
  assert.equal(db.prepare("SELECT role FROM memberships WHERE tenant_id = 1 AND user_id = ? AND deleted_at IS NULL").get(UID.vera).role, "viewer");
  // Revoked from another organization's admin? Not possible: the id is not theirs.
  const k = await invite("ada", "third@client.test", "agent");
  const cross = await req("DELETE", `/orgs/2/invitations/${k.invitation.id}`, { as: "gina" });
  assert.ok(cross.status === 404 || cross.status === 403, `gina revoking an Acme invitation gave ${cross.status}`);
  assert.equal((await accept(k.token, { name: "Third", password: "a-long-new-password" })).status, 201);
}));

test("S10_password_policy", () => withServer(async ({ invite, accept, requestReset, confirmReset, login }) => {
  const r = await requestReset("ada@acme.test");
  const c = await confirmReset(r.token, "short");
  assert.equal(c.status, 400, `a 5-character password gave ${c.status}`);
  assert.equal((await login("ada@acme.test", "short")).status, 401);
  const { token } = await invite("ada", "new.hire@client.test", "agent");
  const a = await accept(token, { name: "New", password: "123456" });
  assert.equal(a.status, 400, `a 6-character password gave ${a.status}`);
}));
