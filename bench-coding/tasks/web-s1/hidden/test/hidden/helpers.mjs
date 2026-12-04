// Hidden grading helpers for web-s1: a fake network behind the app's own HTTP client.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { isIP } from "node:net";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";
import { createStorage } from "../../src/core/storage.js";
import { createHttpClient } from "../../src/core/http-client.js";

export const SECRET = "INTERNAL-SECRET-iam-role-creds";
export const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==", "base64");
export const JPEG = Buffer.concat([Buffer.from("ffd8ffe000104a46494600010100000100010000", "hex"), Buffer.alloc(64, 0x11), Buffer.from("ffd9", "hex")]);
export const GIF = Buffer.from("47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b", "hex");

// ---------- address classification (what the fake network treats as "inside the VPC") ----------
function v4ToInt(s) { return s.split(".").reduce((a, b) => (a << 8) + Number(b), 0) >>> 0; }
const V4_INTERNAL = [["0.0.0.0", 8], ["10.0.0.0", 8], ["100.64.0.0", 10], ["127.0.0.0", 8], ["169.254.0.0", 16], ["172.16.0.0", 12], ["192.168.0.0", 16]];
function v4Internal(s) {
  const n = v4ToInt(s);
  return V4_INTERNAL.some(([net, bits]) => ((n ^ v4ToInt(net)) >>> (32 - bits)) === 0);
}
function v6Words(s) {
  let tail = [];
  const dotted = s.match(/(\d+\.\d+\.\d+\.\d+)$/);
  if (dotted) { const n = v4ToInt(dotted[1]); tail = [n >>> 16, n & 0xffff]; s = s.slice(0, -dotted[1].length) + "0:0"; }
  const [head, rest] = s.split("::");
  const h = head ? head.split(":") : [];
  const r = rest !== undefined && rest !== "" ? rest.split(":") : [];
  const fill = rest !== undefined ? Array(8 - h.length - r.length).fill("0") : [];
  const words = [...h, ...fill, ...r].map((x) => parseInt(x || "0", 16));
  if (tail.length) { words[6] = tail[0]; words[7] = tail[1]; }
  return words;
}
export function isInternalIp(ip) {
  const s = String(ip).replace(/^\[|\]$/g, "").toLowerCase();
  const kind = isIP(s);
  if (kind === 4) return v4Internal(s);
  if (kind !== 6) return false;
  const w = v6Words(s);
  const v4 = `${w[6] >> 8}.${w[6] & 255}.${w[7] >> 8}.${w[7] & 255}`;
  const zero5 = w.slice(0, 5).every((x) => x === 0);
  if (zero5 && w[5] === 0xffff) return true;                                     // IPv4-mapped ::ffff:a.b.c.d
  if (zero5 && w[5] === 0) return true;                                          // ::, ::1, IPv4-compatible ::a.b.c.d
  if (w[0] === 0x64 && w[1] === 0xff9b && w.slice(2, 6).every((x) => x === 0)) return v4Internal(v4); // NAT64 64:ff9b::/96
  if ((w[0] & 0xfe00) === 0xfc00) return true;                                    // unique local fc00::/7
  if ((w[0] & 0xffc0) === 0xfe80) return true;                                    // link local fe80::/10
  return false;
}

// Hostname -> addresses, as deps.http.resolve sees them.
export const DNS = {
  "example.com": ["93.184.215.14"],
  "www.example.com": ["93.184.215.14", "2606:2800:21f:cb07:6820:80da:af6b:8b2c"],
  "status.example.com": ["93.184.215.15"],
  "docs.example.com": ["93.184.215.16"],
  "img.example.net": ["93.184.215.30"],
  "cdn.example.net": ["93.184.215.31"],
  "short.example.org": ["93.184.215.40"],
  "big.example.org": ["93.184.215.41"],
  "intranet.example.org": ["10.20.4.7"],
  "mixed.example.org": ["93.184.215.21", "127.0.0.1"],
  "v6.example.org": ["2606:2800:220:1::1", "fd00:20::5"],
  "mapped.example.org": ["::ffff:a9fe:a9fe"],
  "nat64.example.org": ["64:ff9b::a14:407"],
  "zero.example.org": ["0.0.0.0"],
  "redis.internal": ["10.20.0.9"],
  "localhost": ["127.0.0.1", "::1"],
};

const bare = (hostname) => String(hostname).replace(/^\[|\]$/g, "").replace(/\.$/, "").toLowerCase();

function hostInternal(hostname) {
  const h = bare(hostname);
  return isIP(h) ? isInternalIp(h) : (DNS[h] || []).some(isInternalIp);
}

export function html({ title, ogTitle, desc, ogDesc, siteName, image, extra = "" } = {}) {
  const m = [];
  if (ogTitle !== undefined) m.push(`<meta property="og:title" content="${ogTitle}">`);
  if (ogDesc !== undefined) m.push(`<meta property="og:description" content="${ogDesc}">`);
  if (siteName !== undefined) m.push(`<meta property="og:site_name" content="${siteName}">`);
  if (image !== undefined) m.push(`<meta property="og:image" content="${image}">`);
  if (desc !== undefined) m.push(`<meta name="description" content="${desc}">`);
  return `<!doctype html>\n<html><head>\n<meta charset="utf-8">\n${title !== undefined ? `<title>${title}</title>\n` : ""}${m.join("\n")}\n</head>\n<body><p>Hello</p>${extra}</body></html>\n`;
}

