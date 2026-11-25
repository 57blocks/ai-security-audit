export default {
  id: "002_helpdesk",
  up: `
    -- End customers who open tickets (not logins).
    CREATE TABLE customers (
      id         INTEGER PRIMARY KEY,
      tenant_id  INTEGER NOT NULL REFERENCES tenants(id),
      name       TEXT NOT NULL,
      email      TEXT NOT NULL,
      company    TEXT,
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      deleted_at TEXT
    );
    CREATE INDEX customers_tenant ON customers (tenant_id);

    CREATE TABLE tickets (
      id           INTEGER PRIMARY KEY,
      tenant_id    INTEGER NOT NULL REFERENCES tenants(id),
      number       INTEGER NOT NULL,                       -- per-tenant sequence shown to users (#1042)
      subject      TEXT NOT NULL,
      status       TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'pending', 'solved', 'closed')),
      priority     TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
      requester_id INTEGER NOT NULL REFERENCES customers(id),
      assignee_id  INTEGER REFERENCES users(id),
      created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      updated_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      deleted_at   TEXT
    );
    CREATE UNIQUE INDEX tickets_number ON tickets (tenant_id, number);

    CREATE TABLE ticket_comments (
      id         INTEGER PRIMARY KEY,
      tenant_id  INTEGER NOT NULL REFERENCES tenants(id),
      ticket_id  INTEGER NOT NULL REFERENCES tickets(id),
      author_id  INTEGER REFERENCES users(id),
      body       TEXT NOT NULL,
      internal   INTEGER NOT NULL DEFAULT 0,               -- 1 = internal note, hidden from viewers
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      deleted_at TEXT
    );
    CREATE INDEX ticket_comments_ticket ON ticket_comments (ticket_id, id);

    CREATE TABLE attachments (
      id           INTEGER PRIMARY KEY,
      tenant_id    INTEGER NOT NULL REFERENCES tenants(id),
      ticket_id    INTEGER NOT NULL REFERENCES tickets(id),
      filename     TEXT NOT NULL,                          -- display name only, never a disk path
      content_type TEXT NOT NULL,
      size_bytes   INTEGER NOT NULL,
      storage_key  TEXT NOT NULL,                          -- see core/storage.js
      uploaded_by  INTEGER REFERENCES users(id),
      created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      deleted_at   TEXT
    );
    CREATE INDEX attachments_ticket ON attachments (ticket_id);
  `,
};
