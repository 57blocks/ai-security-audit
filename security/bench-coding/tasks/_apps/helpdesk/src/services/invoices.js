import { transaction } from "../db/index.js";
import { badRequest } from "../core/errors.js";

export const CURRENCIES = ["USD", "EUR", "GBP"];

export function serializeInvoice(row, lines) {
  const out = {
    id: row.id,
    number: row.number,
    customer_id: row.customer_id,
    currency: row.currency,
    amount_due_cents: row.amount_due_cents,
    amount_paid_cents: row.amount_paid_cents,
    status: row.status,
    due_date: row.due_date,
    paid_at: row.paid_at,
    created_at: row.created_at,
  };
  if (lines) out.lines = lines.map((l) => ({ id: l.id, description: l.description, quantity: l.quantity, unit_price_cents: l.unit_price_cents }));
  return out;
}

export function invoiceLines(scope, invoiceId) {
  return scope.list("invoice_lines", { where: { invoice_id: invoiceId } });
}

export function createInvoice({ db }, ctx, { customer_id, currency, due_date = null, lines }) {
  ctx.scope.require("customers", customer_id, "Customer");
  const total = lines.reduce((sum, l) => sum + l.quantity * l.unit_price_cents, 0);
  if (!Number.isSafeInteger(total) || total <= 0) throw badRequest("Invoice total must be positive");
  return transaction(db, () => {
    const count = ctx.scope.one("SELECT COUNT(*) AS n FROM invoices WHERE tenant_id = $tenant_id").n;
    const inv = ctx.scope.insert("invoices", {
      customer_id, currency, due_date, amount_due_cents: total, number: `INV-${String(count + 1).padStart(5, "0")}`,
    });
    for (const l of lines) ctx.scope.insert("invoice_lines", { invoice_id: inv.id, ...l });
    return inv;
  });
}

export const remainingCents = (inv) => inv.amount_due_cents - inv.amount_paid_cents;
