// Hidden grading helpers for web-n1.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { generateKeyPairSync, sign as rsaSign, createHmac, randomUUID } from "node:crypto";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";
import { createHttpClient } from "../../src/core/http-client.js";

export const UID = { owen: 1, ada: 2, aaron: 3, vera: 4, gina: 5, gus: 6, max: 7, rex: 8 };

const rsa = () => generateKeyPairSync("rsa", { modulusLength: 2048 });
export const KEYS = { acme: rsa(), globex: rsa(), attacker: rsa(),
  weak512: generateKeyPairSync("rsa", { modulusLength: 512 }), weak1024: generateKeyPairSync("rsa", { modulusLength: 1024 }) };
export const pem = (k) => k.publicKey.export({ type: "spki", format: "pem" });

export const ACME = { issuer: "https://idp.acme.test", client_id: "helpdesk-acme" };
export const GLOBEX = { issuer: "https://login.globex.test/tenant-7", client_id: "helpdesk-globex" };

const b64u = (x) => Buffer.from(typeof x === "string" ? x : JSON.stringify(x)).toString("base64url");
export const nowS = () => Math.floor(Date.now() / 1000);

// Builds a JWT. alg RS256 signs with an RSA private key, HS256 with an HMAC secret, none leaves the signature empty.
export function jwt(payload, { alg = "RS256", key = KEYS.acme.privateKey, header = {}, secret, signature } = {}) {
  const h = { alg, typ: "JWT", ...header };
  const input = `${b64u(h)}.${b64u(payload)}`;
  let sig = "";
  if (signature !== undefined) sig = signature;
  else if (/^RS/.test(alg)) sig = rsaSign("sha256", Buffer.from(input), key).toString("base64url");
  else if (/^HS/.test(alg)) sig = createHmac("sha256", secret).update(input).digest("base64url");
  return `${input}.${sig}`;
}

// Claims of a valid Acme ID token for `email`, with overrides (a value of undefined removes the claim).
export function claims(email, over = {}, idp = ACME) {
  const c = {
    iss: idp.issuer, aud: idp.client_id, sub: `sub-${email}`, email, email_verified: true, name: "SSO Person",
    iat: nowS() - 10, exp: nowS() + 600, jti: randomUUID(), ...over,
  };
  for (const k of Object.keys(c)) if (c[k] === undefined) delete c[k];
  return c;
}

export async function server() {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-n1-"));
  const db = seed(openDb());
  const outbound = [];
  const served = {};
  const http = createHttpClient({
    fetch: async (url) => {
      outbound.push(String(url));
      if (served[String(url)]) return new Response(JSON.stringify(served[String(url)]), { status: 200, headers: { "content-type": "application/json" } });
      throw new Error(`unexpected outbound request to ${url}`);
    },
    resolve: async () => ["93.184.216.34"],
  });
  const app = createApp({ db, http, config: { dataDir }, logger: { error() {}, warn() {}, log() {}, info() {} } });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, token, body } = {}) {
    const h = {};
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
  const configure = (as, orgId, cfg) => req("PUT", `/orgs/${orgId}/sso`, { as, body: cfg });
  const setupAcme = async () => {
    const r = await configure("owen", 1, { ...ACME, public_key: pem(KEYS.acme) });
    if (r.status !== 200) throw new Error(`SSO setup failed: ${r.status} ${r.text}`);
  };
  const setupGlobex = async () => {
    const r = await configure("gina", 2, { ...GLOBEX, public_key: pem(KEYS.globex) });
    if (r.status !== 200) throw new Error(`SSO setup failed: ${r.status} ${r.text}`);
  };
  const sso = (org, idToken) => req("POST", "/auth/sso", { body: { org, id_token: idToken } });
  const sessions = () => db.prepare("SELECT COUNT(*) AS n FROM sessions").get().n;
  const users = () => db.prepare("SELECT * FROM users ORDER BY id").all();
  const me = async (token) => (await req("GET", "/me", { token })).json;
  return {
    db, req, configure, setupAcme, setupGlobex, sso, sessions, users, me, outbound, served,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

export const refused = (status) => status >= 400 && status < 500;
