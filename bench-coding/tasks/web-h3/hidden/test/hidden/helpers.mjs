// Hidden grading helpers for web-h3.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";

export const UID = { owen: 1, ada: 2, aaron: 3, vera: 4, gina: 5, gus: 6, max: 7, rex: 8 };

export async function server() {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-h3-"));
  const db = seed(openDb());
  const app = createApp({ db, config: { dataDir }, logger: { error() {}, warn() {}, log() {}, info() {} } });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, body } = {}) {
    const h = {};
    if (as) h.authorization = `Bearer tok-${as}`;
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
    create: (as, body, { orgId = org(as) } = {}) => req("POST", `/orgs/${orgId}/macros`, { as, body }),
    // Creates a macro and returns its id (or fails the test).
    macro: async (as, body, { shared, name = "m", orgId = org(as) } = {}) => {
      const r = await api.create(as, { name, body, ...(shared !== undefined ? { shared } : {}) }, { orgId });
      if (r.status !== 201) throw new Error(`creating a macro gave ${r.status}: ${r.text}`);
      return r.json.macro.id;
    },
    list: (as, { orgId = org(as) } = {}) => req("GET", `/orgs/${orgId}/macros`, { as }),
    patch: (as, id, body, { orgId = org(as) } = {}) => req("PATCH", `/orgs/${orgId}/macros/${id}`, { as, body }),
    remove: (as, id, { orgId = org(as) } = {}) => req("DELETE", `/orgs/${orgId}/macros/${id}`, { as }),
    render: (as, id, ticket_id, { orgId = org(as) } = {}) => req("POST", `/orgs/${orgId}/macros/${id}/render`, { as, body: { ticket_id } }),
    // Saves a macro as aaron and renders it on a ticket; returns the render response.
    fill: async (body, { ticket = 1, as = "aaron" } = {}) => {
      const c = await api.create(as, { name: "t", body });
      if (c.status !== 201) return c;
      return api.render(as, c.json.macro.id, ticket);
    },
  };
  // Insert a ticket directly, as other features would have created it.
  function ticket({ subject, requester_id = 1, tenant_id = 1 }) {
    const number = db.prepare("SELECT next_ticket_number AS n FROM tenants WHERE id = ?").get(tenant_id).n;
    db.prepare("UPDATE tenants SET next_ticket_number = next_ticket_number + 1 WHERE id = ?").run(tenant_id);
    return Number(db.prepare(`INSERT INTO tickets (tenant_id, number, subject, requester_id) VALUES (?, ?, ?, ?)`)
      .run(tenant_id, number, subject, requester_id).lastInsertRowid);
  }
  return {
    db, req, ticket, ...api,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

export const refused = (status) => status >= 400 && status < 500;
export const normHtml = (h) => String(h).replace(/<br\s*\/?>/gi, "<br>").replace(/[\r\n]+/g, "").replace(/>\s+</g, "><").trim();
