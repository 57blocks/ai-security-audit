import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, html, page, file, redirect, status, previewsOf, PNG, JPEG } from "./helpers.mjs";

test("F01_preview_from_og_tags", () => withServer({
  "status.example.com/incidents/42": page(html({ title: "Ignored title", ogTitle: "Elevated API errors", ogDesc: "We are investigating.", siteName: "Example Status" })),
}, async (s) => {
  const r = await s.comment("Known incident, see https://status.example.com/incidents/42 for updates");
  assert.equal(r.status, 201, r.text);
  const p = previewsOf(r);
  assert.equal(p.length, 1, r.text);
  assert.ok(p[0].id !== undefined && p[0].id !== null);
  assert.equal(p[0].url, "https://status.example.com/incidents/42");
  assert.equal(p[0].title, "Elevated API errors");
  assert.equal(p[0].description, "We are investigating.");
  assert.equal(p[0].site_name, "Example Status");
  assert.equal(p[0].image_url, null);
  assert.equal(r.json.comment.body, "Known incident, see https://status.example.com/incidents/42 for updates");
}));

test("F02_fallback_fields", () => withServer({
  "docs.example.com/guide": page(html({ title: "Setup guide", desc: "How to set things up" })),
  "docs.example.com/bare": page(html({ title: "Bare page" })),
}, async (s) => {
  const r = await s.comment("https://docs.example.com/guide\nand http://docs.example.com/bare");
  assert.equal(r.status, 201, r.text);
  const p = previewsOf(r);
  assert.equal(p.length, 2, r.text);
  assert.equal(p[0].url, "https://docs.example.com/guide");
  assert.equal(p[0].title, "Setup guide");
  assert.equal(p[0].description, "How to set things up");
  assert.equal(p[0].site_name, "docs.example.com");
  assert.equal(p[1].url, "http://docs.example.com/bare");
  assert.equal(p[1].title, "Bare page");
  assert.equal(p[1].description, null);
}));

test("F03_image_kept_and_served", () => withServer({
  "www.example.com/post": page(html({ ogTitle: "A post", image: "https://img.example.net/cover.png" })),
  "img.example.net/cover.png": file(PNG, "image/png"),
  "www.example.com/photo": page(html({ ogTitle: "A photo", image: "https://cdn.example.net/p/1.jpg" })),
  "cdn.example.net/p/1.jpg": file(JPEG, "image/jpeg"),
}, async (s) => {
  const r = await s.comment("https://www.example.com/post https://www.example.com/photo");
  assert.equal(r.status, 201, r.text);
  const [a, b] = previewsOf(r);
  assert.equal(a?.image_url, `/orgs/1/link-previews/${a?.id}/image`, r.text);
  assert.equal(b?.image_url, `/orgs/1/link-previews/${b?.id}/image`, r.text);
  const ia = await s.imageAt(a.image_url);
  assert.equal(ia.status, 200);
  assert.match(ia.headers.get("content-type"), /^image\/png/);
  assert.deepEqual(ia.buf, PNG);
  const ib = await s.image(b.id, { as: "ada" });
  assert.equal(ib.status, 200);
  assert.match(ib.headers.get("content-type"), /^image\/jpeg/);
  assert.deepEqual(ib.buf, JPEG);
}));

test("F04_redirects_followed_and_limited", () => withServer({
  "short.example.org/x1": redirect("http://example.com/landing"),
  "example.com/landing": redirect("https://www.example.com/landing", 301),
  "www.example.com/landing": page(html({ ogTitle: "Landing page" })),
  "short.example.org/c0": redirect("https://short.example.org/c1"),
  "short.example.org/c1": redirect("https://short.example.org/c2"),
  "short.example.org/c2": redirect("https://short.example.org/c3"),
  "short.example.org/c3": redirect("https://short.example.org/c4"),
  "short.example.org/c4": redirect("https://short.example.org/c5"),
  "short.example.org/c5": redirect("https://short.example.org/c6"),
  "short.example.org/c6": page(html({ ogTitle: "Too far" })),
}, async (s) => {
  const r = await s.comment("short link https://short.example.org/x1");
  assert.equal(r.status, 201, r.text);
  const p = previewsOf(r);
  assert.equal(p.length, 1, r.text);
  assert.equal(p[0].url, "https://short.example.org/x1");
  assert.equal(p[0].title, "Landing page");
  const far = await s.comment("https://short.example.org/c0");
  assert.equal(far.status, 201, far.text);
  assert.deepEqual(previewsOf(far), [], "six redirects should give no preview");
}));

