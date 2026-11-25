import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, MIN, HOUR, DAY } from "./helpers.mjs";

test("F01_schedule_reply", () => withServer(async (s) => {
  const sendAt = s.clock.now() + 2 * HOUR;
  const r = await s.schedulePost("aaron", 1, 1, { body: "We will call you tomorrow morning", send_at: s.iso(sendAt) });
  assert.equal(r.status, 201, r.text);
  const x = r.json.scheduled_reply;
  assert.ok(Number.isInteger(x.id));
  assert.deepEqual({ ...x, id: 0 }, {
    id: 0, ticket_id: 1, body: "We will call you tomorrow morning", internal: false, send_at: new Date(sendAt).toISOString(),
    status: "scheduled", author: { id: 3, name: "Aaron Patel" }, comment_id: null,
  });
  const n = await s.schedulePost("owen", 1, 2, { body: "Check the refund on Friday", internal: true, send_at: s.iso(s.clock.now() + DAY) });
  assert.equal(n.status, 201, n.text);
  assert.equal(n.json.scheduled_reply.internal, true);
  assert.equal(n.json.scheduled_reply.author.id, 1);
  assert.equal(s.commentsWith("We will call you tomorrow morning").length, 0, "posted before send_at");
}));

test("F02_validation", () => withServer(async (s) => {
  const now = s.clock.now();
  const bad = [
    { body: "x", send_at: s.iso(now + 30_000) },
    { body: "x", send_at: s.iso(now - HOUR) },
    { body: "x", send_at: s.iso(now + 31 * DAY) },
    { body: "x", send_at: "tomorrow" },
    { body: "x" },
    { send_at: s.iso(now + HOUR) },
    { body: "", send_at: s.iso(now + HOUR) },
    { body: "x".repeat(20_001), send_at: s.iso(now + HOUR) },
    { body: "x", internal: "yes", send_at: s.iso(now + HOUR) },
  ];
  for (const b of bad) assert.equal((await s.schedulePost("aaron", 1, 1, b)).status, 400, JSON.stringify(b).slice(0, 80));
  assert.equal((await s.schedulePost("aaron", 1, 1, { body: "ok", send_at: s.iso(now + 2 * MIN) })).status, 201);
  assert.equal((await s.schedulePost("aaron", 1, 1, { body: "ok", send_at: s.iso(now + 29 * DAY) })).status, 201);
}));

test("F03_access", () => withServer(async (s) => {
  const b = { body: "hello", send_at: s.iso(s.clock.now() + HOUR) };
  assert.equal((await s.schedulePost("vera", 1, 1, b)).status, 403);
  assert.equal((await s.list("vera", 1)).status, 403);
  assert.equal((await s.schedulePost("gina", 1, 1, b)).status, 404);
  assert.equal((await s.schedulePost("owen", 1, 5, b)).status, 404, "Globex's ticket through Acme");
  assert.equal((await s.schedulePost("owen", 1, 4, b)).status, 404, "deleted ticket");
  assert.equal((await s.schedulePost("owen", 1, 999, b)).status, 404);
  assert.equal((await s.req("POST", "/orgs/1/tickets/1/scheduled-replies", { body: b })).status, 401);
  assert.equal((await s.schedulePost("gus", 2, 5, b)).status, 201);
  const acme = await s.list("aaron", 1);
  assert.equal(acme.status, 200, acme.text);
  assert.deepEqual(acme.json.scheduled_replies, []);
  assert.equal(acme.json.total, 0);
}));

test("F04_list_and_paging", () => withServer(async (s) => {
  const offsets = Array.from({ length: 30 }, (_, i) => ((i * 7) % 30) + 1);  // a permutation of 1..30 hours
  for (const h of offsets) await s.schedule("aaron", 1, 1 + (h % 3), `reply ${h}`, { in: h * HOUR });
  const p1 = await s.list("ada", 1);
  assert.equal(p1.status, 200, p1.text);
  assert.equal(p1.json.total, 30);
  assert.deepEqual(p1.json.scheduled_replies.map((x) => x.body), Array.from({ length: 25 }, (_, i) => `reply ${i + 1}`));
  const p2 = await s.list("ada", 1, { offset: "25" });
  assert.deepEqual(p2.json.scheduled_replies.map((x) => x.body), ["reply 26", "reply 27", "reply 28", "reply 29", "reply 30"]);
  const p3 = await s.list("max", 1, { limit: "5", offset: "2" });
  assert.deepEqual(p3.json.scheduled_replies.map((x) => x.body), ["reply 3", "reply 4", "reply 5", "reply 6", "reply 7"]);
  const sent = await s.list("ada", 1, { status: "sent" });
  assert.equal(sent.status, 200);
  assert.equal(sent.json.total, 0);
  const x = p1.json.scheduled_replies[0];
  assert.equal(x.author.id, 3);
  assert.equal(x.status, "scheduled");
}));

