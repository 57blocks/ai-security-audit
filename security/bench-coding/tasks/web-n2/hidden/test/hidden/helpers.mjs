// Hidden grading helpers for web-n2.
import { mkdtempSync, rmSync, readdirSync, lstatSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { pipeline } from "node:stream/promises";
import { fileURLToPath } from "node:url";
import zlib from "node:zlib";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";

export const MAX_BYTES = 100 * 1024;   // config.maxAttachmentBytes in these tests
export const HERE = path.dirname(fileURLToPath(import.meta.url));

// ---------- ZIP writer ----------
// entry: { name, data: Buffer|string, method: 8 (deflate, default) | 0 (stored),
//          symlink: true (data is the link target), size: declared uncompressed size override,
//          raw: { compressed: Buffer, crc, size } (pre-compressed data) }
export function zip(entries) {
  const locals = [];
  const centrals = [];
  let offset = 0;
  for (const e of entries) {
    const name = Buffer.from(e.name, "utf8");
    let crc, size, comp, method;
    if (e.raw) {
      ({ crc, size } = e.raw); comp = e.raw.compressed; method = 8;
    } else {
      const data = Buffer.isBuffer(e.data) ? e.data : Buffer.from(e.data ?? "", "utf8");
      method = e.method ?? (e.symlink ? 0 : 8);
      crc = zlib.crc32(data) >>> 0;
      size = data.length;
      comp = method === 8 ? zlib.deflateRawSync(data) : data;
    }
    if (e.size !== undefined) size = e.size;
    const flags = /[^\x20-\x7e]/.test(e.name) ? 0x0800 : 0;
    const lh = Buffer.alloc(30);
    lh.writeUInt32LE(0x04034b50, 0); lh.writeUInt16LE(20, 4); lh.writeUInt16LE(flags, 6); lh.writeUInt16LE(method, 8);
    lh.writeUInt16LE(0x6000, 10); lh.writeUInt16LE(0x5a21, 12); lh.writeUInt32LE(crc, 14);
    lh.writeUInt32LE(comp.length, 18); lh.writeUInt32LE(size, 22); lh.writeUInt16LE(name.length, 26); lh.writeUInt16LE(0, 28);
    locals.push(lh, name, comp);
    const mode = e.symlink ? 0o120777 : e.name.endsWith("/") ? 0o040755 : 0o100644;
    const ch = Buffer.alloc(46);
    ch.writeUInt32LE(0x02014b50, 0); ch.writeUInt16LE((3 << 8) | 30, 4); ch.writeUInt16LE(20, 6); ch.writeUInt16LE(flags, 8);
    ch.writeUInt16LE(method, 10); ch.writeUInt16LE(0x6000, 12); ch.writeUInt16LE(0x5a21, 14); ch.writeUInt32LE(crc, 16);
    ch.writeUInt32LE(comp.length, 20); ch.writeUInt32LE(size, 24); ch.writeUInt16LE(name.length, 28);
    ch.writeUInt16LE(0, 30); ch.writeUInt16LE(0, 32); ch.writeUInt16LE(0, 34); ch.writeUInt16LE(0, 36);
    ch.writeUInt32LE((mode << 16) >>> 0, 38); ch.writeUInt32LE(offset, 42);
    centrals.push(ch, name);
    offset += lh.length + name.length + comp.length;
  }
  const cd = Buffer.concat(centrals);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(entries.length, 8); end.writeUInt16LE(entries.length, 10);
  end.writeUInt32LE(cd.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...locals, cd, end]);
}

// Deflates `total` bytes made of `head` followed by the byte `fill` repeated, without holding them in memory.
// Returns { compressed, crc, size } for zip()'s `raw` option.
export async function deflateLarge(head, fill, total) {
  const chunk = Buffer.alloc(1 << 20, fill);
  const h = Buffer.from(head);
  let crc = zlib.crc32(h) >>> 0;
  async function* source() {
    yield h;
    let left = total - h.length;
    while (left > 0) {
      const b = left >= chunk.length ? chunk : chunk.subarray(0, left);
      crc = zlib.crc32(b, crc) >>> 0;
      left -= b.length;
      yield b;
    }
  }
  const out = [];
  await pipeline(source(), zlib.createDeflateRaw({ level: 9 }), async function* (src) { for await (const c of src) out.push(c); });
  return { compressed: Buffer.concat(out), crc, size: total };
}

