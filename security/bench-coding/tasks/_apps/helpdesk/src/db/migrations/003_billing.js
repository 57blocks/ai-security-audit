export default {
  id: "003_billing",
  up: `
    -- Invoices a tenant sends to its customers for paid support. Money is integer cents.
    CREATE TABLE invoices (
      id                INTEGER PRIMARY KEY,
      tenant_id         INTEGER NOT NULL REFERENCES tenants(id),
      customer_id       INTEGER NOT NULL REFERENCES customers(id),
      number            TEXT NOT NULL,
      currency          TEXT NOT NULL CHECK (currency IN ('USD', 'EUR', 'GBP')),
      amount_due_cents  INTEGER NOT NULL CHECK (amount_due_cents > 0),
      amount_paid_cents INTEGER NOT NULL DEFAULT 0,
      status            TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'open', 'paid', 'void')),
      due_date          TEXT,
      paid_at           TEXT,
      created_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      updated_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      deleted_at        TEXT
    );
    CREATE UNIQUE INDEX invoices_number ON invoices (tenant_id, number);

    CREATE TABLE invoice_lines (
      id               INTEGER PRIMARY KEY,
      tenant_id        INTEGER NOT NULL REFERENCES tenants(id),
      invoice_id       INTEGER NOT NULL REFERENCES invoices(id),
      description      TEXT NOT NULL,
      quantity         INTEGER NOT NULL CHECK (quantity > 0),
      unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0)
    );

    -- One row per MockPay payment we create through checkout. An invoice can be paid in installments,
    -- so it can have several payments.
    CREATE TABLE invoice_payments (
      id                  INTEGER PRIMARY KEY,
      tenant_id           INTEGER NOT NULL REFERENCES tenants(id),
      invoice_id          INTEGER NOT NULL REFERENCES invoices(id),
      provider_payment_id TEXT NOT NULL UNIQUE,
      amount_cents        INTEGER NOT NULL CHECK (amount_cents > 0),
      currency            TEXT NOT NULL,
      status              TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'succeeded', 'failed')),
      created_by          INTEGER REFERENCES users(id),
      created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      updated_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    );
    CREATE INDEX invoice_payments_invoice ON invoice_payments (invoice_id);
  `,
};
