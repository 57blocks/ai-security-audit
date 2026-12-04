import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, APP_URL } from "./helpers.mjs";

test("F01_set_handle_and_lookup", () => withServer(async ({ setHandle, help, req }) => {
  const r = await setHandle("owen", 1, "acme-help");
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(r.json.org, { id: 1, name: "Acme Support", handle: "acme-help" });
  const h = await help("acme-help");
  assert.equal(h.status, 200, h.text);
  assert.deepEqual(h.json.org, { name: "Acme Support", handle: "acme-help" });
  assert.equal((await help("acme")).status, 404);
  assert.equal((await help("nope-nope")).status, 404);
  const me = await req("GET", "/me", { as: "owen" });
  assert.equal(me.json.orgs.find((o) => o.id === 1).slug, "acme-help");
  assert.equal((await help("globex")).json.org.name, "Globex");
}));

test("F02_case_insensitive", () => withServer(async ({ setHandle, help }) => {
  const r = await setHandle("ada", 1, "Acme-Desk");
  assert.equal(r.status, 200, r.text);
  assert.equal(r.json.org.handle, "acme-desk");
  assert.equal((await help("ACME-DESK")).json?.org?.name, "Acme Support");
  assert.equal((await help("Acme-Desk")).status, 200);
  assert.equal((await setHandle("gina", 2, "ACME-DESK")).status, 409);
  assert.equal((await setHandle("gina", 2, "Acme")).status, 200, "Acme's old handle is free again");
}));

test("F03_unicode_handles", () => withServer(async ({ setHandle, help }) => {
  const a = await setHandle("owen", 1, "café-berlin");
  assert.equal(a.status, 200, a.text);
  assert.equal(a.json.org.handle, "café-berlin");
  assert.equal((await help("café-berlin")).json?.org?.name, "Acme Support");
  const g = await setHandle("gina", 2, "東京-support");
  assert.equal(g.status, 200, g.text);
  assert.equal((await help("東京-support")).json?.org?.name, "Globex");
  assert.equal((await setHandle("gina", 2, "CAFÉ-BERLIN")).status, 409);
  assert.equal((await setHandle("gina", 2, "Ünïcödé-42")).json?.org?.handle, "ünïcödé-42");
}));

test("F04_invalid_handles_400", () => withServer(async ({ setHandle, slug }) => {
  for (const h of ["ab", "a".repeat(31), "acme help", "-acme", "acme-", "acme_help", "acme.help", "acme/help", "", "acme!", "<b>acme</b>"]) {
    assert.equal((await setHandle("owen", 1, h)).status, 400, JSON.stringify(h));
  }
  assert.equal((await setHandle("owen", 1, 12345)).status, 400);
  assert.equal(slug(1), "acme");
  assert.equal((await setHandle("owen", 1, "a".repeat(30))).status, 200);
  assert.equal((await setHandle("owen", 1, "a-1")).status, 200);
}));

test("F05_taken_and_reserved_409", () => withServer(async ({ setHandle, slug }) => {
  assert.equal((await setHandle("gina", 2, "acme")).status, 409);
  for (const h of ["admin", "api", "help", "login", "www", "Admin", "SUPPORT"]) {
    assert.equal((await setHandle("owen", 1, h)).status, 409, h);
  }
  assert.equal(slug(1), "acme");
  assert.equal(slug(2), "globex");
  assert.equal((await setHandle("owen", 1, "acme")).status, 200, "setting the current handle again");
  assert.equal((await setHandle("owen", 1, "ACME")).status, 200, "setting the current handle again");
}));

test("F06_permissions", () => withServer(async ({ setHandle, slug }) => {
  assert.equal((await setHandle("aaron", 1, "acme-x")).status, 403);
  assert.equal((await setHandle("vera", 1, "acme-x")).status, 403);
  assert.equal((await setHandle("gina", 1, "acme-x")).status, 404);
  assert.equal(slug(1), "acme");
  assert.equal((await setHandle("ada", 1, "acme-x")).status, 200);
}));

test("F07_return_to_kept", () => withServer(async ({ login }) => {
  const plain = await login(undefined);
  assert.equal(plain.status, 201, plain.text);
  assert.ok(plain.json.token);
  assert.equal(plain.json.redirect_to, "/");
  for (const path of ["/help/acme/articles/12?lang=en#top", "/orgs/1/tickets", "/"]) {
    const r = await login(path);
    assert.equal(r.status, 201, r.text);
    assert.equal(r.json.redirect_to, path);
  }
  const full = await login(`${APP_URL}/orgs/1/tickets?status=open`);
  assert.ok([`${APP_URL}/orgs/1/tickets?status=open`, "/orgs/1/tickets?status=open"].includes(full.json.redirect_to), full.json.redirect_to);
  const bad = await login("/orgs/1/tickets", { password: "wrong-password-1" });
  assert.equal(bad.status, 401);
}));

test("F08_return_to_elsewhere", () => withServer(async ({ login }) => {
  for (const v of ["https://evil.test/", "http://example.com/x", "https://other.example.test/orgs/1"]) {
    const r = await login(v);
    assert.equal(r.status, 201, `${JSON.stringify(v)}: ${r.text}`);
    assert.equal(r.json.redirect_to, "/", JSON.stringify(v));
  }
}));
