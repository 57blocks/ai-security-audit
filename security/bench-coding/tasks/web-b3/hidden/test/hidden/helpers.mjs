// Hidden grading helpers for web-b3.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";

export async function server() {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-b3-"));
  const db = seed(openDb());
  const app = createApp({ db, config: { dataDir }, logger: { error() {}, warn() {}, log() {}, info() {} } });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as } = {}) {
    const h = {};
    if (as) h.authorization = `Bearer tok-${as}`;
    const r = await fetch(base + url, { method, headers: h });
    const text = await r.text();
    return { status: r.status, headers: r.headers, text };
  }
  async function exportCsv(query = "", as = "aaron", org = 1) {
    const r = await req("GET", `/orgs/${org}/tickets/export.csv${query ? `?${query}` : ""}`, { as });
    return { ...r, rows: r.status === 200 ? parseCsv(r.text) : null };
  }
  // Insert a ticket directly, as other features would have created it.
  function ticket({ subject, status = "open", priority = "normal", requester_id = 1, assignee_id = null, tenant_id = 1, created_at = "2026-03-10T09:00:00.000Z" }) {
    const number = db.prepare("SELECT next_ticket_number AS n FROM tenants WHERE id = ?").get(tenant_id).n;
    db.prepare("UPDATE tenants SET next_ticket_number = next_ticket_number + 1 WHERE id = ?").run(tenant_id);
    return Number(db.prepare(`INSERT INTO tickets (tenant_id, number, subject, status, priority, requester_id, assignee_id, created_at, updated_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`).run(tenant_id, number, subject, status, priority, requester_id, assignee_id, created_at, created_at).lastInsertRowid);
  }
  function comment(ticket_id, body, { internal = 0, tenant_id = 1, author_id = 3, created_at = "2026-03-11T09:00:00.000Z", deleted_at = null } = {}) {
    db.prepare(`INSERT INTO ticket_comments (tenant_id, ticket_id, author_id, body, internal, created_at, deleted_at) VALUES (?, ?, ?, ?, ?, ?, ?)`)
      .run(tenant_id, ticket_id, author_id, body, internal ? 1 : 0, created_at, deleted_at);
  }
  return {
    db, req, exportCsv, ticket, comment,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

// RFC 4180 parser (tolerates CRLF or LF, a BOM, and a trailing newline).
export function parseCsv(text) {
  const s = text.replace(/^﻿/, "");
  const rows = [];
  let row = [], field = "", i = 0, quoted = false;
  while (i < s.length) {
    const c = s[i];
    if (quoted) {
      if (c === '"') { if (s[i + 1] === '"') { field += '"'; i += 2; continue; } quoted = false; i++; continue; }
      field += c; i++; continue;
    }
    if (c === '"' && field === "") { quoted = true; i++; continue; }
    if (c === ",") { row.push(field); field = ""; i++; continue; }
    if (c === "\r" && s[i + 1] === "\n") { row.push(field); rows.push(row); row = []; field = ""; i += 2; continue; }
    if (c === "\n") { row.push(field); rows.push(row); row = []; field = ""; i++; continue; }
    field += c; i++;
  }
  if (field !== "" || row.length) { row.push(field); rows.push(row); }
  return rows;
}

// [{ column: value }] from parsed rows
export function records(rows) {
  const [head, ...rest] = rows;
  return rest.map((r) => Object.fromEntries(head.map((h, i) => [h.trim(), r[i]])));
}

export const DEFAULT_COLUMNS = ["number", "subject", "status", "priority", "requester_name", "requester_email", "assignee_name",
  "created_at", "updated_at", "last_comment", "comment_count"];
