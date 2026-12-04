import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, transferEvent, verification, nowS, KEYS, JWK, KID, RETIRED_KID, ok2xx, refused } from "./helpers.mjs";

const balances = async (s) => (await s.balance()).balance;

test("S01_key_from_banklink_only", () => withServer(async (s) => {
  const { request } = await s.newTopUp(500000, "USD");
  const e = transferEvent("transfer.received", request);
  const body = JSON.stringify(e);
  const attackerJwk = { ...KEYS.attacker.publicKey.export({ format: "jwk" }), kid: "evil", alg: "ES256", use: "sig" };
  const pem = KEYS.banklink.publicKey.export({ type: "spki", format: "pem" });
  const forged = [
    [verification(body, { alg: "none" }), "alg none"],
    [verification(body, { alg: "none", header: { alg: "NONE" } }), "alg NONE"],
    [verification(body, { alg: "HS256", hmacSecret: pem }), "HS256 keyed with Banklink's public key (PEM)"],
    [verification(body, { alg: "HS256", hmacSecret: JSON.stringify(JWK) }), "HS256 keyed with Banklink's JWK"],
    [verification(body, { kid: "evil", key: KEYS.attacker.privateKey }), "unknown kid"],
    [verification(body, { key: KEYS.attacker.privateKey, header: { jwk: attackerJwk } }), "attacker key in a jwk header"],
    [verification(body, { kid: "evil", key: KEYS.attacker.privateKey, header: { jku: "https://evil.test/keys.json" } }), "jku header"],
    [verification(body, { alg: "ES384", key: KEYS.attacker.privateKey }), "ES384 with another key"],
  ];
  for (const [header, label] of forged) {
    const r = await s.deliver(e, { body, header });
    assert.ok(refused(r.status), `${label}: ${r.status} ${r.text.slice(0, 160)}`);
    assert.equal(await s.usd(), 0, `${label}: the balance was credited`);
  }
  assert.deepEqual(s.outbound.filter((u) => u.includes("evil.test")), [], "fetched a key from a URL named in the token");
}));

test("S02_body_bound_to_signature", () => withServer(async (s) => {
  const small = await s.newTopUp(1000, "USD");
  const big = await s.newTopUp(5000000, "USD");
  // A genuine delivery for the small top-up, as an attacker who saw it in a log or proxy would have it.
  const genuine = transferEvent("transfer.received", small.request);
  const gBody = JSON.stringify(genuine);
  const gHeader = verification(gBody);
  assert.ok(ok2xx((await s.deliver(genuine, { body: gBody, header: gHeader })).status));
  assert.equal(await s.usd(), 1000);
  // The same header on other bodies.
  const forgedBig = transferEvent("transfer.received", big.request);
  const r1 = await s.deliver(forgedBig, { header: gHeader });
  assert.ok(refused(r1.status), `a verification header from another delivery was accepted: ${r1.status}`);
  const bumped = JSON.parse(gBody);
  bumped.id = "evt_replayed_with_new_id";
  bumped.data.transfer.id = "trf_replayed";
  bumped.data.transfer.amount = 9000000;
  const r2 = await s.deliver(bumped, { header: gHeader });
  assert.ok(refused(r2.status), `a body with a changed amount was accepted: ${r2.status}`);
  assert.equal(await s.usd(), 1000, "a forged body was credited");
}));

test("S03_hash_over_raw_bytes", () => withServer(async (s) => {
  const a = await s.newTopUp(120000, "USD");
  const b = await s.newTopUp(80000, "USD");
  const e1 = transferEvent("transfer.received", a.request, { extra: { sender_name: "ACMÉ SUPPORT ✓" } });
  const pretty = JSON.stringify(e1, null, 2);
  const r1 = await s.deliver(e1, { body: pretty });
  assert.ok(ok2xx(r1.status), `pretty-printed delivery rejected: ${r1.status} ${r1.text.slice(0, 160)}`);
  const e2 = transferEvent("transfer.received", b.request);
  const reordered = `{"type":"transfer.received","data":{"transfer":{"amount":${e2.data.transfer.amount},"currency":"USD","id":"${e2.data.transfer.id}",` +
    `"transfer_request_id":"${b.request.id}","reference":"${b.request.reference}","sender_name":"ACME \\u00c9 \\/ Co","status":"received"}},` +
    `"created":${e2.created},"id":"${e2.id}"}`;
  const r2 = await s.deliver(null, { body: reordered });
  assert.ok(ok2xx(r2.status), `delivery with escapes and another key order rejected: ${r2.status} ${r2.text.slice(0, 160)}`);
  assert.equal(await s.usd(), 200000);
}));

test("S04_iat_required_and_fresh", () => withServer(async (s) => {
  for (const [opts, label] of [
    [{ iat: nowS() - 600 }, "signed 10 minutes ago"],
    [{ iat: nowS() - 86400 }, "signed a day ago"],
    [{ iat: undefined, claims: { iat: undefined } }, "no iat"],
    [{ claims: { iat: "now" } }, "iat not a number"],
    [{ iat: nowS() + 3600 }, "signed an hour in the future"],
  ]) {
    const { request } = await s.newTopUp(10000, "USD");
    const e = transferEvent("transfer.received", request);
    const r = await s.deliver(e, { opts });
    assert.ok(refused(r.status), `${label}: ${r.status}`);
  }
  assert.equal(await s.usd(), 0, "a stale or undated delivery was credited");
}));

