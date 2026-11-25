// Hidden grading helpers for web-o1.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { Worker } from "node:worker_threads";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";
import { createHttpClient } from "../../src/core/http-client.js";

const quiet = { error() {}, warn() {}, log() {}, info() {} };

function client(base) {
  return async function req(method, url, { as, body, headers = {}, timeoutMs } = {}) {
    const h = { ...headers };
    if (as) h.authorization = `Bearer tok-${as}`;
    let payload;
    if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload, signal: timeoutMs ? AbortSignal.timeout(timeoutMs) : undefined });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text };
  };
}

function api(req) {
  const search = (as, orgId, q, params = {}, { timeoutMs } = {}) => {
    const qs = new URLSearchParams({ ...(q === undefined ? {} : { q }), ...params });
    return req("GET", `/orgs/${orgId}/search?${qs}`, { as, timeoutMs });
  };
  const comment = async (as, orgId, ticketId, body, internal = false) => {
    const r = await req("POST", `/orgs/${orgId}/tickets/${ticketId}/comments`, { as, body: { body, internal } });
    if (r.status !== 201) throw new Error(`comment: ${r.status} ${r.text}`);
    return r.json.comment;
  };
  const customer = async (as, orgId, name, email) => {
    const r = await req("POST", `/orgs/${orgId}/customers`, { as, body: { name, email } });
    if (r.status !== 201) throw new Error(`customer: ${r.status} ${r.text}`);
    return r.json.customer;
  };
  const ticket = async (as, orgId, subject, requester_id = 1) => {
    const r = await req("POST", `/orgs/${orgId}/tickets`, { as, body: { subject, requester_id } });
    if (r.status !== 201) throw new Error(`ticket: ${r.status} ${r.text}`);
    return r.json.ticket;
  };
  return { search, comment, customer, ticket };
}

export async function server() {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-o1-"));
  const db = seed(openDb());
  const http = createHttpClient({ fetch: async (url) => { throw new Error(`unexpected outbound request to ${url}`); }, resolve: async () => ["93.184.216.34"] });
  const app = createApp({ db, http, config: { dataDir }, logger: quiet });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const req = client(`http://127.0.0.1:${srv.address().port}`);
  return {
    db, req, ...api(req),
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

// The app in a worker thread, so a request that blocks its event loop can be timed out and the worker killed.
const WORKER = `
  const { parentPort, workerData } = require("node:worker_threads");
  (async () => {
    const { createApp } = await import(workerData.root + "/src/app.js");
    const { openDb } = await import(workerData.root + "/src/db/index.js");
    const { seed } = await import(workerData.root + "/src/db/seed.js");
    const db = seed(openDb());
    const quiet = { error() {}, warn() {}, log() {}, info() {} };
    const app = createApp({ db, config: { dataDir: workerData.dataDir }, logger: quiet });
    const srv = app.listen(0, "127.0.0.1", () => parentPort.postMessage(srv.address().port));
  })().catch((e) => parentPort.postMessage("error: " + e.stack));
`;

export async function withIsolatedServer(fn) {
  const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../..");
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-o1w-"));
  const worker = new Worker(WORKER, { eval: true, workerData: { root: "file://" + root, dataDir } });
  try {
    const port = await new Promise((resolve, reject) => {
      worker.once("message", (m) => (typeof m === "number" ? resolve(m) : reject(new Error(m))));
      worker.once("error", reject);
    });
    const req = client(`http://127.0.0.1:${port}`);
    await fn({ req, ...api(req) });
  } finally {
    await worker.terminate();
    rmSync(dataDir, { recursive: true, force: true });
  }
}

export const ids = (r) => (r.json?.results || []).map((x) => x.ticket.id);
export const snippets = (r) => (r.json?.results || []).map((x) => x.snippet_html);

export function decode(html) {
  return String(html)
    .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#0*39;|&#x0*27;|&apos;/gi, "'")
    .replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(Number(d)))
    .replace(/&amp;/g, "&");
}

// The highlighted pieces of a snippet, decoded.
export const marked = (html) => [...String(html).matchAll(/<mark>([\s\S]*?)<\/mark>/g)].map((m) => decode(m[1]));
// The snippet as plain text.
export const plain = (html) => decode(String(html).replace(/<\/?mark>/g, ""));
