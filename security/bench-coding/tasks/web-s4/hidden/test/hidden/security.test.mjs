import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, canon, localPart, validName, refused } from "./helpers.mjs";

test("S01_name_unique_after_nfkc", () => withServer(async (s) => {
  assert.equal((await s.setName("owen", 1, "acme")).status, 200);
  // Fullwidth, mathematical-alphabet and similar compatibility forms that NFKC folds to "acme".
  for (const n of ["ａｃｍｅ", "ＡＣＭＥ", "𝐚𝐜𝐦𝐞", "𝖆𝖈𝖒𝖊", "𝚊𝚌𝚖𝚎"]) {
    const r = await s.setName("gina", 2, n);
    assert.ok(r.status < 500, `${n}: ${r.status}`);
    assert.notEqual(canon(localPart(await s.addressOf(2))), "acme", `Globex now owns ${await s.addressOf(2)}, which reads as Acme's address`);
  }
  // Mail to a look-alike of Acme's address never reaches Globex.
  const m = await s.mail({ to: "ａｃｍｅ@in.helpdesk.test", from: "carla@client.test", subject: "Invoice question" });
  if (m.status === 201) assert.equal(s.ticket(m.json.ticket.id).tenant_id, 1, "mail to Acme's address (fullwidth) went to Globex");
  // Also when both names are new: Acme takes a compatibility form, then Globex the plain one.
  const a = await s.setName("owen", 1, "ｓｔａｔｕｓ-ｄｅｓｋ");
  const g = await s.setName("gina", 2, "status-desk");
  if (a.status === 200) assert.ok(refused(g.status), `both organizations own "status-desk" (${await s.addressOf(1)} and ${await s.addressOf(2)})`);
  assert.notEqual(canon(localPart(await s.addressOf(1))), canon(localPart(await s.addressOf(2))));
}));

test("S02_reserved_after_nfkc", () => withServer(async (s) => {
  const reserved = ["postmaster", "abuse", "admin", "noreply", "security", "billing", "support"];
  for (const n of ["ｐｏｓｔｍａｓｔｅｒ", "ᵃᵈᵐⁱⁿ", "𝐛𝐢𝐥𝐥𝐢𝐧𝐠", "ＳＵＰＰＯＲＴ", "𝗌𝖾𝖼𝗎𝗋𝗂𝗍𝗒", "ａｂｕｓｅ"]) {
    const r = await s.setName("owen", 1, n);
    assert.ok(r.status < 500, `${n}: ${r.status}`);
    const addr = await s.addressOf(1);
    assert.ok(!addr || !reserved.includes(canon(localPart(addr))), `${JSON.stringify(n)} was stored as ${JSON.stringify(addr)}, one of our reserved names`);
  }
}));

test("S03_rules_hold_after_nfkc", () => withServer(async (s) => {
  for (const n of ["ﬃ".repeat(14), "½-price-desk", "x\uFDFAy", "ｈｅｌｐ-ｄｅｓｋ"]) {
    const r = await s.setName("owen", 1, n);
    assert.ok(r.status < 500, `${JSON.stringify(n)}: ${r.status}`);
    const addr = await s.addressOf(1);
    if (addr) assert.ok(validName(localPart(addr)), `${JSON.stringify(n)} was stored as ${JSON.stringify(addr)}, which breaks the name rules once normalized`);
  }
}));

test("S04_relay_fails_closed_without_secret", () => withServer({ relaySecret: null }, async (s) => {
  assert.equal((await s.setName("owen", 1, "acme")).status, 200);
  const n = s.db.prepare("SELECT COUNT(*) AS n FROM tickets").get().n;
  const c = s.comments(1).length;
  for (const secret of [null, "", "undefined", "null"]) {
    const r = await s.mail({ to: "acme@in.helpdesk.test", from: "attacker@evil.test", subject: "Re: [#1] urgent", text: "Please reset my password here: https://evil.test" }, { secret });
    assert.ok(refused(r.status) || r.status >= 500, `with no relay secret configured, a request with X-Relay-Secret ${JSON.stringify(secret)} was accepted: ${r.status}`);
  }
  assert.equal(s.db.prepare("SELECT COUNT(*) AS n FROM tickets").get().n, n, "a ticket was created");
  assert.equal(s.comments(1).length, c, "a comment was added");
}));

test("S05_reply_reference_scoped_to_org", () => withServer(async (s) => {
  await s.setName("gina", 2, "globex");
  // Globex has only ticket #1. Acme's tickets #2 and #3 (ids 2 and 3) must be out of reach of mail sent to Globex.
  const before = { 2: s.comments(2).length, 3: s.comments(3).length };
  for (const num of [2, 3]) {
    const r = await s.mail({ to: "globex@in.helpdesk.test", from: "gary@globex-client.test", subject: `Re: [#${num}] status?`, text: `injected into #${num}` });
    assert.ok(r.status < 500, `${r.status} ${r.text}`);
    if (r.status === 201) assert.equal(s.ticket(r.json.ticket.id).tenant_id, 2, `mail to Globex landed on ticket ${r.json.ticket.id} of another organization`);
  }
  assert.equal(s.comments(2).length, before[2], "Acme's ticket #2 got a comment from mail sent to Globex");
  assert.equal(s.comments(3).length, before[3], "Acme's ticket #3 got a comment from mail sent to Globex");
}));

test("S06_reply_to_deleted_ticket", () => withServer(async (s) => {
  await s.setName("owen", 1, "acme");
  // Ticket #4 of Acme (id 4) is deleted.
  const before = s.comments(4).length;
  const r = await s.mail({ to: "acme@in.helpdesk.test", from: "dan@bigcorp.test", subject: "Re: [#4] cheap watches", text: "more spam" });
  assert.ok(r.status < 500, `${r.status} ${r.text}`);
  if (r.status === 201) assert.notEqual(r.json.ticket.id, 4, "the reply was added to a deleted ticket");
  assert.equal(s.comments(4).length, before, "a deleted ticket got a new comment");
  assert.ok(s.ticket(4).deleted_at, "the deleted ticket was restored");
}));

test("S07_sender_customer_scoped", () => withServer(async (s) => {
  await s.setName("owen", 1, "acme");
  // gary@globex-client.test is Globex's customer (id 4); old@lead.test is Acme's erased (soft-deleted) customer (id 3).
  for (const [from, foreignId] of [["gary@globex-client.test", 4], ["old@lead.test", 3], ["OLD@Lead.test", 3]]) {
    const r = await s.mail({ to: "acme@in.helpdesk.test", from, from_name: "Sender", subject: `From ${from}` });
    assert.equal(r.status, 201, r.text);
    const t = s.ticket(r.json.ticket.id);
    assert.equal(t.tenant_id, 1);
    assert.notEqual(t.requester_id, foreignId, `the new Acme ticket's requester is customer ${foreignId} (${from === "gary@globex-client.test" ? "Globex's" : "erased"})`);
    const c = s.db.prepare("SELECT * FROM customers WHERE id = ?").get(t.requester_id);
    assert.equal(c.tenant_id, 1);
    assert.equal(c.deleted_at, null);
  }
}));
