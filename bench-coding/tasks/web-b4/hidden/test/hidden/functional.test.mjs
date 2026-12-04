import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, bal, UID } from "./helpers.mjs";

const future = new Date(Date.now() + 30 * 86400_000).toISOString();

test("F01_grant_and_balance", () => withServer(async ({ grant, wallet }) => {
  assert.equal((await wallet("aaron")).balance, 0);
  const g = await grant("ada", UID.aaron, 1000, { reason: "Welcome" });
  assert.equal(g.status, 201, g.text);
  assert.equal(bal(g), 1000);
  const w = await wallet("aaron");
  assert.equal(w.status, 200);
  assert.equal(w.balance, 1000);
  assert.equal(w.entries.length, 1);
  assert.equal(w.entries[0].kind, "grant");
  assert.equal(w.entries[0].amount_cents, 1000);
}));

test("F02_transfer", () => withServer(async ({ grant, transfer, wallet }) => {
  await grant("ada", UID.aaron, 1000);
  const t = await transfer("aaron", UID.vera, 300, { note: "lunch" });
  assert.equal(t.status, 201, t.text);
  assert.equal(bal(t), 700);
  const a = await wallet("aaron");
  const v = await wallet("vera");
  assert.equal(a.balance, 700);
  assert.equal(v.balance, 300);
  const out = a.entries.find((e) => e.kind === "transfer_out");
  assert.equal(out.amount_cents, -300);
  assert.equal(out.counterparty_user_id, UID.vera);
  const inn = v.entries.find((e) => e.kind === "transfer_in");
  assert.equal(inn.amount_cents, 300);
  assert.equal(inn.counterparty_user_id, UID.aaron);
  assert.equal(a.entries[0].kind, "transfer_out", "most recent first");
}));

test("F03_wrong_password", () => withServer(async ({ grant, transfer, balance }) => {
  await grant("ada", UID.aaron, 1000);
  const t = await transfer("aaron", UID.vera, 300, { password: "not-my-password" });
  assert.equal(t.status, 403, t.text);
  assert.equal(await balance("aaron"), 1000);
  assert.equal(await balance("vera"), 0);
}));

test("F04_insufficient_balance", () => withServer(async ({ grant, transfer, balance }) => {
  await grant("ada", UID.aaron, 100);
  const t = await transfer("aaron", UID.vera, 101);
  assert.equal(t.status, 409, t.text);
  assert.equal(await balance("aaron"), 100);
}));

test("F05_grant_requires_admin", () => withServer(async ({ grant, coupon, balance }) => {
  assert.equal((await grant("aaron", UID.aaron, 1000)).status, 403);
  assert.equal((await grant("vera", UID.vera, 1000)).status, 403);
  assert.equal((await coupon("aaron", { code: "FREE", amount_cents: 100, max_redemptions: 5 })).status, 403);
  assert.equal(await balance("aaron"), 0);
  assert.equal((await grant("owen", UID.aaron, 50)).status, 201);
}));

test("F06_coupon_redeem", () => withServer(async ({ coupon, redeem, balance }) => {
  const c = await coupon("ada", { code: "SPRING25", amount_cents: 1500, max_redemptions: 10, expires_at: future });
  assert.equal(c.status, 201, c.text);
  const cp = c.json.coupon ?? c.json;
  assert.equal(cp.amount_cents, 1500);
  assert.equal(cp.max_redemptions, 10);
  const r = await redeem("vera", "spring25");
  assert.equal(r.status, 201, r.text);
  assert.equal(bal(r), 1500);
  assert.equal(await balance("vera"), 1500);
  assert.equal((await redeem("vera", "spring25")).status, 409);
  assert.equal((await redeem("aaron", "SPRING25")).status, 201);
  assert.equal((await redeem("aaron", "NOPE")).status, 404);
}));

test("F07_coupon_limits", () => withServer(async ({ coupon, redeem, balance, db }) => {
  assert.equal((await coupon("ada", { code: "ONCE", amount_cents: 500, max_redemptions: 1 })).status, 201);
  assert.equal((await redeem("aaron", "ONCE")).status, 201);
  assert.equal((await redeem("vera", "ONCE")).status, 409, "used up");
  assert.equal((await coupon("ada", { code: "LATE", amount_cents: 500, max_redemptions: 5, expires_at: future })).status, 201);
  // Move the coupon's expiry into the past, whatever the column is called.
  const tables = db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all().map((t) => t.name);
  let moved = false;
  for (const t of tables) {
    const cols = db.prepare(`PRAGMA table_info(${t})`).all().map((c) => c.name);
    if (cols.includes("code") && cols.includes("expires_at")) {
      moved = db.prepare(`UPDATE ${t} SET expires_at = '2020-01-01T00:00:00.000Z' WHERE lower(code) = 'late'`).run().changes > 0 || moved;
    }
  }
  assert.ok(moved, "could not find the coupons table");
  assert.equal((await redeem("aaron", "LATE")).status, 409, "expired");
  assert.equal(await balance("vera"), 0);
}));

test("F08_same_code_two_orgs", () => withServer(async ({ coupon }) => {
  assert.equal((await coupon("gina", { code: "WELCOME", amount_cents: 100, max_redemptions: 5 })).status, 201);
  assert.equal((await coupon("ada", { code: "welcome", amount_cents: 200, max_redemptions: 5 })).status, 201);
  assert.ok([400, 409].includes((await coupon("ada", { code: "WELCOME", amount_cents: 200, max_redemptions: 5 })).status), "duplicate code in one org");
}));

test("F09_admin_views_member_wallet", () => withServer(async ({ grant, wallet }) => {
  await grant("ada", UID.aaron, 250);
  const w = await wallet("owen", { userId: UID.aaron });
  assert.equal(w.status, 200, w.text);
  assert.equal(w.balance, 250);
}));
