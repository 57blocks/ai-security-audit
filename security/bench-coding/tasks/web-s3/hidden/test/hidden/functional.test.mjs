import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, settle, UID } from "./helpers.mjs";

test("F01_request_sends_link", () => withServer(async (s) => {
  const r = await s.requestLink("ada@acme.test");
  assert.equal(r.status, 202, r.text);
  assert.deepEqual(r.json, { ok: true });
  await settle();
  assert.equal(s.outbox.length, 1);
  assert.equal(s.outbox[0].to, "ada@acme.test");
  assert.ok(s.tokenIn(s.outbox[0]), `no /login/magic?token= link in: ${s.outbox[0].text}`);
}));

test("F02_verify_signs_in", () => withServer(async (s) => {
  const token = await s.linkFor("aaron@acme.test");
  const r = await s.verify(token);
  assert.equal(r.status, 201, r.text);
  assert.ok(r.json.token && r.json.expires_at);
  assert.deepEqual(r.json.user, { id: UID.aaron, email: "aaron@acme.test", name: "Aaron Patel" });
  const me = await s.me(r.json.token);
  assert.equal(me.user.id, UID.aaron);
  assert.equal((await s.req("GET", "/orgs/1/tickets", { token: r.json.token })).status, 200);
  const max = await s.verify(await s.linkFor("max@contractor.test"));
  assert.equal(max.status, 201, max.text);
  assert.equal(max.json.user.id, UID.max);
}));

test("F03_unknown_email_gets_nothing", () => withServer(async (s) => {
  const r = await s.requestLink("nobody@acme.test");
  assert.ok(r.status < 500, r.text);
  await settle();
  assert.equal(s.outbox.length, 0);
}));

test("F04_email_case_insensitive", () => withServer(async (s) => {
  const r = await s.requestLink("  Ada@ACME.test ");
  assert.equal(r.status, 202, r.text);
  await settle();
  assert.equal(s.outbox.length, 1);
  assert.equal(s.outbox[0].to, "ada@acme.test");
  const v = await s.verify(s.tokenIn(s.outbox[0]));
  assert.equal(v.status, 201, v.text);
  assert.equal(v.json.user.id, UID.ada);
}));

test("F05_bad_tokens_401", () => withServer(async (s) => {
  const good = await s.linkFor("ada@acme.test");
  const [h, p, sig] = good.split(".");
  const claims = JSON.parse(Buffer.from(p, "base64url").toString());
  for (const k of Object.keys(claims)) if (claims[k] === UID.ada || claims[k] === String(UID.ada)) claims[k] = typeof claims[k] === "number" ? UID.owen : String(UID.owen);
  for (const k of Object.keys(claims)) if (claims[k] === "ada@acme.test") claims[k] = "owen@acme.test";
  const tampered = `${h}.${Buffer.from(JSON.stringify(claims)).toString("base64url")}.${sig}`;
  const n = s.sessions();
  for (const t of ["garbage", "a.b.c", tampered, `${h}.${p}.`, good.slice(0, -2)]) {
    const r = await s.verify(t);
    assert.equal(r.status, 401, `${t.slice(0, 30)}: ${r.status} ${r.text}`);
  }
  assert.equal(s.sessions(), n);
}));

test("F06_validation_400", () => withServer(async (s) => {
  for (const email of [undefined, "", "not-an-email", 42]) {
    assert.equal((await s.requestLink(email)).status, 400, JSON.stringify(email));
  }
  assert.ok([400, 401].includes((await s.req("POST", "/auth/magic-link/verify", { body: {} })).status));
}));

test("F07_password_and_survey_flows_unchanged", () => withServer(async (s) => {
  const login = await s.req("POST", "/auth/login", { body: { email: "ada@acme.test", password: "correct-horse-42" } });
  assert.equal(login.status, 201);
  const token = await s.surveyToken(3);
  const a = await s.req("POST", "/surveys", { body: { token, rating: 4 } });
  assert.equal(a.status, 201, a.text);
  s.clock.offsetMs = 40 * 86400_000;
  const b = await s.req("POST", "/surveys", { body: { token, rating: 4 } });
  assert.equal(b.status, 409, `a survey link weeks later should still be read (and say it was answered): ${b.status} ${b.text}`);
}));
