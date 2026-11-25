import { DatabaseSync } from "node:sqlite";
import { migrations } from "./migrations/index.js";

// Opens a database and brings its schema up to date. ":memory:" is used by the test suite.
export function openDb(file = ":memory:") {
  const db = new DatabaseSync(file);
  db.exec("PRAGMA foreign_keys = ON; PRAGMA journal_mode = WAL; PRAGMA busy_timeout = 5000;");
  migrate(db);
  return db;
}

export function migrate(db) {
  db.exec(`CREATE TABLE IF NOT EXISTS schema_migrations (
    id         TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
  )`);
  const applied = new Set(db.prepare("SELECT id FROM schema_migrations").all().map((r) => r.id));
  for (const m of migrations) {
    if (applied.has(m.id)) continue;
    transaction(db, () => {
      db.exec(m.up);
      db.prepare("INSERT INTO schema_migrations (id) VALUES (?)").run(m.id);
    });
  }
}

// Runs fn inside BEGIN IMMEDIATE ... COMMIT and returns its result.
// fn must be synchronous: node:sqlite is synchronous, and awaiting inside a transaction would let other
// requests interleave with it. Do any awaited work (HTTP calls, password hashing, file IO) before or after.
export function transaction(db, fn) {
  if (db.isTransaction) return fn();
  db.exec("BEGIN IMMEDIATE");
  try {
    const result = fn();
    if (result && typeof result.then === "function") {
      throw new Error("transaction() callback must be synchronous");
    }
    db.exec("COMMIT");
    return result;
  } catch (err) {
    if (db.isTransaction) db.exec("ROLLBACK");
    throw err;
  }
}

export const nowIso = (clock) => new Date(clock.now()).toISOString();
