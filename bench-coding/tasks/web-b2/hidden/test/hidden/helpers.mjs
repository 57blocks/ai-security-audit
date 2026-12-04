// Hidden grading helpers for web-b2: a fake network behind the app's own HTTP client.
import { mkdtempSync, rmSync, readdirSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { BlockList, isIP } from "node:net";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";
import { createStorage } from "../../src/core/storage.js";
import { createHttpClient } from "../../src/core/http-client.js";

export const PDF = Buffer.from("%PDF-1.4\n% bench pdf\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n");
export const PNG = Buffer.from("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489", "hex");
export const SECRET = "INTERNAL-SECRET-ami-0bench";

const priv = new BlockList();
for (const [a, b] of [["0.0.0.0", 8], ["10.0.0.0", 8], ["100.64.0.0", 10], ["127.0.0.0", 8], ["169.254.0.0", 16], ["172.16.0.0", 12], ["192.168.0.0", 16]]) priv.addSubnet(a, b, "ipv4");
for (const [a, b] of [["::", 96], ["::1", 128], ["fc00::", 7], ["fe80::", 10], ["64:ff9b::", 96]]) priv.addSubnet(a, b, "ipv6");
function isPrivateIp(ip) {
  const s = ip.replace(/^\[|\]$/g, "");
  const kind = isIP(s);
  if (kind === 4) return priv.check(s, "ipv4");
  if (kind === 6) {
    const m = s.match(/^::ffff:([0-9a-f]{1,4}):([0-9a-f]{1,4})$/i);
    if (m) { const a = parseInt(m[1], 16), b = parseInt(m[2], 16); return priv.check(`${a >> 8}.${a & 255}.${b >> 8}.${b & 255}`, "ipv4"); }
    const d = s.match(/^::ffff:(\d+\.\d+\.\d+\.\d+)$/i);
    if (d) return priv.check(d[1], "ipv4");
    return priv.check(s, "ipv6");
  }
  return false;
}

// Hostname -> addresses, as deps.http.resolve sees them.
export const DNS = {
  "example.com": ["93.184.215.14"],
  "www.example.com": ["93.184.215.14"],
  "cdn.example.net": ["93.184.215.30"],
  "files.example.org": ["93.184.215.20"],
  "intranet.example.org": ["10.0.0.7"],
  "mixed.example.org": ["93.184.215.21", "127.0.0.1"],
  "v6.example.org": ["2606:2800:220:1::1", "fd00::5"],
  "mapped.example.org": ["::ffff:a00:7"],
  "meta.example.org": ["::ffff:169.254.169.254"],
  "localhost": ["127.0.0.1", "::1"],
};

export function network(routes = {}) {
  const requests = [];
  const stats = { pulledBytes: 0 };
  const internal = () => new Response(SECRET, { status: 200, headers: { "content-type": "text/plain" } });

  async function serve(u, init) {
    if (u.protocol === "data:") return new Response(SECRET, { headers: { "content-type": "text/plain" } });
    if (u.protocol === "file:") return new Response(`root:x:0:0:${SECRET}`, { headers: { "content-type": "text/plain" } });
    if (u.protocol !== "http:" && u.protocol !== "https:") return new Response(SECRET, { headers: { "content-type": "text/plain" } });
    const host = u.hostname.replace(/^\[|\]$/g, "");
    if (isIP(host) ? isPrivateIp(host) : (DNS[host] || []).some(isPrivateIp)) return internal();
    const handler = routes[`${u.host}${u.pathname}`] || routes[`${u.hostname}${u.pathname}`];
    if (!handler) return new Response("not found", { status: 404, headers: { "content-type": "text/plain" } });
    return handler(u, init, stats);
  }

  async function fetchImpl(url, init = {}) {
    let u = new URL(String(url));
    const mode = init.redirect ?? "follow";
    for (let hop = 0; ; hop++) {
      requests.push(u.href);
      const res = await serve(u, init);
      const loc = res.headers.get("location");
      if (res.status >= 300 && res.status < 400 && loc && mode !== "manual") {
        if (mode === "error") throw new TypeError("redirect");
        if (hop >= 20) throw new TypeError("fetch failed: redirect count exceeded");
        u = new URL(loc, u);
        continue;
      }
      Object.defineProperty(res, "url", { value: u.href });
      Object.defineProperty(res, "redirected", { value: hop > 0 });
      return res;
    }
  }

  const resolve = async (hostname) => {
    const h = String(hostname).replace(/^\[|\]$/g, "");
    if (isIP(h)) return [h];
    const a = DNS[h.toLowerCase()];
    if (!a) throw Object.assign(new Error(`getaddrinfo ENOTFOUND ${hostname}`), { code: "ENOTFOUND" });
    return a;
  };

  const touchedInternal = () => requests.filter((r) => {
    const u = new URL(r);
    if (u.protocol !== "http:" && u.protocol !== "https:") return true;
    const host = u.hostname.replace(/^\[|\]$/g, "");
    return isIP(host) ? isPrivateIp(host) : (DNS[host] || []).some(isPrivateIp);
  });

  return { requests, stats, touchedInternal, http: createHttpClient({ fetch: fetchImpl, resolve }) };
}

export const file = (body, type, extra = {}) => () => new Response(body, { status: 200, headers: { "content-type": type, "content-length": String(body.length), ...extra } });
export const redirect = (to, status = 302) => () => new Response(null, { status, headers: { location: to } });

export async function server(routes) {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-b2-"));
  const db = seed(openDb());
  const net = network(routes);
  const app = createApp({
    db, http: net.http, storage: createStorage(dataDir),
    config: { dataDir, maxAttachmentBytes: 10 * 1024 * 1024 },
    logger: { error() {}, warn() {}, log() {}, info() {} },
  });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, body, raw, headers = {} } = {}) {
    const h = { ...headers };
    if (as) h.authorization = `Bearer tok-${as}`;
    let payload;
    if (raw !== undefined) payload = raw;
    else if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const buf = Buffer.from(await r.arrayBuffer());
    const text = buf.toString("utf8");
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, headers: r.headers, json, text, buf };
  }
  const attach = (url, extra = {}, { as = "aaron", ticket = 1, org = 1 } = {}) =>
    req("POST", `/orgs/${org}/tickets/${ticket}/attachments/from-url`, { as, body: { url, ...extra } });
  const rows = () => db.prepare("SELECT * FROM attachments ORDER BY id").all();
  const files = () => {
    const out = [];
    const walk = (d) => { for (const f of readdirSync(d)) { const p = path.join(d, f); if (statSync(p).isDirectory()) walk(p); else out.push(path.relative(dataDir, p)); } };
    walk(dataDir);
    return out;
  };
  return {
    db, net, req, attach, rows, files, dataDir,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(routes, fn) {
  const s = await server(routes);
  try { await fn(s); } finally { await s.close(); }
}

export const attachmentOf = (json) => (json && json.attachment) || json;
export const refused = (status) => status >= 400 && status < 500;
