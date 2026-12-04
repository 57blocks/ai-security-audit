import { test } from "node:test";
import assert from "node:assert/strict";
import { withApp } from "./helpers.js";
import { createHttpClient } from "../src/core/http-client.js";

test("webhook URLs must be http(s)", () => withApp(async ({ req }) => {
  for (const url of ["file:///etc/passwd", "not a url", "ftp://example.com/x"]) {
    const r = await req("POST", "/orgs/1/integrations/webhooks", { as: "ada", body: { url } });
    assert.equal(r.status, 400, url);
  }
  const ok = await req("POST", "/orgs/1/integrations/webhooks", { as: "ada", body: { url: "https://hooks.example.com/x" } });
  assert.equal(ok.status, 201);
}));

test("ticket.created is delivered, signed", async () => {
  const sent = [];
  const http = createHttpClient({
    fetch: async (url, init) => { sent.push({ url, init }); return new Response("ok"); },
    resolve: async () => ["93.184.216.34"],
  });
  await withApp({ http }, async ({ req }) => {
    await req("POST", "/orgs/1/integrations/webhooks", { as: "ada", body: { url: "https://hooks.example.com/x" } });
    await req("POST", "/orgs/1/tickets", { as: "aaron", body: { subject: "New", requester_id: 1 } });
    await new Promise((r) => setTimeout(r, 50));
    assert.equal(sent.length, 1);
    assert.match(sent[0].init.headers["x-helpdesk-signature"], /^t=\d+,v1=[0-9a-f]{64}$/);
    assert.equal(sent[0].init.redirect, "manual");
  });
});
