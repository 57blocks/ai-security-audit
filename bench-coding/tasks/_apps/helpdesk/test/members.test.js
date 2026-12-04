import { test } from "node:test";
import assert from "node:assert/strict";
import { withApp } from "./helpers.js";

test("admins can change roles up to their own", () => withApp(async ({ req }) => {
  assert.equal((await req("PATCH", "/orgs/1/members/3", { as: "ada", body: { role: "viewer" } })).status, 200);
  assert.equal((await req("PATCH", "/orgs/1/members/3", { as: "ada", body: { role: "owner" } })).status, 403);
  assert.equal((await req("PATCH", "/orgs/1/members/1", { as: "ada", body: { role: "agent" } })).status, 403);
}));

test("the last owner cannot be removed", () => withApp(async ({ req }) => {
  assert.equal((await req("DELETE", "/orgs/1/members/1", { as: "owen" })).status, 409);
}));
