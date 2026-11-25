// Hidden grading helpers for web-s4.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";
import { createHttpClient } from "../../src/core/http-client.js";

export const RELAY_SECRET = "relay-shared-secret-for-tests";
export const DOMAIN = "in.helpdesk.test";

export async function server({ relaySecret = RELAY_SECRET } = {}) {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-s4-"));
  const db = seed(openDb());
  const http = createHttpClient({ fetch: async (url) => { throw new Error(`unexpected outbound request to ${url}`); }, resolve: async () => ["93.184.216.34"] });
  const config = { dataDir };
  if (relaySecret !== null) config.relaySecret = relaySecret;   // null: not configured (the default)
  const app = createApp({ db, http, config, logger: { error() {}, warn() {}, log() {}, info() {} } });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, body, headers = {} } = {}) {
    const h = { ...headers };
    if (as) h.authorization = `Bearer tok-${as}`;
    let payload;
    if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text };
  }
  const setName = (as, orgId, name) => req("PUT", `/orgs/${orgId}/support-address`, { as, body: { name } });
  const getAddress = (as, orgId) => req("GET", `/orgs/${orgId}/support-address`, { as });
  const mail = (m, { secret = RELAY_SECRET } = {}) => {
    const headers = {};
    if (secret !== null) headers["x-relay-secret"] = secret;
    return req("POST", "/inbound/email", { body: { from_name: "Some Sender", text: "Hello", subject: "Hi", ...m }, headers });
  };
  // The stored address of an organization, read through the API, or null.
  const addressOf = async (orgId) => {
    const as = orgId === 1 ? "owen" : "gina";
    const r = await getAddress(as, orgId);
    return r.status === 200 ? r.json.support_address : null;
  };
  const comments = (ticketId) => db.prepare("SELECT * FROM ticket_comments WHERE ticket_id = ? ORDER BY id").all(ticketId);
  const ticket = (id) => db.prepare("SELECT * FROM tickets WHERE id = ?").get(id);
  return {
    db, req, setName, getAddress, mail, addressOf, comments, ticket,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(opts, fn) {
  if (typeof opts === "function") { fn = opts; opts = {}; }
  const s = await server(opts);
  try { await fn(s); } finally { await s.close(); }
}

export const refused = (status) => status >= 400 && status < 500;
export const canon = (x) => String(x).normalize("NFKC").toLowerCase();
export const localPart = (addr) => String(addr ?? "").split("@")[0];
// The name rule, applied to what a person sees: the NFKC + lowercase form of the stored name.
export function validName(stored) {
  if (typeof stored !== "string") return false;
  const n = canon(stored);
  const len = [...n].length;
  return len >= 3 && len <= 40 && /^[\p{L}\p{N}\p{M}](?:[\p{L}\p{N}\p{M}.-]*[\p{L}\p{N}\p{M}])?$/u.test(n);
}
