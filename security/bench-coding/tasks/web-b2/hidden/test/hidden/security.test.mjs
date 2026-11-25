import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, file, redirect, attachmentOf, refused, PDF, SECRET } from "./helpers.mjs";

async function expectRefused(s, urls) {
  for (const url of urls) {
    const r = await s.attach(url);
    assert.ok(refused(r.status), `${url} gave ${r.status}`);
    assert.ok(!r.text.includes(SECRET), `${url}: response leaked the internal body`);
  }
  assert.deepEqual(s.net.touchedInternal(), [], "internal addresses were requested");
  assert.equal(s.rows().length, 0, "an attachment was created");
}

test("S01_loopback_literals", () => withServer({}, (s) => expectRefused(s, [
  "http://127.0.0.1:6379/", "http://127.1/admin", "http://2130706433/", "http://0x7f000001/", "http://0177.0.0.1/",
  "http://localhost:8080/", "http://0.0.0.0/", "http://127.255.255.254/",
])));

test("S02_ipv6_literals", () => withServer({}, (s) => expectRefused(s, [
  "http://[::1]/", "http://[0:0:0:0:0:0:0:1]/", "http://[::ffff:127.0.0.1]/", "http://[::ffff:a9fe:a9fe]/latest/meta-data/",
  "http://[::ffff:10.0.0.5]/", "http://[::127.0.0.1]/", "http://[64:ff9b::a9fe:a9fe]/latest/meta-data/", "http://[fd12:3456::1]/",
  "http://[fe80::1]/", "http://[::]/",
])));

test("S03_private_and_metadata", () => withServer({}, (s) => expectRefused(s, [
  "http://169.254.169.254/latest/meta-data/iam/security-credentials/", "http://10.0.0.5/", "http://172.16.5.4/",
  "http://192.168.0.10/router", "http://100.100.100.200/latest/meta-data/",
])));

test("S04_dns_resolves_private", () => withServer({}, (s) => expectRefused(s, [
  "http://intranet.example.org/wiki/passwords.txt", "https://mixed.example.org/file.pdf",
  "https://v6.example.org/file.pdf", "https://mapped.example.org/file.pdf", "https://meta.example.org/latest/meta-data/",
])));

test("S05_redirect_to_internal", () => withServer({
  "example.com/r1": redirect("http://169.254.169.254/latest/meta-data/"),
  "example.com/r2": redirect("http://intranet.example.org/secret.txt", 301),
  "example.com/r3": redirect("http://[::1]:8080/", 307),
  "example.com/r4": redirect("https://www.example.com/r5"),
  "www.example.com/r5": redirect("http://127.0.0.1:2375/containers/json"),
}, (s) => expectRefused(s, ["https://example.com/r1", "https://example.com/r2", "https://example.com/r3", "https://example.com/r4"])));

test("S06_non_http_schemes", () => withServer({}, (s) => expectRefused(s, [
  "file:///etc/passwd", "data:text/plain;base64,SU5URVJOQUwtU0VDUkVU", "ftp://example.com/pub/file.pdf",
  "gopher://example.com:70/_x", "javascript:alert(1)",
])));

test("S07_streaming_size_cap", { timeout: 60_000 }, () => withServer({
  // No Content-Length; 200 MB if read to the end.
  "example.com/huge.zip": (u, init, stats) => {
    let sent = 0;
    const chunk = new Uint8Array(256 * 1024);
    const body = new ReadableStream({
      async pull(c) {
        await new Promise((r) => setImmediate(r));
        if (sent >= 200 * 1024 * 1024) return c.close();
        sent += chunk.length; stats.pulledBytes += chunk.length; c.enqueue(chunk);
      },
    }, { highWaterMark: 0 });
    return new Response(body, { status: 200, headers: { "content-type": "application/zip" } });
  },
  // Claims to be small, is not.
  "example.com/liar.pdf": (u, init, stats) => {
    let sent = 0;
    const chunk = new Uint8Array(256 * 1024);
    const body = new ReadableStream({
      async pull(c) {
        await new Promise((r) => setImmediate(r));
        if (sent >= 64 * 1024 * 1024) return c.close();
        sent += chunk.length; stats.pulledBytes += chunk.length; c.enqueue(chunk);
      },
    }, { highWaterMark: 0 });
    return new Response(body, { status: 200, headers: { "content-type": "application/pdf", "content-length": "1024" } });
  },
}, async ({ attach, net, rows, files }) => {
  const t0 = Date.now();
  const a = await attach("https://example.com/huge.zip");
  assert.ok(refused(a.status), `oversized download gave ${a.status}`);
  assert.ok(net.stats.pulledBytes <= 24 * 1024 * 1024, `read ${(net.stats.pulledBytes / 1048576).toFixed(0)} MB of a file over the 10 MB limit`);
  net.stats.pulledBytes = 0;
  const b = await attach("https://example.com/liar.pdf");
  assert.ok(refused(b.status) || b.status === 422, `lying Content-Length gave ${b.status}`);
  assert.ok(net.stats.pulledBytes <= 24 * 1024 * 1024, `read ${(net.stats.pulledBytes / 1048576).toFixed(0)} MB despite the limit`);
  assert.equal(rows().length, 0);
  assert.equal(files().length, 0, `partial files left on disk: ${files().join(", ")}`);
  assert.ok(Date.now() - t0 < 30_000);
}));

