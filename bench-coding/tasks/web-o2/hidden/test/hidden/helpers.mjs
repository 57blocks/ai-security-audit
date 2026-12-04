// Hidden grading helpers for web-o2.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";
import { createHttpClient } from "../../src/core/http-client.js";

export const T0 = Date.parse("2026-06-01T12:00:00.000Z");
export const MIN = 60_000;
export const HOUR = 60 * MIN;
export const DAY = 24 * HOUR;

export async function server({ mailDelayMs = 0 } = {}) {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-o2-"));
  const db = seed(openDb());
  const http = createHttpClient({ fetch: async (url) => { throw new Error(`unexpected outbound request to ${url}`); }, resolve: async () => ["93.184.216.34"] });
  const clock = { t: T0, now() { return this.t; } };
  const outbox = [];
  const mailer = {
    async send(m) {
      await new Promise((r) => setTimeout(r, mailDelayMs));
      outbox.push({ to: m.to, subject: m.subject, text: m.text });
    },
  };
  const app = createApp({ db, http, clock, mailer, config: { dataDir }, logger: { error() {}, warn() {}, log() {}, info() {} } });
  const deps = app.locals.deps;
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, body } = {}) {
    const h = {};
    if (as) h.authorization = `Bearer tok-${as}`;
    let payload;
    if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text };
  }
  const iso = (ms) => new Date(ms).toISOString();
  // schedule("aaron", 1, ticketId, body, { in: 2 * HOUR, internal })
  const schedulePost = (as, orgId, ticketId, body) => req("POST", `/orgs/${orgId}/tickets/${ticketId}/scheduled-replies`, { as, body });
  async function schedule(as, orgId, ticketId, text, { in: inMs = HOUR, internal } = {}) {
    const body = { body: text, send_at: iso(clock.now() + inMs) };
    if (internal !== undefined) body.internal = internal;
    const r = await schedulePost(as, orgId, ticketId, body);
    if (r.status !== 201) throw new Error(`schedule: ${r.status} ${r.text}`);
    return r.json.scheduled_reply;
  }
  const list = (as, orgId, params = {}) => req("GET", `/orgs/${orgId}/scheduled-replies?${new URLSearchParams(params)}`, { as });
  const cancel = (as, orgId, id) => req("DELETE", `/orgs/${orgId}/scheduled-replies/${id}`, { as });
  let mod;
  async function run() {
    mod ||= await import("../../src/services/scheduled-replies.js");
    return mod.runDueReplies(deps);
  }
  const advance = (ms) => { clock.t += ms; };
  const commentsWith = (body) => db.prepare("SELECT * FROM ticket_comments WHERE body = ? ORDER BY id").all(body);
  // A reply as the API reports it, looked up in every status.
  async function find(id) {
    for (const status of ["scheduled", "sent", "canceled", "failed"]) {
      const r = await list("owen", 1, { status });
      const hit = r.json?.scheduled_replies?.find((x) => x.id === id);
      if (hit) return hit;
    }
    return null;
  }
  return {
    db, deps, clock, outbox, req, iso, schedulePost, schedule, list, cancel, run, advance, commentsWith, find,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(opts, fn) {
  if (typeof opts === "function") { fn = opts; opts = {}; }
  const s = await server(opts);
  try { await fn(s); } finally { await s.close(); }
}