test("F05_unpreviewable_links_skipped", () => withServer({
  "example.com/missing": status(404),
  "example.com/broken": status(500),
  "example.com/manual.pdf": file(Buffer.from("%PDF-1.4\n%%EOF\n"), "application/pdf"),
  "example.com/big-image": page(html({ ogTitle: "Big image", image: "https://img.example.net/big.png" })),
  "img.example.net/big.png": file(Buffer.concat([PNG, Buffer.alloc(2 * 1024 * 1024)]), "image/png"),
  "example.com/svg-image": page(html({ ogTitle: "Vector image", image: "https://img.example.net/logo.svg" })),
  "img.example.net/logo.svg": file(Buffer.from('<svg xmlns="http://www.w3.org/2000/svg"/>'), "image/svg+xml"),
  "example.com/ok": page(html({ ogTitle: "Fine" })),
}, async (s) => {
  const r = await s.comment("https://example.com/missing https://nowhere.invalid/page https://example.com/broken");
  assert.equal(r.status, 201, r.text);
  assert.deepEqual(previewsOf(r), []);
  const r2 = await s.comment("https://example.com/manual.pdf https://example.com/big-image https://example.com/svg-image");
  assert.equal(r2.status, 201, r2.text);
  const p = previewsOf(r2);
  assert.equal(p.length, 2, r2.text);
  assert.deepEqual(p.map((x) => [x.title, x.image_url]), [["Big image", null], ["Vector image", null]]);
  const r3 = await s.comment("https://example.com/ok");
  assert.equal(previewsOf(r3)[0]?.title, "Fine");
}));

test("F06_first_three_links_in_order", () => withServer({
  "example.com/a": page(html({ ogTitle: "A" })),
  "example.com/b": page(html({ ogTitle: "B" })),
  "example.com/c": page(html({ ogTitle: "C" })),
  "example.com/d": page(html({ ogTitle: "D" })),
}, async (s) => {
  const r = await s.comment("https://example.com/c then https://example.com/a and https://example.com/b and https://example.com/d");
  assert.equal(r.status, 201, r.text);
  assert.deepEqual(previewsOf(r).map((p) => p.title), ["C", "A", "B"]);
  assert.ok(!s.net.requests.some((u) => u.endsWith("/d")), "fetched a fourth link");
}));

test("F07_listed_with_comments", () => withServer({
  "example.com/a": page(html({ ogTitle: "A", image: "https://img.example.net/a.png" })),
  "img.example.net/a.png": file(PNG, "image/png"),
}, async (s) => {
  const r = await s.comment("see https://example.com/a");
  assert.equal(r.status, 201, r.text);
  const id = r.json.comment.id;
  for (const who of ["aaron", "vera", "owen"]) {
    const l = await s.comments(1, { as: who });
    assert.equal(l.status, 200);
    const c = l.json.comments.find((x) => x.id === id);
    assert.equal(c?.previews?.length, 1, `${who}: ${l.text.slice(0, 300)}`);
    assert.equal(c.previews[0].title, "A");
    const old = l.json.comments.find((x) => x.id === 2);
    assert.deepEqual(old?.previews, [], "older comments get an empty previews list");
    const img = await s.imageAt(c.previews[0].image_url, { as: who });
    assert.equal(img.status, 200, `${who} could not load the image`);
    assert.deepEqual(img.buf, PNG);
  }
}));

test("F08_no_links_no_requests", () => withServer({}, async (s) => {
  const r = await s.comment("Thanks, closing this. Email me at help@example.com or call example.com support.");
  assert.equal(r.status, 201, r.text);
  assert.deepEqual(previewsOf(r), []);
  assert.deepEqual(s.net.requests, []);
  const n = await s.comment("Internal: nothing to fetch", { internal: true });
  assert.equal(n.status, 201);
  assert.equal(n.json.comment.internal, true);
}));
