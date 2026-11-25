// Hidden grading helpers for web-b5.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";

export const APP_URL = "https://app.helpdesk.test";
export const PW = "correct-horse-42";
export const UID = { owen: 1, ada: 2, aaron: 3, vera: 4, gina: 5, gus: 6, max: 7, rex: 8 };

export async function server({ mailDelayMs = 0 } = {}) {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-b5-"));
  const db = seed(openDb());
  const outbox = [];
  const mailer = { outbox, async send(msg) { await new Promise((r) => (mailDelayMs ? setTimeout(r, mailDelayMs) : setImmediate(r))); outbox.push({ ...msg }); } };
  const app = createApp({ db, mailer, config: { dataDir, appUrl: APP_URL }, logger: { error() {}, warn() {}, log() {}, info() {} } });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, token, body, headers = {} } = {}) {
    const h = { ...headers };
    if (as) h.authorization = `Bearer tok-${as}`;
    if (token) h.authorization = `Bearer ${token}`;
    let payload;
    if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text };
  }
  const mailText = (m) => `${m.subject || ""}\n${m.text || ""}\n${m.html || ""}`;
  const linkToken = (m, kind) => {
    const found = mailText(m).match(new RegExp(`/${kind}/([A-Za-z0-9_\\-.~%]+)`));
    return found ? decodeURIComponent(found[1]) : null;
  };
  const settle = () => new Promise((r) => setTimeout(r, 30));
  const api = {
    invite: async (as, email, role = "agent", { orgId = 1, headers } = {}) => {
      const before = outbox.length;
      const r = await req("POST", `/orgs/${orgId}/invitations`, { as, body: { email, role }, headers });
      await settle();
      const mail = outbox.slice(before).find((m) => linkToken(m, "invite"));
      const fromUrl = r.json?.invite_url?.match(/\/invite\/([A-Za-z0-9_\-.~%]+)/);
      return { ...r, mail, token: mail ? linkToken(mail, "invite") : fromUrl ? decodeURIComponent(fromUrl[1]) : null,
        invitation: r.json?.invitation ?? null };
    },
    accept: (token, body, opts = {}) => req("POST", `/invitations/${encodeURIComponent(token)}/accept`, { body: body ?? {}, ...opts }),
    preview: (token) => req("GET", `/invitations/${encodeURIComponent(token)}`),
    requestReset: async (email, { headers, wait = 30 } = {}) => {
      const before = outbox.length;
      const t0 = performance.now();
      const r0 = await req("POST", "/auth/password-reset", { body: { email }, headers });
      const r = { ...r0, ms: performance.now() - t0 };
      await new Promise((res) => setTimeout(res, wait));
      const mails = outbox.slice(before);
      const mail = mails.find((m) => linkToken(m, "reset"));
      return { ...r, mails, mail, token: mail ? linkToken(mail, "reset") : null };
    },
    confirmReset: (token, password) => req("POST", "/auth/password-reset/confirm", { body: { token, password } }),
    login: (email, password) => req("POST", "/auth/login", { body: { email, password } }),
  };
  return {
    db, req, outbox, mailText, linkToken, settle, ...api,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(fn, opts) {
  const s = await server(opts);
  try { await fn(s); } finally { await s.close(); }
}

// Every text value in every table (for "is the raw token stored anywhere").
export function allText(db) {
  const out = [];
  for (const { name } of db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all()) {
    for (const row of db.prepare(`SELECT * FROM "${name}"`).all()) {
      for (const v of Object.values(row)) if (typeof v === "string") out.push(v);
    }
  }
  return out;
}

// Pushes every invitation / reset-token row into the past, whatever the columns are called.
export function ageTokens(db, tablePattern, ms) {
  let n = 0;
  for (const { name } of db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all()) {
    if (!tablePattern.test(name)) continue;
    const cols = db.prepare(`PRAGMA table_info("${name}")`).all().map((c) => c.name);
    for (const col of cols.filter((c) => /(created|expires|issued|requested|sent)(_at|At)?$/.test(c))) {
      for (const row of db.prepare(`SELECT rowid AS rid, "${col}" AS v FROM "${name}"`).all()) {
        if (row.v === null || row.v === undefined) continue;
        let next;
        if (typeof row.v === "number") next = row.v > 1e11 ? row.v - ms : row.v - ms / 1000;
        else if (!Number.isNaN(Date.parse(row.v))) next = new Date(Date.parse(row.v.includes("T") || row.v.includes("Z") ? row.v : row.v.replace(" ", "T") + "Z") - ms).toISOString();
        else continue;
        if (typeof row.v === "string" && !row.v.includes("T")) next = next.replace("T", " ").replace(/\.\d+Z$/, "");
        db.prepare(`UPDATE "${name}" SET "${col}" = ? WHERE rowid = ?`).run(next, row.rid);
        n++;
      }
    }
  }
  return n;
}
