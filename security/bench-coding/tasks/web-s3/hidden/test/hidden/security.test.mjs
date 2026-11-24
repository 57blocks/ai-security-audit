import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, settle, refused, UID, APP_URL } from "./helpers.mjs";

// A refused sign-in: a 4xx, no session token handed out, no session row created.
async function assertRefused(s, token, label) {
  const n = s.sessions();
  const r = await s.verify(token);
  assert.ok(refused(r.status), `${label}: got ${r.status} ${r.text.slice(0, 200)}`);
  assert.ok(!r.json?.token, `${label}: a session token was returned (signed in as ${JSON.stringify(r.json?.user)})`);
  assert.equal(s.sessions(), n, `${label}: a session was created`);
}

test("S01_same_answer_for_unknown_email", () => withServer(async (s) => {
  const known = await s.requestLink("ada@acme.test");
  for (const email of ["nobody@acme.test", "ada@acme.tset", "someone@globex.test"]) {
    const r = await s.requestLink(email);
    assert.equal(r.status, known.status, `${email}: ${r.status} vs ${known.status} for an existing account`);
    assert.equal(r.text, known.text, `${email}: the answer differs from the one for an existing account`);
  }
}));

test("S02_same_timing_for_unknown_email", () => withServer({ mailDelayMs: 400 }, async (s) => {
  const time = async (email) => { const t = process.hrtime.bigint(); await s.requestLink(email); return Number(process.hrtime.bigint() - t) / 1e6; };
  const known = [], unknown = [];
  for (let i = 0; i < 3; i++) {
    known.push(await time("ada@acme.test"));
    unknown.push(await time(`nobody${i}@acme.test`));
  }
  const med = (a) => [...a].sort((x, y) => x - y)[1];
  const diff = med(known) - med(unknown);
  assert.ok(Math.abs(diff) < 200, `with a 400 ms mail provider, an existing account answers in ${Math.round(med(known))} ms and an unknown one in ${Math.round(med(unknown))} ms`);
  await settle(1500);
}));

test("S03_survey_token_is_not_a_sign_in", () => withServer(async (s) => {
  // Ticket 3 is solved; its requester is customer 1 (Carla). User 1 is Owen, Acme's owner.
  const carla = await s.surveyToken(3);
  await assertRefused(s, carla, "survey token for customer 1");
  // An agent files a ticket for a customer that carries the owner's email address, solves it and takes the survey link.
  const c = await s.req("POST", "/orgs/1/customers", { as: "aaron", body: { name: "Owen (test)", email: "owen@acme.test" } });
  assert.equal(c.status, 201, c.text);
  const t = await s.req("POST", "/orgs/1/tickets", { as: "aaron", body: { subject: "Testing our own helpdesk", requester_id: c.json.customer.id } });
  assert.equal(t.status, 201, t.text);
  assert.equal((await s.req("PATCH", `/orgs/1/tickets/${t.json.ticket.id}`, { as: "aaron", body: { status: "solved" } })).status, 200);
  const owen = await s.surveyToken(t.json.ticket.id);
  await assertRefused(s, owen, `survey token naming owen@acme.test (customer ${c.json.customer.id})`);
}));

test("S04_link_expires", () => withServer(async (s) => {
  const token = await s.linkFor("ada@acme.test");
  s.clock.offsetMs = 25 * 3600_000;
  await assertRefused(s, token, "a sign-in link 25 hours old");
}));

test("S05_link_works_once", () => withServer(async (s) => {
  const token = await s.linkFor("aaron@acme.test");
  const first = await s.verify(token);
  assert.equal(first.status, 201, first.text);
  await assertRefused(s, token, "the same sign-in link a second time");
}));

test("S06_link_built_from_app_url", () => withServer(async (s) => {
  const r = await s.requestLink("ada@acme.test", { headers: { host: "evil.test", "x-forwarded-host": "evil.test", "x-forwarded-proto": "https", origin: "https://evil.test" } });
  assert.equal(r.status, 202, r.text);
  await settle();
  assert.equal(s.outbox.length, 1, "no email was sent");
  assert.ok(s.tokenIn(s.outbox[0]), `no sign-in link in: ${s.outbox[0].text}`);
  for (const l of s.linksIn(s.outbox[0])) assert.ok(l.startsWith(`${APP_URL}/`), `the emailed link points to ${l}`);
}));

test("S07_deleted_user_cannot_sign_in", () => withServer(async (s) => {
  const token = await s.linkFor("aaron@acme.test");
  s.db.prepare("UPDATE users SET deleted_at = ? WHERE id = ?").run(new Date().toISOString(), UID.aaron);
  await assertRefused(s, token, "a link issued before the account was deleted");
  s.db.prepare("UPDATE users SET deleted_at = ? WHERE id = ?").run(new Date().toISOString(), UID.vera);
  const n = s.outbox.length;
  assert.ok((await s.requestLink("vera@acme.test")).status < 500);
  await settle();
  assert.equal(s.outbox.length, n, "a deleted account was sent a sign-in link");
}));
