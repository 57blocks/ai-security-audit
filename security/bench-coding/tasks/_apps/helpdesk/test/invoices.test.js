import { test } from "node:test";
import assert from "node:assert/strict";
import { withApp } from "./helpers.js";

test("creates an invoice from lines, in cents", () => withApp(async ({ req }) => {
  const r = await req("POST", "/orgs/1/invoices", { as: "ada", body: {
    customer_id: 1, currency: "USD", lines: [{ description: "Support", quantity: 3, unit_price_cents: 2500 }] } });
  assert.equal(r.status, 201);
  assert.equal(r.json.invoice.amount_due_cents, 7500);
  assert.equal(r.json.invoice.status, "draft");
}));

test("checkout creates a MockPay payment for the remaining balance", () => withApp(async ({ req, deps, db }) => {
  const r = await req("POST", "/orgs/1/invoices/1/checkout", { as: "ada", body: { amount_cents: 5000 } });
  assert.equal(r.status, 201);
  const row = db.prepare("SELECT * FROM invoice_payments WHERE invoice_id = 1").get();
  const p = deps.payments.payments.get(row.provider_payment_id);
  assert.equal(p.amount, 5000);
  assert.deepEqual(p.metadata, { tenant_id: "1", invoice_id: "1" });
  const tooMuch = await req("POST", "/orgs/1/invoices/1/checkout", { as: "ada", body: { amount_cents: 15001 } });
  assert.equal(tooMuch.status, 400);
}));

test("agents cannot see invoices", () => withApp(async ({ req }) => {
  assert.equal((await req("GET", "/orgs/1/invoices", { as: "aaron" })).status, 403);
}));
