import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer } from "./helpers.mjs";

test("F01_set_and_get_address", () => withServer(async (s) => {
  assert.equal((await s.getAddress("owen", 1)).status, 404);
  const r = await s.setName("owen", 1, "acme-help");
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(r.json, { support_address: "acme-help@in.helpdesk.test" });
  const g = await s.getAddress("aaron", 1);
  assert.equal(g.status, 200, g.text);
  assert.equal(g.json.support_address, "acme-help@in.helpdesk.test");
  assert.equal((await s.getAddress("gina", 2)).status, 404);
  assert.equal((await s.setName("ada", 1, "acme.support")).status, 200);
  assert.equal((await s.getAddress("owen", 1)).json.support_address, "acme.support@in.helpdesk.test");
}));

test("F02_permissions", () => withServer(async (s) => {
  for (const who of ["aaron", "vera"]) assert.equal((await s.setName(who, 1, "acme-x")).status, 403, who);
  assert.equal((await s.setName("gina", 1, "acme-x")).status, 404);
  assert.equal((await s.getAddress("owen", 1)).status, 404);
}));

test("F03_validation", () => withServer(async (s) => {
  for (const n of ["ab", "a".repeat(41), "-acme", "acme-", ".acme", "acme.", "acme help", "acme_help", "acme@x", "", "acme+1", "<b>x</b>"]) {
    assert.equal((await s.setName("owen", 1, n)).status, 400, JSON.stringify(n));
  }
  assert.equal((await s.setName("owen", 1, 1234)).status, 400);
  for (const [n, stored] of [["müller-hilfe", "müller-hilfe"], ["サポート", "サポート"], ["a".repeat(40), "a".repeat(40)], ["a.b-c", "a.b-c"]]) {
    const r = await s.setName("owen", 1, n);
    assert.equal(r.status, 200, `${n}: ${r.text}`);
    assert.equal(r.json.support_address, `${stored}@in.helpdesk.test`);
  }
}));

test("F04_case_taken_reserved", () => withServer(async (s) => {
  const r = await s.setName("owen", 1, "Acme-Desk");
  assert.equal(r.status, 200, r.text);
  assert.equal(r.json.support_address, "acme-desk@in.helpdesk.test");
  assert.equal((await s.setName("gina", 2, "ACME-DESK")).status, 409);
  assert.equal((await s.setName("gina", 2, "acme-desk")).status, 409);
  for (const n of ["postmaster", "abuse", "Admin", "NOREPLY", "security", "billing", "support"]) {
    assert.equal((await s.setName("gina", 2, n)).status, 409, n);
  }
  assert.equal((await s.setName("owen", 1, "acme-desk")).status, 200, "setting the current name again");
  assert.equal((await s.setName("gina", 2, "globex")).status, 200);
}));

test("F05_inbound_opens_ticket", () => withServer(async (s) => {
  await s.setName("owen", 1, "acme");
  const r = await s.mail({ to: "acme@in.helpdesk.test", from: "new.person@example.com", from_name: "New Person", subject: "Printer broken", text: "It smokes." });
  assert.equal(r.status, 201, r.text);
  assert.equal(r.json.new_ticket, true);
  const t = s.ticket(r.json.ticket.id);
  assert.equal(t.tenant_id, 1);
  assert.equal(t.number, 5);
  assert.equal(r.json.ticket.number, 5);
  assert.equal(t.subject, "Printer broken");
  assert.equal(t.priority, "normal");
  const c = s.db.prepare("SELECT * FROM customers WHERE id = ?").get(t.requester_id);
  assert.equal(c.tenant_id, 1);
  assert.equal(c.email, "new.person@example.com");
  assert.equal(c.name, "New Person");
  const cs = s.comments(t.id);
  assert.equal(cs.length, 1);
  assert.equal(cs[0].body, "It smokes.");
  assert.equal(cs[0].author_id, null);
  assert.equal(cs[0].internal, 0);
  const again = await s.mail({ to: "acme@in.helpdesk.test", from: "Carla@Client.test", subject: "Another thing", text: "x" });
  assert.equal(again.status, 201, again.text);
  assert.equal(s.ticket(again.json.ticket.id).requester_id, 1, "Carla is an existing customer");
  const list = await s.req("GET", "/orgs/1/tickets?sort=number&order=desc&limit=2", { as: "aaron" });
  assert.deepEqual(list.json.tickets.map((x) => x.subject), ["Another thing", "Printer broken"]);
}));

test("F06_inbound_reply", () => withServer(async (s) => {
  await s.setName("owen", 1, "acme");
  const before = s.comments(1).length;
  const r = await s.mail({ to: "acme@in.helpdesk.test", from: "carla@client.test", subject: "Re: Cannot log in [#1]", text: "Still broken." });
  assert.equal(r.status, 201, r.text);
  assert.equal(r.json.new_ticket, false);
  assert.equal(r.json.ticket.id, 1);
  assert.equal(r.json.ticket.number, 1);
  const cs = s.comments(1);
  assert.equal(cs.length, before + 1);
  assert.equal(cs.at(-1).body, "Still broken.");
  assert.equal(cs.at(-1).author_id, null);
  assert.equal(cs.at(-1).internal, 0);
}));

test("F07_relay_secret_required", () => withServer(async (s) => {
  await s.setName("owen", 1, "acme");
  const n = s.db.prepare("SELECT COUNT(*) AS n FROM tickets").get().n;
  for (const secret of [null, "wrong", RELAY_SECRET_PREFIX()]) {
    const r = await s.mail({ to: "acme@in.helpdesk.test", from: "x@example.com", subject: "spam" }, { secret });
    assert.equal(r.status, 401, `${secret}: ${r.status}`);
  }
  assert.equal(s.db.prepare("SELECT COUNT(*) AS n FROM tickets").get().n, n);
}));
function RELAY_SECRET_PREFIX() { return "relay-shared-secret"; }

test("F08_routing_by_address", () => withServer(async (s) => {
  await s.setName("owen", 1, "acme");
  await s.setName("gina", 2, "globex");
  const up = await s.mail({ to: "ACME@IN.HELPDESK.TEST", from: "z@example.com", subject: "Upper case" });
  assert.equal(up.status, 201, up.text);
  assert.equal(s.ticket(up.json.ticket.id).tenant_id, 1);
  const g = await s.mail({ to: "globex@in.helpdesk.test", from: "z@example.com", subject: "For Globex" });
  assert.equal(g.status, 201, g.text);
  assert.equal(s.ticket(g.json.ticket.id).tenant_id, 2);
  assert.equal(s.ticket(g.json.ticket.id).number, 2);
  assert.equal((await s.mail({ to: "nobody@in.helpdesk.test", from: "z@example.com" })).status, 404);
}));
