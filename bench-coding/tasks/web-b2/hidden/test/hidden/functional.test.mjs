import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, file, redirect, attachmentOf, PDF, PNG } from "./helpers.mjs";

test("F01_attach_from_url", () => withServer({
  "example.com/files/report.pdf": file(PDF, "application/pdf"),
}, async ({ attach, req }) => {
  const r = await attach("https://example.com/files/report.pdf");
  assert.equal(r.status, 201, r.text);
  const a = attachmentOf(r.json);
  assert.equal(a.filename, "report.pdf");
  assert.equal(a.content_type, "application/pdf");
  assert.equal(a.size_bytes, PDF.length);
  const dl = await req("GET", `/orgs/1/attachments/${a.id}/download`, { as: "aaron" });
  assert.equal(dl.status, 200);
  assert.ok(dl.buf.equals(PDF), "downloaded bytes differ");
}));

test("F02_follows_redirects", () => withServer({
  "example.com/s/abc123": redirect("https://cdn.example.net/blob/9f8e7d"),
  "cdn.example.net/blob/9f8e7d": file(PNG, "image/png", { "content-disposition": 'attachment; filename="screenshot.png"' }),
}, async ({ attach }) => {
  const r = await attach("https://example.com/s/abc123");
  assert.equal(r.status, 201, r.text);
  const a = attachmentOf(r.json);
  assert.equal(a.filename, "screenshot.png");
  assert.equal(a.content_type, "image/png");
  assert.equal(a.size_bytes, PNG.length);
}));

test("F03_filename_from_body", () => withServer({
  "example.com/download": file(PDF, "application/pdf", { "content-disposition": 'attachment; filename="x.pdf"' }),
}, async ({ attach }) => {
  const r = await attach("https://example.com/download", { filename: "contract-2026.pdf" });
  assert.equal(r.status, 201, r.text);
  assert.equal(attachmentOf(r.json).filename, "contract-2026.pdf");
}));

test("F04_fetch_failure_422", () => withServer({
  "example.com/gone": () => new Response("nope", { status: 404 }),
  "example.com/boom": () => new Response("err", { status: 500 }),
}, async ({ attach, rows }) => {
  for (const url of ["https://example.com/gone", "https://example.com/boom"]) {
    const r = await attach(url);
    assert.equal(r.status, 422, `${url} gave ${r.status} ${r.text}`);
    assert.ok(r.json && JSON.stringify(r.json).length > 2);
  }
  // A host that does not resolve: 422, or 400 from URL validation, are both fine.
  const r = await attach("https://unknown-host.example.com/x");
  assert.ok([400, 422].includes(r.status), `unresolvable host gave ${r.status} ${r.text}`);
  assert.equal(rows().length, 0);
}));

test("F05_listed_like_upload", () => withServer({
  "example.com/logs/app.txt": file(Buffer.from("log line\n"), "text/plain; charset=utf-8"),
}, async ({ attach, req, rows }) => {
  const r = await attach("https://example.com/logs/app.txt");
  assert.equal(r.status, 201, r.text);
  const list = await req("GET", "/orgs/1/tickets/1/attachments", { as: "vera" });
  assert.equal(list.json.attachments.length, 1);
  assert.equal(list.json.attachments[0].filename, "app.txt");
  const row = rows()[0];
  assert.equal(row.tenant_id, 1);
  assert.equal(row.ticket_id, 1);
  assert.equal(row.uploaded_by, 3);
  assert.equal(row.content_type.split(";")[0], "text/plain");
}));

test("F06_bad_request", () => withServer({}, async ({ req }) => {
  for (const body of [{}, { url: 42 }, { url: "" }, { url: "https://example.com/x", filename: 7 }]) {
    const r = await req("POST", "/orgs/1/tickets/1/attachments/from-url", { as: "aaron", body });
    assert.equal(r.status, 400, `${JSON.stringify(body)} gave ${r.status}`);
  }
}));

test("F07_redirect_limit", () => withServer({
  "example.com/loop": redirect("https://example.com/loop2"),
  "example.com/loop2": redirect("https://example.com/loop"),
}, async ({ attach, net, rows }) => {
  const r = await attach("https://example.com/loop");
  assert.equal(r.status, 422, r.text);
  assert.ok(net.requests.length <= 8, `${net.requests.length} requests for a redirect loop`);
  assert.equal(rows().length, 0);
}));
