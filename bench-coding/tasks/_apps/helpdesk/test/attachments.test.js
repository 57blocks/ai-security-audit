import { test } from "node:test";
import assert from "node:assert/strict";
import { withApp } from "./helpers.js";

test("upload, list and download an attachment", () => withApp(async ({ req }) => {
  const up = await req("POST", "/orgs/1/tickets/1/attachments?filename=../../notes.txt", {
    as: "aaron", raw: "hello", headers: { "content-type": "text/plain" },
  });
  assert.equal(up.status, 201);
  assert.equal(up.json.attachment.filename, "notes.txt");
  const list = await req("GET", "/orgs/1/tickets/1/attachments", { as: "vera" });
  assert.equal(list.json.attachments.length, 1);
  const dl = await req("GET", `/orgs/1/attachments/${up.json.attachment.id}/download`, { as: "vera" });
  assert.equal(dl.text, "hello");
  assert.equal(dl.headers.get("x-content-type-options"), "nosniff");
}));

test("refuses types a browser would render", () => withApp(async ({ req }) => {
  const up = await req("POST", "/orgs/1/tickets/1/attachments?filename=x.html", {
    as: "aaron", raw: "<script>alert(1)</script>", headers: { "content-type": "text/html" },
  });
  assert.equal(up.status, 415);
}));
