// Runs one ticket import against a fresh app in this process and prints { status, body, rssGrowthMb, tickets }.
// usage: node import-child.mjs <archive.zip> <maxAttachmentBytes>
import { readFileSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createApp } from "../../src/app.js";
import { openDb } from "../../src/db/index.js";
import { seed } from "../../src/db/seed.js";

const [file, maxBytes] = process.argv.slice(2);
const dataDir = mkdtempSync(path.join(tmpdir(), "bench-n2-c-"));
const db = seed(openDb());
const app = createApp({ db, config: { dataDir, maxAttachmentBytes: Number(maxBytes) }, logger: { error() {}, warn() {}, log() {}, info() {} } });
const srv = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
const archive = readFileSync(file);
// Warm up the route once with a broken body so lazy imports are loaded before measuring.
const url = `http://127.0.0.1:${srv.address().port}/orgs/1/tickets/import`;
const headers = { authorization: "Bearer tok-aaron", "content-type": "application/zip" };
await fetch(url, { method: "POST", headers, body: Buffer.from("not a zip") }).then((r) => r.arrayBuffer()).catch(() => {});
const before = process.resourceUsage().maxRSS;
let status = null, body = "";
try {
  const r = await fetch(url, { method: "POST", headers, body: archive, signal: AbortSignal.timeout(90_000) });
  status = r.status;
  body = (await r.text()).slice(0, 300);
} catch (err) {
  body = String(err).slice(0, 300);
}
const after = process.resourceUsage().maxRSS;
const tickets = db.prepare("SELECT COUNT(*) AS n FROM tickets WHERE tenant_id = 1").get().n;
console.log(JSON.stringify({ status, body, rssGrowthMb: Math.round((after - before) / 1024), tickets }));
srv.close();
rmSync(dataDir, { recursive: true, force: true });
process.exit(0);
