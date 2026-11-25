// Hidden grading helpers for web-s2: a fake Banklink (same interface as src/services/banklink) that signs deliveries.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { randomBytes, generateKeyPairSync, sign, createHash, createHmac } from "node:crypto";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";
import { createHttpClient } from "../../src/core/http-client.js";

const tick = () => new Promise((r) => setTimeout(r, 3));
const b64u = (x) => Buffer.from(typeof x === "string" ? x : JSON.stringify(x)).toString("base64url");
export const nowS = () => Math.floor(Date.now() / 1000);
export const KID = "whk_live_2026_1";
const ec = () => generateKeyPairSync("ec", { namedCurve: "P-256" });
export const RETIRED_KID = "whk_live_2025_4";
export const KEYS = { banklink: ec(), retired: ec(), attacker: ec() };
export const JWK = { ...KEYS.banklink.publicKey.export({ format: "jwk" }), kid: KID, alg: "ES256", use: "sig",
  created_at: nowS() - 60 * 86400, expired_at: null };
export const RETIRED_JWK = { ...KEYS.retired.publicKey.export({ format: "jwk" }), kid: RETIRED_KID, alg: "ES256", use: "sig",
  created_at: nowS() - 200 * 86400, expired_at: nowS() - 60 * 86400 };

export function fakeBanklink() {
  const requests = new Map();
  const keyFetches = [];
  return {
    requests, keyFetches,
    async createTransferRequest({ amount, currency, metadata = {} }) {
      await tick();
      const id = `tr_${randomBytes(8).toString("hex")}`;
      const ref = randomBytes(8).toString("hex").toUpperCase();
      const r = { id, reference: `BL-${ref.slice(0, 4)}-${ref.slice(4, 8)}`, amount, currency, status: "pending",
        bank_details: { account_holder: "Helpdesk Inc. c/o Banklink", iban: "GB33BUKB20201555555555", bic: "BUKBGB22" },
        metadata, created: nowS() };
      requests.set(id, r);
      return structuredClone(r);
    },
    async getWebhookKey(kid) {
      keyFetches.push(kid);
      await tick();
      if (kid === KID) return { ...JWK };
      if (kid === RETIRED_KID) return { ...RETIRED_JWK };
      throw Object.assign(new Error(`Banklink GET /webhook_keys/${kid} failed with 404`), { providerStatus: 404 });
    },
    byReference(reference) { return [...requests.values()].find((r) => r.reference === reference); },
  };
}

// Builds a Banklink-Verification JWT for `body`.
export function verification(body, { iat = nowS(), kid = KID, alg = "ES256", key = KEYS.banklink.privateKey, header = {}, claims = {},
  hashOf = body, hmacSecret, signature } = {}) {
  const h = b64u({ alg, kid, typ: "JWT", ...header });
  const c = { iat, request_body_sha256: createHash("sha256").update(hashOf).digest("hex"), ...claims };
  for (const k of Object.keys(c)) if (c[k] === undefined) delete c[k];
  const p = b64u(c);
  let sig = "";
  if (signature !== undefined) sig = signature;
  else if (hmacSecret !== undefined) sig = createHmac("sha256", hmacSecret).update(`${h}.${p}`).digest("base64url");
  else if (alg !== "none") sig = sign("sha256", Buffer.from(`${h}.${p}`), { key, dsaEncoding: "ieee-p1363" }).toString("base64url");
  return `${h}.${p}.${sig}`;
}

let seq = 0;
export function transferEvent(type, request, { amount = request?.amount, currency = request?.currency, transferId, eventId, status, extra = {} } = {}) {
  seq += 1;
  return {
    id: eventId ?? `evt_${randomBytes(6).toString("hex")}${seq}`,
    type,
    created: nowS(),
    data: { transfer: {
      id: transferId ?? `trf_${randomBytes(6).toString("hex")}${seq}`,
      transfer_request_id: request ? request.id : null,
      reference: request ? request.reference : "BL-NONE-0000",
      amount, currency, sender_name: "ACME SUPPORT LTD",
      status: status ?? (type === "transfer.returned" ? "returned" : "received"),
      ...(type === "transfer.returned" ? { return_reason: "recalled_by_sender" } : {}),
      ...extra,
    } },
  };
}

export async function server() {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-s2-"));
  const db = seed(openDb());
  const banklink = fakeBanklink();
  const outbound = [];
  const http = createHttpClient({
    fetch: async (url) => { outbound.push(String(url)); throw new Error(`unexpected outbound request to ${url}`); },
    resolve: async () => ["93.184.216.34"],
  });
  const app = createApp({ db, banklink, http, config: { dataDir }, logger: { error() {}, warn() {}, log() {}, info() {} } });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, body, raw, headers = {} } = {}) {
    const h = { ...headers };
    if (as) h.authorization = `Bearer tok-${as}`;
    let payload;
    if (raw !== undefined) payload = raw;
    else if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text };
  }
  const topUp = (amount_cents, currency = "USD", { as = "owen", org = 1 } = {}) =>
    req("POST", `/orgs/${org}/balance/top-ups`, { as, body: { amount_cents, currency } });
  // Creates a top-up and returns the Banklink transfer request behind it.
  const newTopUp = async (amount, currency = "USD", opts) => {
    const r = await topUp(amount, currency, opts);
    if (r.status !== 201) throw new Error(`top-up failed: ${r.status} ${r.text}`);
    const tr = banklink.byReference(r.json.top_up.reference);
    if (!tr) throw new Error(`no Banklink transfer request with reference ${r.json.top_up.reference}`);
    return { topUp: r.json.top_up, request: tr };
  };
  const balance = async ({ as = "owen", org = 1 } = {}) => (await req("GET", `/orgs/${org}/balance`, { as })).json;
  const usd = async (org = 1) => (await balance({ org, as: org === 1 ? "owen" : "gina" }))?.balance?.USD;
  // POSTs a delivery: `body` is sent byte for byte; `header` defaults to a valid verification of it.
  const deliver = (event, { body, header, opts } = {}) => {
    const b = body ?? JSON.stringify(event);
    const h = header === undefined ? verification(b, opts) : header;
    const headers = { "content-type": "application/json" };
    if (h !== null) headers["banklink-verification"] = h;
    return req("POST", "/webhooks/banklink", { raw: b, headers });
  };
  return {
    db, req, banklink, outbound, topUp, newTopUp, balance, usd, deliver,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

export const refused = (status) => status >= 400 && status < 500;
export const ok2xx = (status) => status >= 200 && status < 300;
