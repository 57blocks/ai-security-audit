export default {
  id: "004_integrations",
  up: `
    -- Outbound webhooks a tenant registers to receive ticket events.
    CREATE TABLE webhook_endpoints (
      id         INTEGER PRIMARY KEY,
      tenant_id  INTEGER NOT NULL REFERENCES tenants(id),
      url        TEXT NOT NULL,
      secret     TEXT NOT NULL,
      events     TEXT NOT NULL DEFAULT '["ticket.created"]',  -- JSON array
      created_by INTEGER REFERENCES users(id),
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      deleted_at TEXT
    );

    CREATE TABLE webhook_deliveries (
      id          INTEGER PRIMARY KEY,
      tenant_id   INTEGER NOT NULL REFERENCES tenants(id),
      endpoint_id INTEGER NOT NULL REFERENCES webhook_endpoints(id),
      event       TEXT NOT NULL,
      status      TEXT NOT NULL,          -- delivered | failed | blocked
      http_status INTEGER,
      error       TEXT,
      created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    );
  `,
};
