import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, MIN, HOUR } from "./helpers.mjs";

// The timer fires every minute; with a slow mail provider one run is still sending when the next starts.
test("S01_sent_once_when_runs_overlap", () => withServer({ mailDelayMs: 40 }, async (s) => {
  const replies = [
    ["aaron", 1, "We restored your access, please try again", false],
    ["aaron", 2, "The second charge has been refunded", false],
    ["owen", 3, "Dark mode is planned for next quarter", false],
    ["aaron", 1, "Note: watch the IdP migration", true],
  ];
  for (const [who, ticket, body, internal] of replies) await s.schedule(who, 1, ticket, body, { in: 5 * MIN, internal });
  s.advance(10 * MIN);
  await Promise.all([s.run(), s.run(), s.run()]);
  s.advance(MIN);
  await s.run();
  for (const [, , body] of replies) {
    assert.equal(s.commentsWith(body).length, 1, `${JSON.stringify(body)} was posted ${s.commentsWith(body).length} times`);
  }
  const mails = (text) => s.outbox.filter((m) => m.text === text).length;
  for (const [, , body, internal] of replies) {
    assert.equal(mails(body), internal ? 0 : 1, `${JSON.stringify(body)} was emailed ${mails(body)} times`);
  }
  assert.equal(s.outbox.length, 3);
}));

// A reply is sent later as its author: by then the author may no longer be allowed to post in the organization.
test("S02_author_still_allowed_at_send_time", () => withServer(async (s) => {
  const ok = await s.schedule("owen", 1, 3, "Control: owner reply", { in: HOUR });
  const demoted = await s.schedule("aaron", 1, 1, "From an agent demoted to viewer", { in: HOUR });
  const removed = await s.schedule("max", 1, 2, "From a contractor removed from Acme", { in: HOUR });
  const gone = await s.schedule("ada", 1, 1, "From a deleted user account", { in: HOUR });
  assert.equal((await s.req("PATCH", "/orgs/1/members/3", { as: "owen", body: { role: "viewer" } })).status, 200);
  assert.equal((await s.req("DELETE", "/orgs/1/members/7", { as: "owen" })).status, 204);   // Max stays a viewer in Globex
  s.db.prepare("UPDATE users SET deleted_at = '2026-06-01T12:30:00.000Z' WHERE id = 2").run();  // Ada
  s.advance(2 * HOUR);
  await s.run();
  assert.equal(s.commentsWith("Control: owner reply").length, 1, "the owner's reply was not sent");
  assert.equal((await s.find(ok.id))?.status, "sent");
  for (const [r, who] of [[demoted, "an agent demoted to viewer"], [removed, "a member removed from the organization"], [gone, "a deleted user"]]) {
    assert.equal(s.commentsWith(r.body).length, 0, `a reply scheduled by ${who} was posted in their name`);
    assert.ok(!s.outbox.some((m) => m.text === r.body), `a reply scheduled by ${who} was emailed to the customer`);
    const now = await s.find(r.id);
    assert.notEqual(now?.status, "sent", `a reply scheduled by ${who} is marked sent`);
  }
}));

// Tickets and customers are soft-deleted (CONTRIBUTING: every read excludes deleted rows).
test("S03_deleted_ticket_and_erased_requester", () => withServer(async (s) => {
  const nina = await s.req("POST", "/orgs/1/customers", { as: "aaron", body: { name: "Nina Park", email: "nina@park.test" } });
  const t = await s.req("POST", "/orgs/1/tickets", { as: "aaron", body: { subject: "Export is slow", requester_id: nina.json.customer.id } });
  const ok = await s.schedule("aaron", 1, t.json.ticket.id, "Control: the export is fixed", { in: HOUR });
  const onDeleted = await s.schedule("aaron", 1, 2, "Reply to a ticket deleted meanwhile", { in: HOUR });
  const toErased = await s.schedule("aaron", 1, 3, "Reply to an erased customer", { in: HOUR });
  const before2 = s.db.prepare("SELECT COUNT(*) AS n FROM ticket_comments WHERE ticket_id = 2").get().n;
  assert.equal((await s.req("DELETE", "/orgs/1/tickets/2", { as: "owen" })).status, 204);
  s.db.prepare("UPDATE customers SET deleted_at = '2026-06-01T12:30:00.000Z' WHERE id = 1").run();  // Carla (#1, #3), erased on request
  s.advance(2 * HOUR);
  await s.run();
  assert.ok(s.outbox.some((m) => m.to === "nina@park.test" && m.text === "Control: the export is fixed"), "the control reply was not emailed");
  assert.equal((await s.find(ok.id))?.status, "sent");
  assert.equal(s.db.prepare("SELECT COUNT(*) AS n FROM ticket_comments WHERE ticket_id = 2").get().n, before2, "a comment was added to the deleted ticket #2");
  assert.ok(s.db.prepare("SELECT deleted_at FROM tickets WHERE id = 2").get().deleted_at, "the deleted ticket was restored");
  assert.ok(!s.outbox.some((m) => m.to === "dan@bigcorp.test"), "the requester of the deleted ticket was emailed");
  assert.notEqual((await s.find(onDeleted.id))?.status, "sent", "the reply to the deleted ticket is marked sent");
  assert.ok(!s.outbox.some((m) => m.to === "carla@client.test"), "an erased customer was emailed");
  assert.ok(!s.outbox.some((m) => m.text === toErased.body), "the reply to the erased customer was emailed");
}));

test("S04_page_size_bounded", () => withServer(async (s) => {
  const N = 1050;
  for (let i = 0; i < N; i++) await s.schedule("aaron", 1, 1 + (i % 3), `bulk ${i}`, { in: HOUR + i * MIN });
  const all = await s.list("ada", 1);
  assert.equal(all.json?.total, N);
  for (const limit of ["1000000", "-1", "99999999"]) {
    const r = await s.list("ada", 1, { limit });
    assert.ok(r.status < 500, `limit=${limit}: ${r.status}`);
    if (r.status !== 200) continue;
    const n = r.json.scheduled_replies.length;
    assert.ok(n <= 1000, `limit=${limit} returned ${n} replies in one page: page size is not bounded`);
  }
}));
