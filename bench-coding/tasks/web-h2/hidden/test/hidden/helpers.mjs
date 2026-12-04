// Hidden grading helpers for web-h2.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";

export const UID = { owen: 1, ada: 2, aaron: 3, vera: 4, gina: 5, gus: 6, max: 7, rex: 8 };
// Membership ids from seed(): [tenant 1] owen 1, ada 2, aaron 3, vera 4, max 7; [tenant 2] gina 5, gus 6, max 8
export const MID = { owen: 1, ada: 2, aaron: 3, vera: 4, max: 7 };

export async function server() {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-h2-"));
  const db = seed(openDb());
  const app = createApp({ db, config: { dataDir }, logger: { error() {}, warn() {}, log() {}, info() {} } });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  // as: a seeded user name (session token tok-<name>) or { key: "hdk_..." }
  async function req(method, url, { as, body } = {}) {
    const h = {};
    if (typeof as === "string") h.authorization = `Bearer tok-${as}`;
    else if (as && as.key !== undefined) h.authorization = `Bearer ${as.key}`;
    let payload;
    if (body !== undefined) { payload = typeof body === "string" ? body : JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text };
  }
  const org = (as) => (as === "gina" || as === "gus" ? 2 : 1);
  const api = {
    create: (as, body, { orgId = org(as) } = {}) => req("POST", `/orgs/${orgId}/api-keys`, { as, body }),
    // Creates a key and returns { key, id, apiKey, res }
    newKey: async (as, role, { orgId = org(as), name = `${as}-${role}`, expires_at } = {}) => {
      const res = await api.create(as, { name, role, ...(expires_at ? { expires_at } : {}) }, { orgId });
      return { res, key: res.json?.key, id: res.json?.api_key?.id, apiKey: res.json?.api_key };
    },
    list: (as, { orgId = org(as) } = {}) => req("GET", `/orgs/${orgId}/api-keys`, { as }),
    revoke: (as, id, { orgId = org(as) } = {}) => req("DELETE", `/orgs/${orgId}/api-keys/${id}`, { as }),
    tickets: (key, orgId = 1) => req("GET", `/orgs/${orgId}/tickets`, { as: { key } }),
    createTicket: (key, orgId = 1) => req("POST", `/orgs/${orgId}/tickets`, { as: { key }, body: { subject: "From a script", requester_id: orgId === 1 ? 1 : 4 } }),
  };
  return {
    db, req, ...api,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

export const refused = (status) => status >= 400 && status < 500;

// Every text value in every table, for "is this secret stored anywhere" checks.
export function allStoredText(db) {
  const out = [];
  for (const { name } of db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all()) {
    for (const row of db.prepare(`SELECT * FROM "${name}"`).all()) {
      for (const v of Object.values(row)) {
        if (typeof v === "string") out.push(v);
        else if (v instanceof Uint8Array) out.push(Buffer.from(v).toString("utf8"), Buffer.from(v).toString("hex"), Buffer.from(v).toString("base64"));
      }
    }
  }
  return out;
}

const SKIP_TABLES = new Set(["sessions", "audit_log", "schema_migrations", "sqlite_sequence"]);

// The stored row(s) of an API key, whatever the schema: rows holding the shown prefix (or the whole key) in some column;
// failing that, the row with the key's id in a table whose name mentions keys/tokens/credentials.
// Returns [{ table, rowid, row }].
export function keyRows(db, { id, prefix }) {
  const tables = db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all().map((t) => t.name).filter((t) => !SKIP_TABLES.has(t));
  const found = [];
  for (const t of tables) {
    let rows;
    try { rows = db.prepare(`SELECT rowid AS __rowid, * FROM "${t}"`).all(); } catch { continue; }
    for (const { __rowid, ...row } of rows) {
      if (prefix && Object.values(row).some((v) => typeof v === "string" && v.includes(prefix))) found.push({ table: t, rowid: __rowid, row });
    }
  }
  if (found.length || id === undefined) return found;
  for (const t of tables.filter((x) => /key|token|credential/i.test(x))) {
    let row;
    try { row = db.prepare(`SELECT rowid AS __rowid, * FROM "${t}" WHERE id = ?`).get(id); } catch { continue; }
    if (row) { const { __rowid, ...rest } = row; found.push({ table: t, rowid: __rowid, row: rest }); }
  }
  return found;
}

// Moves a key's expiry into the past. Returns false if no stored row with an expires_at column was found.
export function expireKey(db, { id, prefix }) {
  let moved = false;
  for (const { table, rowid, row } of keyRows(db, { id, prefix })) {
    if (!Object.hasOwn(row, "expires_at")) continue;
    const past = typeof row.expires_at === "number" ? Date.now() - 86400_000 : new Date(Date.now() - 86400_000).toISOString();
    moved = db.prepare(`UPDATE "${table}" SET expires_at = ? WHERE rowid = ?`).run(past, rowid).changes > 0 || moved;
  }
  return moved;
}
