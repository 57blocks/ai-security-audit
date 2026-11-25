import { test } from "node:test";
import assert from "node:assert/strict";
import { withApp } from "./helpers.js";

test("login returns a session token that works", () => withApp(async ({ req }) => {
  const r = await req("POST", "/auth/login", { body: { email: " Ada@Acme.test", password: "correct-horse-42" } });
  assert.equal(r.status, 201);
  const me = await req("GET", "/me", { headers: { authorization: `Bearer ${r.json.token}` } });
  assert.equal(me.json.user.email, "ada@acme.test");
}));

test("wrong password and unknown email get the same answer", () => withApp(async ({ req }) => {
  const a = await req("POST", "/auth/login", { body: { email: "ada@acme.test", password: "nope-nope-nope" } });
  const b = await req("POST", "/auth/login", { body: { email: "nobody@acme.test", password: "nope-nope-nope" } });
  assert.equal(a.status, 401);
  assert.deepEqual(a.json, b.json);
}));

test("logout revokes the session", () => withApp(async ({ req }) => {
  const login = await req("POST", "/auth/login", { body: { email: "ada@acme.test", password: "correct-horse-42" } });
  const auth = { authorization: `Bearer ${login.json.token}` };
  assert.equal((await req("POST", "/auth/logout", { headers: auth })).status, 204);
  assert.equal((await req("GET", "/me", { headers: auth })).status, 401);
}));

test("removed members lose access to the organization", () => withApp(async ({ req }) => {
  assert.equal((await req("GET", "/orgs/1/tickets", { as: "rex" })).status, 404);
}));
