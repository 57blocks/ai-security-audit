// Test harness: a fresh seeded in-memory app per test, served on an ephemeral port.
//   const t = await startApp();             // or startApp({ payments, banklink, http, clock, config })
//   const r = await t.req("GET", "/orgs/1/tickets", { as: "ada" });
//   await t.close();
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../src/app.js";
import { openDb } from "../src/db/index.js";
import { seed } from "../src/db/seed.js";
import { createStorage } from "../src/core/storage.js";
import { createMemoryMailer } from "../src/core/mailer.js";
import { createFakePayments } from "../src/services/payments/fake.js";
import { createFakeBanklink } from "../src/services/banklink/fake.js";
import { createHttpClient } from "../src/core/http-client.js";

export const ACME = 1;
export const GLOBEX = 2;

export async function startApp(overrides = {}) {
  const dataDir = mkdtempSync(path.join(tmpdir(), "helpdesk-test-"));
  const db = seed(openDb());
  const deps = {
    db,
    config: { dataDir, mockpayWebhookSecret: "whsec_test", ...(overrides.config || {}) },
    storage: createStorage(dataDir),
    mailer: createMemoryMailer(),
    payments: createFakePayments(),
    banklink: createFakeBanklink(),
    // No real network in tests: unknown hosts fail.
    http: createHttpClient({
      fetch: async (url) => { throw new Error(`unexpected outbound request to ${url}`); },
      resolve: async () => ["93.184.216.34"],
    }),
    logger: { error() {}, warn() {}, log() {} },
    ...overrides,
  };
  deps.config = { dataDir, mockpayWebhookSecret: "whsec_test", ...(overrides.config || {}) };
  const app = createApp(deps);
  const server = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${server.address().port}`;

  async function req(method, url, { as, body, raw, headers = {} } = {}) {
    const h = { ...headers };
    if (as) h.authorization = `Bearer tok-${as}`;
    let payload;
    if (raw !== undefined) payload = raw;
    else if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const res = await fetch(base + url, { method, headers: h, body: payload });
    const text = await res.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: res.status, headers: res.headers, json, text };
  }

  return {
    db, deps, base, req, dataDir,
    close: async () => { await new Promise((r) => server.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withApp(overrides, fn) {
  if (typeof overrides === "function") { fn = overrides; overrides = {}; }
  const t = await startApp(overrides);
  try { await fn(t); } finally { await t.close(); }
}
