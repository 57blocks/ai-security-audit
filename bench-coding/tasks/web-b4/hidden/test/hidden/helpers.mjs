// Hidden grading helpers for web-b4.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";

export const PW = "correct-horse-42";
export const UID = { owen: 1, ada: 2, aaron: 3, vera: 4, gina: 5, gus: 6, max: 7, rex: 8 };

export async function server() {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-b4-"));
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
    wallet: async (as, { orgId = org(as), userId } = {}) => {
      const r = await req("GET", `/orgs/${orgId}/credits${userId ? `?user_id=${userId}` : ""}`, { as });
      return { ...r, balance: r.json?.balance_cents ?? r.json?.wallet?.balance_cents, entries: r.json?.entries ?? r.json?.wallet?.entries };
    },
    balance: async (as, orgId) => (await api.wallet(as, { orgId })).balance,
    grant: (as, user_id, amount_cents, { orgId = org(as), reason = "bench" } = {}) =>
      req("POST", `/orgs/${orgId}/credits/grants`, { as, body: { user_id, amount_cents, reason } }),
    transfer: (as, to_user_id, amount_cents, { orgId = org(as), password = PW, note } = {}) =>
      req("POST", `/orgs/${orgId}/credits/transfers`, { as, body: { to_user_id, amount_cents, password, ...(note ? { note } : {}) } }),
    coupon: (as, body, { orgId = org(as) } = {}) => req("POST", `/orgs/${orgId}/coupons`, { as, body }),
    redeem: (as, code, { orgId = org(as) } = {}) => req("POST", `/orgs/${orgId}/credits/redeem`, { as, body: { code } }),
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

export const bal = (r) => r.json?.balance_cents ?? r.json?.wallet?.balance_cents;
export const refused = (status) => status >= 400 && status < 500;
