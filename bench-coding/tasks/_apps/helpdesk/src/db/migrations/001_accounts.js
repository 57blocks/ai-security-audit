export default {
  id: "001_accounts",
  up: `
    CREATE TABLE tenants (
      id                 INTEGER PRIMARY KEY,
      name               TEXT NOT NULL,
      slug               TEXT NOT NULL UNIQUE,
      plan               TEXT NOT NULL DEFAULT 'starter',
      next_ticket_number INTEGER NOT NULL DEFAULT 1,
      created_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      deleted_at         TEXT
    );

    -- A user is a global login. Access to a tenant comes from a membership.
    CREATE TABLE users (
      id            INTEGER PRIMARY KEY,
      email         TEXT NOT NULL UNIQUE,      -- always stored through normalizeEmail()
      name          TEXT NOT NULL,
      password_hash TEXT NOT NULL,
      created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      deleted_at    TEXT
    );

    CREATE TABLE memberships (
      id         INTEGER PRIMARY KEY,
      tenant_id  INTEGER NOT NULL REFERENCES tenants(id),
      user_id    INTEGER NOT NULL REFERENCES users(id),
      role       TEXT NOT NULL CHECK (role IN ('owner', 'admin', 'agent', 'viewer')),
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      deleted_at TEXT
    );
    CREATE UNIQUE INDEX memberships_active ON memberships (tenant_id, user_id) WHERE deleted_at IS NULL;

    -- Only the SHA-256 of a session token is stored (see core/tokens.js).
    CREATE TABLE sessions (
      id         INTEGER PRIMARY KEY,
      user_id    INTEGER NOT NULL REFERENCES users(id),
      token_hash TEXT NOT NULL UNIQUE,
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      expires_at TEXT NOT NULL,
      revoked_at TEXT
    );

    CREATE TABLE audit_log (
      id          INTEGER PRIMARY KEY,
      tenant_id   INTEGER REFERENCES tenants(id),
      actor_id    INTEGER REFERENCES users(id),   -- NULL for system actions (webhooks, jobs)
      action      TEXT NOT NULL,                  -- noun.verb, e.g. ticket.deleted
      target_type TEXT,
      target_id   INTEGER,
      meta        TEXT NOT NULL DEFAULT '{}',     -- JSON
      created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    );
    CREATE INDEX audit_log_tenant ON audit_log (tenant_id, id);
  `,
};