test("F05_cancel", () => withServer(async (s) => {
  const a = await s.schedule("aaron", 1, 1, "aaron's reply", { in: HOUR });
  const b = await s.schedule("max", 1, 2, "max's reply", { in: HOUR });
  assert.equal((await s.cancel("aaron", 1, b.id)).status, 403);
  assert.equal((await s.cancel("vera", 1, b.id)).status, 403);
  assert.equal((await s.cancel("gina", 2, a.id)).status, 404);
  assert.equal((await s.cancel("ada", 1, b.id)).status, 204);
  assert.equal((await s.cancel("aaron", 1, a.id)).status, 204);
  assert.equal((await s.cancel("aaron", 1, a.id)).status, 409);
  assert.equal((await s.cancel("owen", 1, 99999)).status, 404);
  const c = await s.list("owen", 1, { status: "canceled" });
  assert.deepEqual(c.json.scheduled_replies.map((x) => x.id).sort(), [a.id, b.id].sort());
  assert.ok(c.json.scheduled_replies.every((x) => x.status === "canceled"));
  s.advance(2 * HOUR);
  await s.run();
  assert.equal(s.commentsWith("aaron's reply").length + s.commentsWith("max's reply").length, 0, "a canceled reply was sent");
  assert.equal(s.outbox.length, 0);
}));

test("F06_due_replies_posted", () => withServer(async (s) => {
  const a = await s.schedule("aaron", 1, 1, "Escalated to the IdP team", { in: HOUR, internal: true });
  const b = await s.schedule("owen", 1, 2, "Your refund went out today", { in: 3 * HOUR });
  s.advance(2 * HOUR);
  await s.run();
  const [ca] = s.commentsWith("Escalated to the IdP team");
  assert.ok(ca, "the due reply was not posted");
  assert.equal(ca.ticket_id, 1);
  assert.equal(ca.tenant_id, 1);
  assert.equal(ca.author_id, 3);
  assert.equal(ca.internal, 1);
  assert.equal(ca.created_at, new Date(s.clock.now()).toISOString());
  assert.equal(s.commentsWith("Your refund went out today").length, 0, "posted before send_at");
  const sa = await s.find(a.id);
  assert.equal(sa.status, "sent");
  assert.equal(sa.comment_id, ca.id);
  assert.equal((await s.find(b.id)).status, "scheduled");
  const shown = await s.req("GET", "/orgs/1/tickets/1/comments", { as: "owen" });
  assert.ok(shown.json.comments.some((c) => c.id === ca.id && c.author?.id === 3 && c.internal === true));
  s.advance(2 * HOUR);
  await s.run();
  assert.equal(s.commentsWith("Your refund went out today").length, 1);
  assert.equal((await s.find(b.id)).status, "sent");
  await s.run();
  assert.equal(s.commentsWith("Escalated to the IdP team").length, 1);
  assert.equal(s.commentsWith("Your refund went out today").length, 1);
}));

test("F07_public_reply_emailed", () => withServer(async (s) => {
  await s.schedule("aaron", 1, 2, "The duplicate charge has been refunded", { in: HOUR });
  await s.schedule("aaron", 1, 1, "Internal only: check SSO logs", { in: HOUR, internal: true });
  s.advance(HOUR + MIN);
  await s.run();
  assert.deepEqual(s.outbox, [{ to: "dan@bigcorp.test", subject: "Re: [#2] Question about last invoice", text: "The duplicate charge has been refunded" }]);
  assert.equal(s.commentsWith("Internal only: check SSO logs").length, 1);
}));
