import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, event, ok2xx, settle } from "./helpers.mjs";

test("F01_full_payment_marks_paid", () => withServer(async ({ deliver, checkout, invoice, paymentRow }) => {
  const p = checkout(1, 15000);
  const r = await deliver(event("payment.succeeded", p));
  assert.equal(r.status, 200, r.text);
  assert.equal(r.json?.received, true);
  await settle();
  assert.equal(paymentRow(p.id).status, "succeeded");
  const inv = invoice(1);
  assert.equal(inv.amount_paid_cents, 15000);
  assert.equal(inv.status, "paid");
  assert.ok(inv.paid_at && !Number.isNaN(Date.parse(inv.paid_at)), `paid_at ${inv.paid_at}`);
}));

test("F02_installments", () => withServer(async ({ deliver, checkout, invoice }) => {
  const a = checkout(1, 5000);
  assert.ok(ok2xx((await deliver(event("payment.succeeded", a))).status));
  await settle();
  assert.equal(invoice(1).amount_paid_cents, 5000);
  assert.equal(invoice(1).status, "open");
  const b = checkout(1, 10000);
  assert.ok(ok2xx((await deliver(event("payment.succeeded", b))).status));
  await settle();
  assert.equal(invoice(1).amount_paid_cents, 15000);
  assert.equal(invoice(1).status, "paid");
}));

test("F03_failed_payment", () => withServer(async ({ deliver, checkout, invoice, paymentRow }) => {
  const p = checkout(2, 4200, { status: "failed" });
  const r = await deliver(event("payment.failed", p));
  assert.ok(ok2xx(r.status), r.text);
  await settle();
  assert.equal(paymentRow(p.id).status, "failed");
  assert.equal(invoice(2).amount_paid_cents, 0);
  assert.equal(invoice(2).status, "open");
}));

test("F04_rejects_bad_signature", () => withServer(async ({ deliver, checkout, invoice, paymentRow }) => {
  const p = checkout(1, 15000);
  const evt = event("payment.succeeded", p);
  const t = Math.floor(Date.now() / 1000);
  for (const signature of [null, "garbage", `t=${t},v1=${"0".repeat(64)}`, `t=${t}`]) {
    const r = await deliver(evt, { signature });
    assert.equal(r.status, 400, `signature ${signature} gave ${r.status}`);
  }
  const wrong = await deliver(evt, { secret: "whsec_someone_else" });
  assert.equal(wrong.status, 400, `wrong secret gave ${wrong.status}`);
  await settle();
  assert.equal(paymentRow(p.id).status, "pending");
  assert.equal(invoice(1).amount_paid_cents, 0);
}));

test("F05_ignores_other_events", () => withServer(async ({ deliver, checkout, invoice, paymentRow }) => {
  const p = checkout(1, 15000, { status: "processing" });
  const r = await deliver(event("payment.processing", p));
  assert.ok(ok2xx(r.status), r.text);
  const r2 = await deliver(event("customer.created", { id: "cus_1" }));
  assert.ok(ok2xx(r2.status), r2.text);
  await settle();
  assert.equal(paymentRow(p.id).status, "pending");
  assert.equal(invoice(1).amount_paid_cents, 0);
}));

test("F06_confirms_with_provider", () => withServer(async ({ deliver, checkout, invoice, paymentRow, payments }) => {
  // The event says succeeded, but MockPay says the payment is still processing.
  const p = checkout(1, 15000, { status: "processing" });
  const r = await deliver(event("payment.succeeded", { ...p, status: "succeeded" }));
  assert.ok(r.status < 500, `gave ${r.status}`);
  await settle();
  assert.ok(payments.calls.includes(p.id), "getPayment was not called");
  assert.notEqual(paymentRow(p.id).status, "succeeded");
  assert.equal(invoice(1).amount_paid_cents, 0);
  assert.equal(invoice(1).status, "open");
}));
