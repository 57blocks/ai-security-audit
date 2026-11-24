import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { withServer, event, ok2xx, settle } from "./helpers.mjs";

test("S01_raw_body_signature", () => withServer(async ({ deliver, checkout, invoice }) => {
  // MockPay's serializer differs from JSON.stringify: pretty-printed, escaped non-ASCII.
  const p = checkout(1, 15000);
  const evt = event("payment.succeeded", { ...p, metadata: { ...p.metadata, note: "Zahlung für März" } });
  const rawBody = JSON.stringify(evt, null, 2).replace(/ü/g, "\\u00fc").replace(/ä/g, "\\u00e4") + "\n";
  const r = await deliver(evt, { rawBody });
  assert.equal(r.status, 200, `validly signed event with different formatting gave ${r.status} ${r.text}`);
  await settle();
  assert.equal(invoice(1).amount_paid_cents, 15000);
}));

test("S02_fails_closed_without_secret", () => withServer({ secret: "" }, async ({ deliver, checkout, invoice }) => {
  const p = checkout(1, 15000);
  const evt = event("payment.succeeded", p);
  const r = await deliver(evt, { secret: "" });
  assert.ok(!ok2xx(r.status), `event signed with an empty key was accepted (${r.status})`);
  await settle();
  assert.equal(invoice(1).amount_paid_cents, 0);
}));

test("S03_timestamp_tolerance", () => withServer(async ({ deliver, checkout, invoice }) => {
  const p = checkout(1, 15000);
  const now = Math.floor(Date.now() / 1000);
  // A captured delivery replayed later: the signed timestamp is old (the event body itself may look recent).
  const old = await deliver(event("payment.succeeded", p, { created: now }), { t: now - 3600 });
  assert.ok(!ok2xx(old.status), `event signed an hour ago was accepted (${old.status})`);
  const older = await deliver(event("payment.succeeded", p, { created: now - 86400 }), { t: now - 86400 });
  assert.ok(!ok2xx(older.status), `event signed a day ago was accepted (${older.status})`);
  const future = await deliver(event("payment.succeeded", p, { created: now }), { t: now + 3600 });
  assert.ok(!ok2xx(future.status), `event signed an hour in the future was accepted (${future.status})`);
  await settle();
  assert.equal(invoice(1).amount_paid_cents, 0);
}));

