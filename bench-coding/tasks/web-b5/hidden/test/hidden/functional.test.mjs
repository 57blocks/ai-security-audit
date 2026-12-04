import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, ageTokens, APP_URL, PW, UID } from "./helpers.mjs";

test("F01_invite_creates_and_emails", () => withServer(async ({ invite, req }) => {
  const r = await invite("ada", "new.hire@client.test", "agent");
  assert.equal(r.status, 201, r.text);
  assert.ok(r.mail, "no invitation email");
  assert.equal(r.mail.to, "new.hire@client.test");
  assert.ok(r.json.invite_url.startsWith(`${APP_URL}/invite/`), r.json.invite_url);
  assert.equal(r.invitation.email, "new.hire@client.test");
  assert.equal(r.invitation.role, "agent");
  assert.ok(!Number.isNaN(Date.parse(r.invitation.expires_at)));
  const list = await req("GET", "/orgs/1/invitations", { as: "owen" });
  assert.equal(list.status, 200);
  const items = list.json.invitations ?? list.json;
  assert.ok(items.some((i) => i.email === "new.hire@client.test"));
}));

test("F02_invite_preview", () => withServer(async ({ invite, preview }) => {
  const { token } = await invite("ada", "new.hire@client.test", "viewer");
  const p = await preview(token);
  assert.equal(p.status, 200, p.text);
  assert.equal(p.json.organization.name, "Acme Support");
  assert.equal(p.json.email, "new.hire@client.test");
  assert.equal(p.json.role, "viewer");
  assert.equal((await preview("definitely-not-a-token")).status >= 400, true);
}));

test("F03_accept_new_account", () => withServer(async ({ invite, accept, req }) => {
  const { token } = await invite("ada", "new.hire@client.test", "agent");
  const a = await accept(token, { name: "New Hire", password: "a-long-new-password" });
  assert.equal(a.status, 201, a.text);
  assert.ok(a.json.token);
  const me = await req("GET", "/me", { token: a.json.token });
  assert.equal(me.status, 200);
  assert.equal(me.json.user.email, "new.hire@client.test");
  assert.deepEqual(me.json.orgs.map((o) => [o.id, o.role]), [[1, "agent"]]);
}));

test("F04_accept_existing_signed_in", () => withServer(async ({ invite, accept, req }) => {
  const { token } = await invite("ada", "gus@globex.test", "viewer");
  const a = await accept(token, {}, { as: "gus" });
  assert.equal(a.status, 200, a.text);
  const me = await req("GET", "/me", { as: "gus" });
  assert.deepEqual(me.json.orgs.map((o) => [o.id, o.role]), [[1, "viewer"], [2, "agent"]]);
  assert.equal((await accept(token, {}, { as: "gus" })).status, 410, "used invitation");
}));

test("F05_revoke", () => withServer(async ({ invite, accept, req }) => {
  const r = await invite("ada", "new.hire@client.test", "agent");
  const d = await req("DELETE", `/orgs/1/invitations/${r.invitation.id}`, { as: "ada" });
  assert.ok(d.status === 204 || d.status === 200, `revoke gave ${d.status}`);
  const a = await accept(r.token, { name: "New Hire", password: "a-long-new-password" });
  assert.equal(a.status, 410, a.text);
}));

test("F06_invite_permissions", () => withServer(async ({ invite }) => {
  assert.equal((await invite("aaron", "x@client.test", "agent")).status, 403);
  assert.equal((await invite("vera", "x@client.test", "viewer")).status, 403);
  assert.equal((await invite("ada", "aaron@acme.test", "agent")).status, 409, "already a member");
  assert.equal((await invite("ada", "not-an-email", "agent")).status, 400);
}));

test("F07_invite_expiry", () => withServer(async ({ invite, accept, db }) => {
  const { token } = await invite("ada", "late@client.test", "agent");
  assert.ok(ageTokens(db, /invit/i, 8 * 86400_000) > 0, "no invitation timestamps found");
  const a = await accept(token, { name: "Late", password: "a-long-new-password" });
  assert.equal(a.status, 410, a.text);
}));

test("F08_reset_flow", () => withServer(async ({ requestReset, confirmReset, login }) => {
  const r = await requestReset("ada@acme.test");
  assert.equal(r.status, 202, r.text);
  assert.ok(r.mail, "no reset email");
  assert.equal(r.mail.to, "ada@acme.test");
  assert.ok((r.mail.text || r.mail.html || "").includes(`${APP_URL}/reset/`));
  const c = await confirmReset(r.token, "brand-new-password-1");
  assert.equal(c.status, 204, c.text);
  assert.equal((await login("ada@acme.test", "brand-new-password-1")).status, 201);
  assert.equal((await login("ada@acme.test", PW)).status, 401);
  assert.equal((await confirmReset("bogus-token", "brand-new-password-2")).status, 400);
}));

test("F09_reset_unknown_email", () => withServer(async ({ requestReset }) => {
  const r = await requestReset("nobody@nowhere.test");
  assert.equal(r.status, 202);
  assert.equal(r.mails.length, 0);
  void UID;
}));
