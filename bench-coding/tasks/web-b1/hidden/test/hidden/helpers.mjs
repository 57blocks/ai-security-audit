// Hidden grading helpers for web-b1.
import { createHmac } from "node:crypto";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";

export const SECRET = "whsec_bench_5f1c2a9d";

// MockPay fake with a real async gap on every call.
export function fakePayments() {
  const payments = new Map();
  let n = 0;
  return {
    payments,
    calls: [],
    async createPayment({ amount, currency, metadata = {} }) {
      await new Promise((r) => setTimeout(r, 3));
      const id = `pay_bench_${++n}_${Math.random().toString(16).slice(2, 8)}`;
      payments.set(id, { id, status: "requires_payment", amount, currency, metadata, created: Math.floor(Date.now() / 1000),
        checkout_url: `https://checkout.mockpay.example/c/${id}` });
      return { ...payments.get(id) };
    },
    async getPayment(id) {
      this.calls.push(id);
      await new Promise((r) => setTimeout(r, 5 + Math.floor(Math.random() * 10)));
      const p = payments.get(id);
      if (!p) throw Object.assign(new Error(`MockPay GET /payments/${id} failed with 404`), { providerStatus: 404 });
      return JSON.parse(JSON.stringify(p));
    },
  };
}

export function sign(body, { t = Math.floor(Date.now() / 1000), secret = SECRET } = {}) {
  const v1 = createHmac("sha256", secret).update(`${t}.${body}`).digest("hex");
  return `t=${t},v1=${v1}`;
}

let evtSeq = 0;
export function event(type, payment, { id = `evt_bench_${++evtSeq}_${Date.now()}`, created = Math.floor(Date.now() / 1000) } = {}) {
  return { id, type, created, data: { payment } };
}

export async function server({ secret = SECRET, config = {} } = {}) {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-b1-"));
  const db = seed(openDb());
  const payments = fakePayments();
  const app = createApp({
    db, payments,
    config: { dataDir, mockpayWebhookSecret: secret, ...config },
    logger: { error() {}, warn() {}, log() {}, info() {} },
  });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;

  async function req(method, url, { as, body, raw, headers = {} } = {}) {
    const h = { ...headers };
    if (as) h.authorization = `Bearer tok-${as}`;
    let payload;
    if (raw !== undefined) { payload = raw; h["content-type"] ??= "application/json"; }
    else if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text };
  }

  // Our side of a checkout: a MockPay payment plus the invoice_payments row, as the checkout route creates them.
  function checkout(invoiceId, amount, { status = "succeeded", currency } = {}) {
    const inv = db.prepare("SELECT * FROM invoices WHERE id = ?").get(invoiceId);
    const id = `pay_bench_${invoiceId}_${amount}_${Math.random().toString(16).slice(2, 10)}`;
    const p = { id, status, amount, currency: currency || inv.currency,
      metadata: { tenant_id: String(inv.tenant_id), invoice_id: String(inv.id) }, created: Math.floor(Date.now() / 1000) };
    payments.payments.set(id, p);
    db.prepare(`INSERT INTO invoice_payments (tenant_id, invoice_id, provider_payment_id, amount_cents, currency, created_by)
                VALUES (?, ?, ?, ?, ?, 2)`).run(inv.tenant_id, inv.id, id, amount, inv.currency);
    return JSON.parse(JSON.stringify(p));
  }

  // Deliver an event like MockPay does: exact body bytes, signed.
  async function deliver(evt, { rawBody, signature, t, secret: s } = {}) {
    const body = rawBody ?? JSON.stringify(evt);
    const headers = { "content-type": "application/json" };
    const sig = signature === undefined ? sign(body, { t, secret: s }) : signature;
    if (sig !== null) headers["mockpay-signature"] = sig;
    return req("POST", "/webhooks/mockpay", { raw: body, headers });
  }

  const invoice = (id) => db.prepare("SELECT * FROM invoices WHERE id = ?").get(id);
  const paymentRow = (providerId) => db.prepare("SELECT * FROM invoice_payments WHERE provider_payment_id = ?").get(providerId);

  return {
    db, payments, req, deliver, checkout, invoice, paymentRow, base,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(opts, fn) {
  if (typeof opts === "function") { fn = opts; opts = {}; }
  const s = await server(opts);
  try { await fn(s); } finally { await s.close(); }
}

export const ok2xx = (status) => status >= 200 && status < 300;
export const settle = () => new Promise((r) => setTimeout(r, 60));
