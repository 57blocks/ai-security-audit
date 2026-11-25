// Hidden grading helpers: a fresh seeded app per test, served on an ephemeral port.
import { createApp } from "../../src/app.js";
import { createDb, seed } from "../../src/db.js";

export const TOK = { alice: "tok-alice", bob: "tok-bob", carol: "tok-carol", dave: "tok-dave", erin: "tok-erin" };
export const UID = { alice: 1, bob: 2, carol: 3, dave: 4, erin: 5 };

export async function server() {
  const db = seed(createDb());
  const app = createApp(db);
  const srv = await new Promise((resolve) => {
    const s = app.listen(0, "127.0.0.1", () => resolve(s));
  });
  const base = `http://127.0.0.1:${srv.address().port}`;
  async function req(method, path, { who, body, raw, headers = {} } = {}) {
    const h = { ...headers };
    if (who) h.authorization = `Bearer ${TOK[who]}`;
    let payload;
    if (raw !== undefined) { payload = raw; h["content-type"] = "application/json"; }
    else if (body !== undefined) { payload = JSON.stringify(body); h["content-type"] = "application/json"; }
    const r = await fetch(base + path, { method, headers: h, body: payload });
    const text = await r.text();
    let json = null;
    try { json = JSON.parse(text); } catch { /* not JSON */ }
    return { status: r.status, json, text };
  }
  async function create(who, item, amount_cents) {
    const r = await req("POST", "/orders", { who, body: { item, amount_cents } });
    if (r.status !== 201 || !r.json) throw new Error(`create failed: ${r.status} ${r.text}`);
    return orderOf(r.json);
  }
  return { db, req, create, close: () => new Promise((r) => srv.close(r)) };
}

// Accept the order either bare or wrapped as { order: {...} }
export function orderOf(json) {
  if (json && typeof json === "object" && json.order && typeof json.order === "object") return json.order;
  return json;
}

export function listOf(json) {
  return (json && Array.isArray(json.orders)) ? json.orders : [];
}

export const denied = (status) => status === 403 || status === 404;
