import { test } from "node:test";
import assert from "node:assert/strict";
import { withApp } from "./helpers.js";

const tokenOf = (url) => new URL(url).searchParams.get("token");

test("survey link for a solved ticket, answered once", () => withApp(async ({ req }) => {
  assert.equal((await req("POST", "/orgs/1/tickets/1/survey-link", { as: "aaron" })).status, 409);
  const link = await req("POST", "/orgs/1/tickets/3/survey-link", { as: "aaron" });
  assert.equal(link.status, 201);
  const token = tokenOf(link.json.url);
  const a = await req("POST", "/surveys", { body: { token, rating: 5, comment: "Great" } });
  assert.equal(a.status, 201);
  assert.equal((await req("POST", "/surveys", { body: { token, rating: 1 } })).status, 409);
  assert.equal((await req("POST", "/surveys", { body: { token: token + "x", rating: 1 } })).status, 400);
}));

test("viewers cannot create survey links", () => withApp(async ({ req }) => {
  assert.equal((await req("POST", "/orgs/1/tickets/3/survey-link", { as: "vera" })).status, 403);
}));
