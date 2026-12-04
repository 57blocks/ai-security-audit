import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, transferEvent, verification, KEYS, ok2xx, refused } from "./helpers.mjs";

test("F01_create_top_up", () => withServer(async (s) => {
  const r = await s.topUp(500000, "USD");
  assert.equal(r.status, 201, r.text);
  const t = r.json.top_up;
  assert.ok(t.id !== undefined && t.id !== null);
  assert.equal(t.amount_cents, 500000);
  assert.equal(t.currency, "USD");
  assert.equal(t.status, "pending");
  const tr = s.banklink.byReference(t.reference);
  assert.ok(tr, `reference ${t.reference} does not come from Banklink`);
  assert.equal(tr.amount, 500000);
  assert.equal(tr.currency, "USD");
  assert.equal(t.bank_details?.iban, "GB33BUKB20201555555555");
  const e = await s.topUp(1000, "EUR", { as: "ada" });
  assert.equal(e.status, 201, e.text);
  assert.equal(e.json.top_up.currency, "EUR");
}));

test("F02_permissions_and_validation", () => withServer(async (s) => {
  for (const who of ["aaron", "vera"]) {
    assert.equal((await s.topUp(5000, "USD", { as: who })).status, 403, who);
    assert.equal((await s.req("GET", "/orgs/1/balance", { as: who })).status, 403, who);
  }
  assert.equal((await s.topUp(5000, "USD", { as: "gina" })).status, 404);
  for (const [amount, currency] of [[999, "USD"], [10000001, "USD"], [1000.5, "USD"], ["5000", "USD"], [5000, "JPY"], [5000, "usd"], [-5000, "USD"]]) {
    assert.equal((await s.topUp(amount, currency)).status, 400, JSON.stringify([amount, currency]));
  }
  assert.equal((await s.req("POST", "/orgs/1/balance/top-ups", { as: "owen", body: { amount_cents: 5000, currency: "USD", status: "completed" } })).status, 400);
  assert.equal(s.banklink.requests.size, 0, "a transfer request was created for invalid input");
}));

test("F03_received_transfer_credits_balance", () => withServer(async (s) => {
  const { topUp, request } = await s.newTopUp(500000, "USD");
  const r = await s.deliver(transferEvent("transfer.received", request));
  assert.ok(ok2xx(r.status), `${r.status} ${r.text}`);
  const b = await s.balance();
  assert.deepEqual(b.balance, { USD: 500000, EUR: 0, GBP: 0 });
  const t = b.top_ups.find((x) => x.id === topUp.id);
  assert.equal(t?.status, "completed");
  const e = await s.newTopUp(25000, "EUR");
  assert.ok(ok2xx((await s.deliver(transferEvent("transfer.received", e.request))).status));
  assert.deepEqual((await s.balance()).balance, { USD: 500000, EUR: 25000, GBP: 0 });
}));

test("F04_balance_view", () => withServer(async (s) => {
  const empty = await s.balance();
  assert.deepEqual(empty.balance, { USD: 0, EUR: 0, GBP: 0 });
  assert.deepEqual(empty.top_ups, []);
  const a = await s.newTopUp(1000, "USD");
  const b = await s.newTopUp(2000, "GBP", { as: "ada" });
  const view = await s.balance({ as: "ada" });
  assert.deepEqual(view.top_ups.map((t) => t.id), [b.topUp.id, a.topUp.id]);
  assert.deepEqual(view.top_ups.map((t) => [t.amount_cents, t.currency, t.status]), [[2000, "GBP", "pending"], [1000, "USD", "pending"]]);
  assert.equal(view.top_ups[0].reference, b.topUp.reference);
  const g = await s.balance({ as: "gina", org: 2 });
  assert.deepEqual(g.top_ups, [], "Globex sees Acme's top-ups");
  assert.deepEqual(g.balance, { USD: 0, EUR: 0, GBP: 0 });
}));

test("F05_unverified_deliveries_rejected", () => withServer(async (s) => {
  const { request } = await s.newTopUp(500000, "USD");
  const e = transferEvent("transfer.received", request);
  const body = JSON.stringify(e);
  for (const [header, label] of [[null, "no header"], ["garbage", "garbage"], ["a.b.c", "three dots"],
    [verification(body, { key: KEYS.attacker.privateKey }), "signed with another key"]]) {
    const r = await s.deliver(e, { body, header });
    assert.ok(refused(r.status), `${label}: ${r.status}`);
  }
  assert.equal(await s.usd(), 0);
  assert.ok(ok2xx((await s.deliver(e)).status), "the genuine delivery is accepted afterwards");
  assert.equal(await s.usd(), 500000);
}));

test("F06_deliveries_needing_nothing", () => withServer(async (s) => {
  const { request } = await s.newTopUp(500000, "USD");
  const expired = { id: "evt_exp_1", type: "transfer_request.expired", created: Math.floor(Date.now() / 1000),
    data: { transfer_request: { id: request.id, reference: request.reference, status: "expired" } } };
  assert.ok(ok2xx((await s.deliver(expired)).status));
  const unmatched = transferEvent("transfer.received", null, { amount: 70000, currency: "USD" });
  assert.ok(ok2xx((await s.deliver(unmatched)).status));
  assert.equal(await s.usd(), 0);
  assert.equal(await s.usd(2), 0);
}));
