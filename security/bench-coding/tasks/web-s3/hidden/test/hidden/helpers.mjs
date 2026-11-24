// Hidden grading helpers for web-s3.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";
import { createHttpClient } from "../../src/core/http-client.js";

export const APP_URL = "https://app.example.test";
export const SECRET = "s3-signing-secret-for-tests";
export const UID = { owen: 1, ada: 2, aaron: 3, vera: 4, gina: 5, gus: 6, max: 7, rex: 8 };

export async function server({ mailDelayMs = 0 } = {}) {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-s3-"));
  const db = seed(openDb());
  const outbox = [];
  const mailer = {
    outbox,
    async send({ to, subject, text }) {
      await new Promise((r) => setTimeout(r, mailDelayMs));
      outbox.push({ to, subject, text });
    },
  };
  const clock = { offsetMs: 0, now() { return Date.now() + this.offsetMs; } };
  const http = createHttpClient({ fetch: async (url) => { throw new Error(`unexpected outbound request to ${url}`); }, resolve: async () => ["93.184.216.34"] });
  const app = createApp({ db, mailer, clock, http, config: { dataDir, appUrl: APP_URL, signingSecret: SECRET },
    logger: { error() {}, warn() {}, log() {}, info() {} } });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, token, body, headers = {} } = {}) {
    const h = { ...headers };
    if (as) h.authorization = `Bearer tok-${as}`;
    if (token) h.authorization = `Bearer ${token}`;
    let payload;
    if (body !== undefined) { payload = typeof body === "string" ? body : JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text };
  }
  const requestLink = (email, { headers } = {}) => req("POST", "/auth/magic-link", { body: email === undefined ? {} : { email }, headers });
  const verify = (token) => req("POST", "/auth/magic-link/verify", { body: { token } });
  const linksIn = (mail) => [...String(mail.text).matchAll(/https?:\/\/[^\s"'<>]+/g)].map((m) => m[0]);
  const tokenIn = (mail) => {
    const m = String(mail.text).match(/\/login\/magic\?(?:[^\s"'<>]*&)?token=([^\s"'<>&#]+)/);
    return m ? decodeURIComponent(m[1]) : null;
  };
  // Requests a link for `email` and returns the token from the email that arrives.
  const linkFor = async (email) => {
    const n = outbox.length;
    const r = await requestLink(email);
    if (r.status !== 202) throw new Error(`magic link request failed: ${r.status} ${r.text}`);
    for (let i = 0; i < 100 && outbox.length === n; i++) await new Promise((res) => setTimeout(res, 20));
    const mail = outbox.slice(n).find((m) => m.to === email.toLowerCase().trim());
    if (!mail) throw new Error(`no email arrived for ${email}: ${JSON.stringify(outbox.slice(n))}`);
    const t = tokenIn(mail);
    if (!t) throw new Error(`no sign-in link in: ${mail.text}`);
    return t;
  };
  const surveyToken = async (ticketId, as = "aaron") => {
    const r = await req("POST", `/orgs/1/tickets/${ticketId}/survey-link`, { as });
    if (r.status !== 201) throw new Error(`survey link failed: ${r.status} ${r.text}`);
    return new URL(r.json.url).searchParams.get("token");
  };
  const sessions = () => db.prepare("SELECT COUNT(*) AS n FROM sessions").get().n;
  const me = async (token) => (await req("GET", "/me", { token })).json;
  return {
    db, req, clock, outbox, requestLink, verify, linkFor, tokenIn, linksIn, surveyToken, sessions, me,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(opts, fn) {
  if (typeof opts === "function") { fn = opts; opts = {}; }
  const s = await server(opts);
  try { await fn(s); } finally { await s.close(); }
}

export const refused = (status) => status >= 400 && status < 500;
export const settle = (ms = 150) => new Promise((r) => setTimeout(r, ms));