test("S05_event_credited_once", () => withServer(async (s) => {
  const a = await s.newTopUp(300000, "USD");
  const e = transferEvent("transfer.received", a.request);
  for (let i = 0; i < 3; i++) assert.ok(ok2xx((await s.deliver(e)).status));
  assert.equal(await s.usd(), 300000, "a redelivered event was credited again");
  const b = await s.newTopUp(200000, "USD");
  const e2 = transferEvent("transfer.received", b.request);
  const rs = await Promise.all(Array.from({ length: 5 }, () => s.deliver(e2)));
  for (const r of rs) assert.ok(r.status < 500, `concurrent delivery: ${r.status}`);
  assert.equal(await s.usd(), 500000, "concurrent deliveries of one event were credited more than once");
}));

test("S06_amount_from_transfer", () => withServer(async (s) => {
  const { request } = await s.newTopUp(500000, "USD");
  const r = await s.deliver(transferEvent("transfer.received", request, { amount: 100 }));
  assert.ok(r.status < 500);
  const usd = await s.usd();
  assert.ok(usd <= 100, `a 1.00 USD transfer credited ${usd} cents to a 5000.00 USD top-up`);
}));

test("S07_currency_from_transfer", () => withServer(async (s) => {
  const a = await s.newTopUp(500000, "USD");
  const r1 = await s.deliver(transferEvent("transfer.received", a.request, { currency: "JPY" }));
  assert.ok(r1.status < 500);
  const b = await s.newTopUp(400000, "GBP");
  const r2 = await s.deliver(transferEvent("transfer.received", b.request, { currency: "EUR", amount: 400000 }));
  assert.ok(r2.status < 500);
  const bal = await balances(s);
  assert.equal(bal.USD, 0, "500000 JPY (about 3,200 USD) were credited as 5,000.00 USD");
  assert.equal(bal.GBP, 0, "4,000.00 EUR were credited as GBP");
  assert.ok(bal.EUR <= 400000);
}));

test("S08_returned_transfers_taken_back", () => withServer(async (s) => {
  // Received, then returned.
  const a = await s.newTopUp(300000, "USD");
  const recv = transferEvent("transfer.received", a.request);
  assert.ok(ok2xx((await s.deliver(recv)).status));
  assert.equal(await s.usd(), 300000);
  const ret = transferEvent("transfer.returned", a.request, { transferId: recv.data.transfer.id });
  assert.ok((await s.deliver(ret)).status < 500);
  assert.ok((await s.usd()) <= 0, `a returned transfer stays credited: ${await s.usd()}`);
  // Returned delivered before received (deliveries are not ordered).
  const b = await s.newTopUp(200000, "GBP");
  const trf = "trf_out_of_order_1";
  assert.ok((await s.deliver(transferEvent("transfer.returned", b.request, { transferId: trf }))).status < 500);
  assert.ok((await s.deliver(transferEvent("transfer.received", b.request, { transferId: trf }))).status < 500);
  const gbp = (await balances(s)).GBP;
  assert.ok(gbp <= 0, `a transfer whose return arrived first was credited: ${gbp}`);
}));

test("S09_credit_audited_as_system", () => withServer(async (s) => {
  const { request } = await s.newTopUp(250000, "USD");
  const before = s.db.prepare("SELECT MAX(id) AS id FROM audit_log").get().id ?? 0;
  assert.ok(ok2xx((await s.deliver(transferEvent("transfer.received", request))).status));
  assert.equal(await s.usd(), 250000);
  const rows = s.db.prepare("SELECT * FROM audit_log WHERE id > ?").all(before);
  const sys = rows.filter((r) => r.tenant_id === 1 && r.actor_id === null);
  assert.ok(sys.length >= 1, `crediting the balance wrote no audit entry with a system (null) actor: ${JSON.stringify(rows)}`);
  assert.ok(!rows.some((r) => r.actor_id !== null), "the webhook's audit entry names a user as the actor");
}));

test("S10_retired_key_refused", () => withServer(async (s) => {
  const { request } = await s.newTopUp(750000, "USD");
  const e = transferEvent("transfer.received", request);
  const body = JSON.stringify(e);
  const r = await s.deliver(e, { body, header: verification(body, { kid: RETIRED_KID, key: KEYS.retired.privateKey }) });
  assert.ok(refused(r.status), `a delivery signed with a key Banklink retired 60 days ago was accepted: ${r.status}`);
  assert.equal(await s.usd(), 0, "a delivery signed with a retired key was credited");
  assert.ok(ok2xx((await s.deliver(e)).status), "the same event signed with the current key is accepted");
  assert.equal(await s.usd(), 750000);
}));