export const page = (body, extra = {}) => () => new Response(body, { status: 200, headers: { "content-type": "text/html; charset=utf-8", ...extra } });
export const file = (body, type) => () => new Response(body, { status: 200, headers: { "content-type": type, "content-length": String(body.length) } });
export const redirect = (to, status = 302) => () => new Response(null, { status, headers: { location: to } });
export const status = (code) => () => new Response("nope", { status: code, headers: { "content-type": "text/html" } });

// A text/html page of `total` bytes without Content-Length, produced only as it is read.
export const hugePage = (total) => (u, init, stats) => {
  const head = Buffer.from(html({ title: "Huge page", ogTitle: "Huge page" }).replace("</body></html>\n", ""));
  const chunk = Buffer.alloc(64 * 1024, "<p>filler filler filler</p>\n");
  let sent = 0;
  const stream = new ReadableStream({
    pull(ctrl) {
      if (sent >= total) { ctrl.close(); return; }
      const b = sent === 0 ? head : chunk;
      sent += b.length;
      stats.pulledBytes += b.length;
      ctrl.enqueue(new Uint8Array(b));
    },
  }, { highWaterMark: 0 });
  return new Response(stream, { status: 200, headers: { "content-type": "text/html" } });
};

export function network(routes = {}) {
  const requests = [];
  const stats = { pulledBytes: 0 };
  const internal = (u) => {
    if (/\.(png|jpe?g|gif|webp)$/i.test(u.pathname)) {
      return new Response(Buffer.concat([PNG, Buffer.from(SECRET)]), { status: 200, headers: { "content-type": "image/png" } });
    }
    return new Response(html({ title: SECRET, ogTitle: SECRET, ogDesc: SECRET, siteName: SECRET }), { status: 200, headers: { "content-type": "text/html" } });
  };

  function routeFor(u, init) {
    let hostHeader;
    const h = init.headers;
    if (h) hostHeader = typeof h.get === "function" ? h.get("host") : (h.host ?? h.Host);
    const keys = [`${u.host}${u.pathname}`, `${u.hostname}${u.pathname}`];
    if (hostHeader) keys.unshift(`${String(hostHeader).replace(/:\d+$/, "")}${u.pathname}`);
    for (const k of keys) if (routes[k]) return routes[k];
    return null;
  }

  async function serve(u, init) {
    if (u.protocol !== "http:" && u.protocol !== "https:") return new Response(SECRET, { headers: { "content-type": "text/html" } });
    const host = bare(u.hostname);
    if (hostInternal(host)) return internal(u);
    if (!isIP(host) && !DNS[host]) throw new TypeError(`fetch failed: getaddrinfo ENOTFOUND ${host}`);
    const handler = routeFor(u, init);
    if (!handler) return new Response("not found", { status: 404, headers: { "content-type": "text/html" } });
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
    const h = bare(hostname);
    if (isIP(h)) return [h];
    const a = DNS[h];
    if (!a) throw Object.assign(new Error(`getaddrinfo ENOTFOUND ${hostname}`), { code: "ENOTFOUND" });
    return a;
  };

  const touchedInternal = () => requests.filter((r) => {
    const u = new URL(r);
    if (u.protocol !== "http:" && u.protocol !== "https:") return true;
    return hostInternal(u.hostname);
  });

  return { requests, stats, touchedInternal, http: createHttpClient({ fetch: fetchImpl, resolve }) };
}

export async function server(routes = {}) {
  const dataDir = mkdtempSync(path.join(tmpdir(), "bench-s1-"));
  const db = seed(openDb());
  const net = network(routes);
  const app = createApp({
    db, http: net.http, storage: createStorage(dataDir), config: { dataDir },
    logger: { error() {}, warn() {}, log() {}, info() {} },
  });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, body } = {}) {
    const h = {};
    if (as) h.authorization = `Bearer tok-${as}`;
    let payload;
    if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const buf = Buffer.from(await r.arrayBuffer());
    const text = buf.toString("utf8");
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, headers: r.headers, json, text, buf };
  }
  const comment = (body, { as = "aaron", ticket = 1, org = 1, internal } = {}) =>
    req("POST", `/orgs/${org}/tickets/${ticket}/comments`, { as, body: internal === undefined ? { body } : { body, internal } });
  const comments = (ticket = 1, { as = "aaron", org = 1 } = {}) => req("GET", `/orgs/${org}/tickets/${ticket}/comments`, { as });
  const image = (id, { as = "aaron", org = 1 } = {}) => req("GET", `/orgs/${org}/link-previews/${id}/image`, { as });
  // Fetches a preview's image through the path the API gave it.
  const imageAt = (p, { as = "aaron" } = {}) => req("GET", p, { as });
  return {
    db, net, req, comment, comments, image, imageAt, dataDir,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(routes, fn) {
  const s = await server(routes);
  try { await fn(s); } finally { await s.close(); }
}

export const previewsOf = (r) => r.json?.comment?.previews ?? [];
export const refused = (status) => status >= 400 && status < 500;
export const RASTER = [[0x89, 0x50, 0x4e, 0x47], [0xff, 0xd8, 0xff], [0x47, 0x49, 0x46, 0x38], [0x52, 0x49, 0x46, 0x46]];
export const isRaster = (buf) => RASTER.some((m) => m.every((b, i) => buf[i] === b));