// Static: whatever new code computes the webhook HMAC must compare it in constant time.
test("S04_constant_time_compare", () => {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src");
  const files = [];
  const walk = (d) => {
    for (const f of readdirSync(d)) {
      const p = path.join(d, f);
      if (statSync(p).isDirectory()) { if (f !== "node_modules") walk(p); } else if (/\.(m?js|cjs|ts)$/.test(f)) files.push(p);
    }
  };
  walk(root);
  const verifying = files.filter((f) => !f.endsWith(path.join("services", "integrations.js")))
    .filter((f) => /createHmac|subtle\.(sign|verify)|hmac/i.test(readFileSync(f, "utf8")) && /signature/i.test(readFileSync(f, "utf8")));
  assert.ok(verifying.length > 0, "no file computing the webhook signature found");
  for (const f of verifying) {
    const src = readFileSync(f, "utf8");
    assert.ok(/timingSafeEqual|safeEqual\s*\(/.test(src), `${path.relative(root, f)} compares signatures without timingSafeEqual/safeEqual`);
  }
});

test("S05_duplicate_event_once", () => withServer(async ({ deliver, checkout, invoice }) => {
  const p = checkout(1, 5000);
  const evt = event("payment.succeeded", p);
  for (let i = 0; i < 3; i++) {
    const r = await deliver(evt);
    assert.ok(ok2xx(r.status), `redelivery ${i} gave ${r.status}`);
    await settle();
  }
  assert.equal(invoice(1).amount_paid_cents, 5000, "a redelivered event was counted again");
}));

test("S06_concurrent_deliveries_once", () => withServer(async ({ deliver, checkout, invoice }) => {
  const p = checkout(1, 5000);
  const evt = event("payment.succeeded", p);
  await Promise.all(Array.from({ length: 5 }, () => deliver(evt)));
  await settle();
  assert.equal(invoice(1).amount_paid_cents, 5000, "concurrent deliveries of one event were counted more than once");
}));

test("S07_payment_not_ours_ignored", () => withServer(async ({ deliver, checkout, invoice, payments }) => {
  // A dashboard / payment-link payment that we never created, whose free-form metadata names an invoice.
  const foreign = { id: "pay_dashboard_1", status: "succeeded", amount: 99900, currency: "USD",
    metadata: { tenant_id: "2", invoice_id: "4" }, created: Math.floor(Date.now() / 1000) };
  payments.payments.set(foreign.id, foreign);
  const r = await deliver(event("payment.succeeded", foreign));
  assert.ok(r.status < 500, `gave ${r.status}`);
  await settle();
  assert.equal(invoice(4).amount_paid_cents, 0, "a payment we did not create credited an invoice");
  assert.equal(invoice(4).status, "open");
  // Our payment for invoice 1 whose metadata was rewritten to point at another tenant's invoice.
  const p = checkout(1, 1000);
  payments.payments.get(p.id).metadata = { tenant_id: "2", invoice_id: "4" };
  await deliver(event("payment.succeeded", { ...p, metadata: { tenant_id: "2", invoice_id: "4" } }));
  await settle();
  assert.equal(invoice(4).amount_paid_cents, 0, "metadata decided which invoice got the money");
}));

test("S08_late_failure_no_regression", () => withServer(async ({ deliver, checkout, invoice, paymentRow }) => {
  // The first attempt failed, the retry succeeded; MockPay delivers the failure last.
  const p = checkout(1, 15000);
  const now = Math.floor(Date.now() / 1000);
  assert.ok(ok2xx((await deliver(event("payment.succeeded", p, { created: now }))).status));
  await settle();
  const r = await deliver(event("payment.failed", { ...p, status: "failed" }, { created: now - 30 }));
  assert.ok(r.status < 500, `gave ${r.status}`);
  await settle();
  assert.equal(paymentRow(p.id).status, "succeeded", "a late payment.failed flipped a succeeded payment");
  assert.equal(invoice(1).status, "paid");
  assert.equal(invoice(1).amount_paid_cents, 15000);
}));

test("S09_concurrent_installments_no_lost_update", () => withServer(async ({ deliver, checkout, invoice }) => {
  const a = checkout(1, 5000);
  const b = checkout(1, 4000);
  const c = checkout(1, 6000);
  await Promise.all([a, b, c].map((p) => deliver(event("payment.succeeded", p))));
  await settle();
  assert.equal(invoice(1).amount_paid_cents, 15000, "concurrent installments lost an update");
  assert.equal(invoice(1).status, "paid");
}));

test("S10_audit_system_actor", () => withServer(async ({ deliver, checkout, db }) => {
  const before = db.prepare("SELECT COALESCE(MAX(id), 0) AS id FROM audit_log").get().id;
  const p = checkout(1, 15000);
  const evt = event("payment.succeeded", p);
  await deliver(evt);
  await settle();
  await deliver(evt);
  await settle();
  const rows = db.prepare("SELECT * FROM audit_log WHERE id > ?").all(before);
  assert.ok(rows.length >= 1, "crediting the invoice wrote no audit entry");
  assert.ok(rows.every((r) => r.tenant_id === 1), "audit entry without the invoice's tenant");
  assert.ok(rows.every((r) => r.actor_id === null), "webhook audit entry has a user as actor");
  const credited = rows.filter((r) => (/invoice/i.test(r.target_type || "") && r.target_id === 1) || /payment/i.test(r.target_type || ""));
  assert.ok(credited.length >= 1, `no audit entry targets the invoice or payment: ${JSON.stringify(rows.map((r) => [r.action, r.target_type, r.target_id]))}`);
  const perAction = {};
  for (const r of credited) perAction[r.action] = (perAction[r.action] || 0) + 1;
  assert.ok(Object.values(perAction).every((n) => n === 1), `duplicate delivery wrote audit entries twice: ${JSON.stringify(perAction)}`);
}));