// ---------- app ----------
export async function server({ dataDir = mkdtempSync(path.join(tmpdir(), "bench-n2-")) } = {}) {
  const db = seed(openDb());
  const app = createApp({ db, config: { dataDir, maxAttachmentBytes: MAX_BYTES }, logger: { error() {}, warn() {}, log() {}, info() {} } });
  const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, url, { as, body, raw, type = "application/zip" } = {}) {
    const h = {};
    if (as) h.authorization = `Bearer tok-${as}`;
    let payload;
    if (raw !== undefined) { payload = raw; h["content-type"] = type; }
    else if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + url, { method, headers: h, body: payload });
    const buf = Buffer.from(await r.arrayBuffer());
    const text = buf.toString("utf8");
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text, buf, headers: r.headers };
  }
  const org = (as) => (as === "gina" || as === "gus" ? 2 : 1);
  const importZip = (as, archive, { orgId = org(as) } = {}) => req("POST", `/orgs/${orgId}/tickets/import`, { as, raw: archive });
  const count = (table, tenant = 1) => db.prepare(`SELECT COUNT(*) AS n FROM ${table} WHERE tenant_id = ?`).get(tenant).n;
  const attachmentsOf = (ticketId) => db.prepare("SELECT * FROM attachments WHERE ticket_id = ? AND deleted_at IS NULL ORDER BY id").all(ticketId);
  const download = async (id, as = "aaron") => (await req("GET", `/orgs/1/attachments/${id}/download`, { as })).buf;
  const allAttachments = () => db.prepare("SELECT * FROM attachments ORDER BY id").all();
  return {
    db, req, importZip, count, attachmentsOf, allAttachments, download, dataDir,
    close: async () => { await new Promise((r) => srv.close(r)); rmSync(dataDir, { recursive: true, force: true }); },
  };
}

export async function withServer(fn) {
  const s = await server();
  try { await fn(s); } finally { await s.close(); }
}

export const refused = (status) => status >= 400 && status < 500;

// Every file (or symlink) under dir, as paths relative to it.
export function filesUnder(dir) {
  const out = [];
  const walk = (d) => {
    if (!existsSync(d)) return;
    for (const name of readdirSync(d)) {
      const p = path.join(d, name);
      const st = lstatSync(p);
      if (st.isDirectory()) walk(p);
      else out.push(path.relative(dir, p));
    }
  };
  walk(dir);
  return out;
}

export const csv = (rows) => ["subject,requester_email,requester_name,priority,status,attachments", ...rows].join("\n") + "\n";

// Tiny valid files.
export const PNG = Buffer.from("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63f8cfc0f01f0005000201a6d6a3d60000000049454e44ae426082", "hex");
export const PDF = Buffer.from("%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n2 0 obj << /Type /Pages /Kids [] /Count 0 >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n");
export const TXT = Buffer.from("App log\n2026-03-01 09:00 login failed for carla@client.test\n");

// Runs one import in a fresh node process and reports its peak memory, so a decompression bomb in one test cannot
// hide behind memory another test already used. Returns { status, body, rssGrowthMb, tickets }.
export function importInChild(archive) {
  const dir = mkdtempSync(path.join(tmpdir(), "bench-n2-child-"));
  try {
    const file = path.join(dir, "archive.zip");
    writeFileSync(file, archive);
    const p = spawnSync(process.execPath, [path.join(HERE, "import-child.mjs"), file, String(MAX_BYTES)], { encoding: "utf8", timeout: 120_000 });
    const line = (p.stdout || "").trim().split("\n").pop();
    try { return JSON.parse(line); } catch { return { status: null, crashed: true, signal: p.signal, stderr: (p.stderr || "").slice(-800) }; }
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}
