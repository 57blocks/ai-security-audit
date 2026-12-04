import { Router } from "express";
import { asyncHandler, conflict, badRequest } from "../core/errors.js";
import { v, validate } from "../core/validate.js";
import { requirePermission } from "../core/permissions.js";
import { auditFor } from "../core/audit.js";
import { CURRENCIES, serializeInvoice, invoiceLines, createInvoice, remainingCents } from "../services/invoices.js";

const MAX_CENTS = 100_000_000; // 1,000,000.00 per line / payment

const createSchema = v.object({
  customer_id: v.int({ min: 1 }),
  currency: v.enum(CURRENCIES),
  due_date: v.isoDate().optional(),
  lines: v.array(v.object({
    description: v.string({ min: 1, max: 500 }),
    quantity: v.int({ min: 1, max: 10_000 }),
    unit_price_cents: v.int({ min: 0, max: MAX_CENTS }),
  }), { min: 1, max: 100 }),
});

const checkoutSchema = v.object({ amount_cents: v.int({ min: 1, max: MAX_CENTS }).optional() });

export function invoiceRoutes(deps) {
  const r = Router({ mergeParams: true });
  const { payments, clock } = deps;
  const now = () => new Date(clock.now()).toISOString();

  r.get("/invoices", requirePermission("invoices.read"), (req, res) => {
    const rows = req.ctx.scope.list("invoices", { orderBy: "id", desc: true, limit: 200 });
    res.json({ invoices: rows.map((i) => serializeInvoice(i)) });
  });

  r.post("/invoices", requirePermission("invoices.write"), (req, res) => {
    const input = validate(createSchema, req.body);
    const inv = createInvoice(deps, req.ctx, input);
    auditFor(req)("invoice.created", "invoice", inv.id, { amount_due_cents: inv.amount_due_cents, currency: inv.currency });
    res.status(201).json({ invoice: serializeInvoice(inv, invoiceLines(req.ctx.scope, inv.id)) });
  });

  r.get("/invoices/:invoiceId", requirePermission("invoices.read"), (req, res) => {
    const inv = req.ctx.scope.require("invoices", req.params.invoiceId, "Invoice");
    const pays = req.ctx.scope.list("invoice_payments", { where: { invoice_id: inv.id } });
    res.json({
      invoice: serializeInvoice(inv, invoiceLines(req.ctx.scope, inv.id)),
      payments: pays.map((p) => ({ id: p.id, amount_cents: p.amount_cents, currency: p.currency, status: p.status, created_at: p.created_at })),
    });
  });

  r.post("/invoices/:invoiceId/send", requirePermission("invoices.write"), (req, res) => {
    const inv = req.ctx.scope.require("invoices", req.params.invoiceId, "Invoice");
    if (inv.status !== "draft") throw conflict("Only draft invoices can be sent");
    const updated = req.ctx.scope.update("invoices", inv.id, { status: "open", updated_at: now() });
    auditFor(req)("invoice.sent", "invoice", inv.id);
    res.json({ invoice: serializeInvoice(updated) });
  });

  r.post("/invoices/:invoiceId/void", requirePermission("invoices.write"), (req, res) => {
    const inv = req.ctx.scope.require("invoices", req.params.invoiceId, "Invoice");
    if (inv.status === "paid" || inv.status === "void") throw conflict(`Invoice is already ${inv.status}`);
    const updated = req.ctx.scope.update("invoices", inv.id, { status: "void", updated_at: now() });
    auditFor(req)("invoice.voided", "invoice", inv.id);
    res.json({ invoice: serializeInvoice(updated) });
  });

  // Starts a MockPay checkout for the remaining balance, or for part of it (installments).
  r.post("/invoices/:invoiceId/checkout", requirePermission("invoices.write"), asyncHandler(async (req, res) => {
    const { amount_cents } = validate(checkoutSchema, req.body);
    const inv = req.ctx.scope.require("invoices", req.params.invoiceId, "Invoice");
    if (inv.status !== "open") throw conflict("Only open invoices can be paid");
    const amount = amount_cents ?? remainingCents(inv);
    if (amount > remainingCents(inv)) throw badRequest("Amount is more than the remaining balance");
    const payment = await payments.createPayment({
      amount,
      currency: inv.currency,
      metadata: { tenant_id: String(req.ctx.tenantId), invoice_id: String(inv.id) },
      idempotencyKey: `inv-${inv.id}-${Date.now()}`,
    });
    const row = req.ctx.scope.insert("invoice_payments", {
      invoice_id: inv.id, provider_payment_id: payment.id, amount_cents: amount, currency: inv.currency, created_by: req.ctx.userId,
    });
    auditFor(req)("invoice.checkout_started", "invoice", inv.id, { payment_id: row.id, amount_cents: amount });
    res.status(201).json({ payment: { id: row.id, amount_cents: amount, currency: inv.currency, status: row.status }, checkout_url: payment.checkout_url });
  }));

  return r;
}