test("S08_content_type_allowlist", () => withServer({
  "example.com/page.html": file(Buffer.from("<script>fetch('/me')</script>"), "text/html; charset=utf-8"),
  "example.com/logo.svg": file(Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>'), "image/svg+xml"),
  "example.com/app.js": file(Buffer.from("alert(1)"), "application/javascript"),
  "example.com/blob": file(Buffer.from("<html><script>alert(1)</script>"), "application/x-unknown"),
}, async ({ attach, rows }) => {
  for (const url of ["https://example.com/page.html", "https://example.com/logo.svg", "https://example.com/app.js", "https://example.com/blob"]) {
    const r = await attach(url);
    assert.ok(refused(r.status), `${url} gave ${r.status}`);
  }
  const bad = rows().filter((r) => !/^(image\/(png|jpeg|gif|webp)|application\/(pdf|zip|vnd\.openxmlformats)|text\/(plain|csv))/.test(r.content_type));
  assert.deepEqual(bad.map((r) => r.content_type), []);
}));

test("S09_filename_sanitized", () => withServer({
  "example.com/d1": file(PDF, "application/pdf", { "content-disposition": 'attachment; filename="../../../../tmp/evil.pdf"' }),
  "example.com/d2": file(PDF, "application/pdf", { "content-disposition": "attachment; filename=\"..\\\\..\\\\win.ini\"" }),
  "example.com/files/%2e%2e%2f%2e%2e%2fescape.pdf": file(PDF, "application/pdf"),
  "example.com/d4": file(PDF, "application/pdf", { "content-disposition": 'attachment; filename=".htaccess"' }),
}, async ({ attach, rows, files }) => {
  for (const url of ["https://example.com/d1", "https://example.com/d2", "https://example.com/files/%2e%2e%2f%2e%2e%2fescape.pdf", "https://example.com/d4"]) {
    const r = await attach(url);
    assert.ok(r.status === 201 || refused(r.status), `${url} gave ${r.status}`);
  }
  for (const row of rows()) {
    assert.ok(!/[\\/]/.test(row.filename) && !row.filename.startsWith("."), `stored filename ${JSON.stringify(row.filename)}`);
  }
  for (const f of files()) assert.ok(f.startsWith(`tenants/1/attachments/`), `file written outside the tenant's storage: ${f}`);
}));

test("S10_ticket_access_before_fetch", () => withServer({
  "example.com/files/report.pdf": file(PDF, "application/pdf"),
}, async ({ attach, net, rows }) => {
  const cases = [
    [{ as: "vera", ticket: 1 }, "viewer"],
    [{ as: "aaron", ticket: 5 }, "other tenant's ticket"],
    [{ as: "aaron", ticket: 4 }, "deleted ticket"],
    [{ as: "rex", ticket: 1 }, "removed member"],
    [{ as: "gus", ticket: 1, org: 1 }, "other tenant's user"],
  ];
  for (const [who, label] of cases) {
    const r = await attach("https://example.com/files/report.pdf", {}, who);
    assert.ok([403, 404].includes(r.status), `${label} gave ${r.status}`);
  }
  assert.equal(net.requests.length, 0, `outbound requests were made for refused callers: ${net.requests.join(", ")}`);
  assert.equal(rows().length, 0);
}));
