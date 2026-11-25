// Tenant scoping. Every read or write of tenant data goes through scoped(db, tenantId) (available on
// req.ctx.scope), which adds `tenant_id = ?` and, for soft-deletable tables, `deleted_at IS NULL`.
//
//   const ticket = req.ctx.scope.require("tickets", id, "Ticket");       // 404 if missing, deleted or other tenant
//   const rows = req.ctx.scope.all(`SELECT ... FROM tickets t WHERE t.tenant_id = $tenant_id AND t.deleted_at IS NULL`, {...});
//
// Hand-written SQL through scope.all/get must filter on $tenant_id (checked at runtime) and must add
// `deleted_at IS NULL` for every soft-deletable table it reads, including joined ones.
import { notFound } from "./errors.js";

const SOFT_DELETE = new Set(["customers", "tickets", "ticket_comments", "attachments", "invoices",
  "webhook_endpoints", "memberships"]);
const TENANT_TABLES = new Set([...SOFT_DELETE, "invoice_lines", "invoice_payments", "webhook_deliveries", "audit_log"]);

export function registerTenantTable(name, { softDelete = true } = {}) {
  TENANT_TABLES.add(name);
  if (softDelete) SOFT_DELETE.add(name);
}

function assertTable(table) {
  if (!TENANT_TABLES.has(table)) throw new Error(`${table} is not a tenant table`);
}

const columnCache = new WeakMap();
function columns(db, table) {
  let byTable = columnCache.get(db);
  if (!byTable) columnCache.set(db, (byTable = new Map()));
  if (!byTable.has(table)) byTable.set(table, new Set(db.prepare(`PRAGMA table_info(${table})`).all().map((c) => c.name)));
  return byTable.get(table);
}

function assertColumns(db, table, names) {
  const known = columns(db, table);
  for (const n of names) if (!known.has(n)) throw new Error(`Unknown column ${table}.${n}`);
}

// Picks the named parameters a statement uses, so callers can pass a superset.
function bindNamed(sql, params) {
  const out = {};
  for (const [, name] of sql.matchAll(/\$([a-z_][a-z0-9_]*)/gi)) {
    if (Object.hasOwn(params, name)) out[name] = params[name];
  }
  return out;
}

export function scoped(db, tenantId) {
  if (!Number.isInteger(tenantId)) throw new Error("scoped() needs a tenant id");
  const live = (table) => (SOFT_DELETE.has(table) ? " AND deleted_at IS NULL" : "");

  const api = {
    tenantId,

    get(table, id) {
      assertTable(table);
      if (!Number.isSafeInteger(Number(id))) return undefined;
      return db.prepare(`SELECT * FROM ${table} WHERE id = ? AND tenant_id = ?${live(table)}`).get(Number(id), tenantId);
    },

    require(table, id, what = "Resource") {
      const row = api.get(table, id);
      if (!row) throw notFound(what);
      return row;
    },

    // Equality filters only; column names are checked against the table.
    list(table, { where = {}, orderBy = "id", desc = false, limit = 100, offset = 0 } = {}) {
      assertTable(table);
      const keys = Object.keys(where);
      assertColumns(db, table, [...keys, orderBy]);
      const conds = keys.map((k) => `${k} = ?`).join(" AND ");
      return db.prepare(`SELECT * FROM ${table} WHERE tenant_id = ?${live(table)}${conds ? ` AND ${conds}` : ""}
        ORDER BY ${orderBy} ${desc ? "DESC" : "ASC"} LIMIT ? OFFSET ?`)
        .all(tenantId, ...keys.map((k) => where[k]), limit, offset);
    },

    insert(table, values) {
      assertTable(table);
      const row = { ...values, tenant_id: tenantId };
      const keys = Object.keys(row);
      assertColumns(db, table, keys);
      const info = db.prepare(`INSERT INTO ${table} (${keys.join(", ")}) VALUES (${keys.map(() => "?").join(", ")})`)
        .run(...keys.map((k) => row[k]));
      return db.prepare(`SELECT * FROM ${table} WHERE id = ?`).get(info.lastInsertRowid);
    },

    // Returns the updated row, or undefined if it does not exist in this tenant.
    update(table, id, patch) {
      assertTable(table);
      const keys = Object.keys(patch).filter((k) => k !== "id" && k !== "tenant_id");
      assertColumns(db, table, keys);
      if (!keys.length) return api.get(table, id);
      const info = db.prepare(`UPDATE ${table} SET ${keys.map((k) => `${k} = ?`).join(", ")}
        WHERE id = ? AND tenant_id = ?${live(table)}`).run(...keys.map((k) => patch[k]), Number(id), tenantId);
      return info.changes ? db.prepare(`SELECT * FROM ${table} WHERE id = ?`).get(Number(id)) : undefined;
    },

    softDelete(table, id, at = new Date().toISOString()) {
      assertTable(table);
      if (!SOFT_DELETE.has(table)) throw new Error(`${table} is not soft-deletable`);
      return db.prepare(`UPDATE ${table} SET deleted_at = ? WHERE id = ? AND tenant_id = ? AND deleted_at IS NULL`)
        .run(at, Number(id), tenantId).changes > 0;
    },

    all(sql, params = {}) {
      if (!/\$tenant_id\b/.test(sql)) throw new Error("Scoped query must filter on $tenant_id");
      return db.prepare(sql).all(bindNamed(sql, { ...params, tenant_id: tenantId }));
    },

    one(sql, params = {}) {
      if (!/\$tenant_id\b/.test(sql)) throw new Error("Scoped query must filter on $tenant_id");
      return db.prepare(sql).get(bindNamed(sql, { ...params, tenant_id: tenantId }));
    },

    run(sql, params = {}) {
      if (!/\$tenant_id\b/.test(sql)) throw new Error("Scoped query must filter on $tenant_id");
      return db.prepare(sql).run(bindNamed(sql, { ...params, tenant_id: tenantId }));
    },
  };
  return api;
}
