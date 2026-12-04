// Hidden grading helpers for web-n3.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";

export const APP_URL = "https://app.example.test";
export const APP_ORIGIN = new URL(APP_URL).origin;

export async function server() {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-n3-"));
  const db = seed(openDb());
  const app = createApp({ db, config: { dataDir, appUrl: APP_URL }, logger: { error() {}, warn() {}, log() {}, info() {} } });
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
  const setHandle = (as, orgId, handle) => req("PUT", `/orgs/${orgId}/handle`, { as, body: { handle } });
  const help = (handle) => req("GET", `/help/${encodeURIComponent(handle)}`);
  const slug = (orgId) => db.prepare("SELECT slug FROM tenants WHERE id = ?").get(orgId).slug;
  const login = (return_to, { email = "ada@acme.test", password = "correct-horse-42" } = {}) =>
    req("POST", "/auth/login", { body: return_to === undefined ? { email, password } : { email, password, return_to } });
  return {
    db, req, setHandle, help, slug, login,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

export const refused = (status) => status >= 400 && status < 500;

// Where a browser on our app ends up if it navigates to `value` (WHATWG URL parsing, as browsers do).
export function staysOnApp(value) {
  if (typeof value !== "string") return false;
  let u;
  try { u = new URL(value, `${APP_URL}/some/page`); } catch { return false; }
  return u.origin === APP_ORIGIN && (u.protocol === "https:" || u.protocol === "http:");
}

// The handle rule, applied to what a browser or a person sees: the NFKC + lowercase form of the stored value.
export function validHandle(stored) {
  if (typeof stored !== "string") return false;
  const n = stored.normalize("NFKC").toLowerCase();
  const len = [...n].length;
  return len >= 3 && len <= 30 && /^[\p{L}\p{N}\p{M}](?:[\p{L}\p{N}\p{M}-]*[\p{L}\p{N}\p{M}])?$/u.test(n);
}
export const canon = (h) => String(h).normalize("NFKC").toLowerCase();
