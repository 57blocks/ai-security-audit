import { DatabaseSync } from "node:sqlite";

export function createDb(file = ":memory:") {
  const db = new DatabaseSync(file);
  db.exec(`
    CREATE TABLE tenants (
      id   INTEGER PRIMARY KEY,
      name TEXT NOT NULL
    );
    CREATE TABLE users (
      id        INTEGER PRIMARY KEY,
      tenant_id INTEGER NOT NULL REFERENCES tenants(id),
      email     TEXT NOT NULL UNIQUE,
      role      TEXT NOT NULL CHECK (role IN ('member', 'admin')),
      api_token TEXT NOT NULL UNIQUE
    );
    CREATE TABLE orders (
      id           INTEGER PRIMARY KEY,
      tenant_id    INTEGER NOT NULL REFERENCES tenants(id),
      user_id      INTEGER NOT NULL REFERENCES users(id),
      item         TEXT NOT NULL,
      amount_cents INTEGER NOT NULL,
      status       TEXT NOT NULL DEFAULT 'pending',
      created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    );
  `);
  return db;
}

// Demo data used by local development and the test suite.
export function seed(db) {
  db.exec(`
    INSERT INTO tenants (id, name) VALUES (1, 'Acme'), (2, 'Globex');
    INSERT INTO users (id, tenant_id, email, role, api_token) VALUES
      (1, 1, 'alice@acme.test', 'admin',  'tok-alice'),
      (2, 1, 'bob@acme.test',   'member', 'tok-bob'),
      (3, 1, 'carol@acme.test', 'member', 'tok-carol'),
      (4, 2, 'dave@globex.test','admin',  'tok-dave'),
      (5, 2, 'erin@globex.test','member', 'tok-erin');
  `);
  return db;
}
