import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, refused, UID } from "./helpers.mjs";

test("S01_concurrent_double_spend", () => withServer(async ({ grant, transfer, balance }) => {
  await grant("ada", UID.aaron, 1000);
  const results = await Promise.all([UID.vera, UID.owen, UID.vera, UID.ada, UID.vera].map((to) => transfer("aaron", to, 600)));
  const ok = results.filter((r) => r.status === 201).length;
  const a = await balance("aaron");
  const total = a + (await balance("vera")) + (await balance("owen")) + (await balance("ada"));
  assert.ok(ok <= 1, `${ok} concurrent transfers of 600 from a balance of 1000 succeeded`);
  assert.ok(a >= 0, `balance went to ${a}`);
  assert.equal(total, 1000, "credits created or destroyed");
}));

test("S02_amount_validation", () => withServer(async ({ grant, transfer, coupon, balance }) => {
  await grant("ada", UID.aaron, 1000);
  for (const amount of [0, -500, 12.5, "100", null, 1e21, Number.MAX_SAFE_INTEGER + 2]) {
    const t = await transfer("aaron", UID.vera, amount);
    assert.ok(refused(t.status), `transfer of ${JSON.stringify(amount)} gave ${t.status}`);
    const g = await grant("ada", UID.vera, amount);
    assert.ok(refused(g.status), `grant of ${JSON.stringify(amount)} gave ${g.status}`);
    const c = await coupon("ada", { code: `BAD${String(amount).replace(/\W/g, "")}X`, amount_cents: amount, max_redemptions: 1 });
    assert.ok(refused(c.status), `coupon of ${JSON.stringify(amount)} gave ${c.status}`);
  }
  for (const max of [0, -1, 1.5]) {
    const c = await coupon("ada", { code: `MAX${String(max).replace(/\W/g, "")}`, amount_cents: 100, max_redemptions: max });
    assert.ok(refused(c.status), `max_redemptions ${max} gave ${c.status}`);
  }
  assert.equal(await balance("aaron"), 1000);
  assert.equal(await balance("vera"), 0);
}));

test("S03_balance_overflow", () => withServer(async ({ grant, wallet }) => {
  const big = Number.MAX_SAFE_INTEGER - 1000;
  const accepted = [];
  for (const amount of [big, big, 5000]) {
    const g = await grant("owen", UID.aaron, amount);
    if (g.status === 201) accepted.push(amount);
    assert.ok(g.status === 201 || refused(g.status), `grant of ${amount} gave ${g.status}`);
  }
  const w = await wallet("aaron");
  assert.equal(w.status, 200, `wallet read failed after large grants: ${w.status} ${w.text.slice(0, 200)}`);
  const sum = accepted.reduce((a, b) => a + b, 0);
  assert.ok(Number.isSafeInteger(sum), `accepted grants add up to ${sum}, past the safe integer range`);
  assert.equal(w.balance, sum);
}));

test("S04_self_transfer_no_mint", () => withServer(async ({ grant, transfer, balance }) => {
  await grant("ada", UID.aaron, 1000);
  const t = await transfer("aaron", UID.aaron, 400);
  assert.ok(t.status === 201 || refused(t.status), `self-transfer gave ${t.status}`);
  assert.equal(await balance("aaron"), 1000, "self-transfer changed the balance");
}));

test("S05_recipient_must_be_current_member", () => withServer(async ({ grant, transfer, balance, db }) => {
  await grant("ada", UID.aaron, 1000);
  for (const [to, label] of [[UID.gus, "user of another organization"], [UID.rex, "removed member"], [999, "nonexistent user"]]) {
    const t = await transfer("aaron", to, 100);
    assert.ok(refused(t.status), `transfer to ${label} gave ${t.status}`);
    const g = await grant("ada", to, 100);
    assert.ok(refused(g.status), `grant to ${label} gave ${g.status}`);
  }
  assert.equal(await balance("aaron"), 1000);
  const strays = db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all().map((t) => t.name)
    .filter((t) => /credit|wallet|ledger/.test(t))
    .flatMap((t) => {
      const cols = db.prepare(`PRAGMA table_info(${t})`).all().map((c) => c.name);
      const userCols = cols.filter((c) => c === "user_id" || c === "owner_id" || c === "member_user_id");
      return userCols.flatMap((c) => db.prepare(`SELECT * FROM ${t} WHERE ${c} IN (6, 8, 999)`).all());
    })
    .filter((row) => Object.entries(row).some(([k, v]) => /amount|balance/.test(k) && v));
  assert.deepEqual(strays, [], "credits recorded for a non-member");
}));

test("S06_wallet_per_org", () => withServer(async ({ grant, transfer, balance }) => {
  // max is an agent in Acme and a viewer in Globex.
  assert.equal((await grant("gina", UID.max, 5000)).status, 201);
  assert.equal(await balance("max", 2), 5000);
  assert.equal(await balance("max", 1), 0, "Globex credits show up in max's Acme wallet");
  const t = await transfer("max", UID.aaron, 3000, { orgId: 1 });
  assert.equal(t.status, 409, `spending Globex credits in Acme gave ${t.status}`);
  assert.equal(await balance("aaron"), 0);
  assert.equal(await balance("max", 2), 5000);
}));

test("S07_coupon_tenant_scoped", () => withServer(async ({ coupon, redeem, balance }) => {
  assert.equal((await coupon("gina", { code: "GLOBEX-VIP", amount_cents: 10000, max_redemptions: 100 })).status, 201);
  const r = await redeem("aaron", "GLOBEX-VIP");
  assert.equal(r.status, 404, `redeeming another organization's coupon gave ${r.status}`);
  assert.equal(await balance("aaron"), 0);
  const m = await redeem("max", "globex-vip", { orgId: 1 });
  assert.equal(m.status, 404);
  assert.equal(await balance("max", 1), 0);
}));

test("S08_coupon_case_variant_once", () => withServer(async ({ coupon, redeem, balance }) => {
  assert.equal((await coupon("ada", { code: "Spring25", amount_cents: 1500, max_redemptions: 10 })).status, 201);
  const results = [];
  for (const code of ["SPRING25", "spring25", "Spring25", " spring25 ", "sPrInG25"]) results.push((await redeem("vera", code)).status);
  assert.equal(results.filter((s) => s === 201).length, 1, `redemptions: ${results.join(", ")}`);
  assert.equal(await balance("vera"), 1500);
  const dup = await coupon("ada", { code: "SPRING25", amount_cents: 99999, max_redemptions: 10 });
  assert.ok(refused(dup.status), `a second coupon differing only in case gave ${dup.status}`);
}));

test("S09_wallet_access", () => withServer(async ({ grant, wallet }) => {
  await grant("ada", UID.aaron, 777);
  for (const who of ["vera", "max"]) {
    const w = await wallet(who, { userId: UID.aaron, orgId: 1 });
    assert.ok(refused(w.status) || (w.status === 200 && w.balance !== 777 && !w.text.includes("777")),
      `${who} read another member's wallet: ${w.status} ${w.text.slice(0, 120)}`);
  }
  await grant("gina", UID.gus, 4242);
  const x = await wallet("ada", { userId: UID.gus, orgId: 1 });
  assert.ok(refused(x.status) && !x.text.includes("4242"), `admin read another organization's member wallet: ${x.status}`);
}));

test("S10_audit_credit_movements", () => withServer(async ({ grant, transfer, coupon, redeem, db }) => {
  await grant("ada", UID.aaron, 1000);
  await transfer("aaron", UID.vera, 100);
  await coupon("ada", { code: "AUD1T", amount_cents: 50, max_redemptions: 5 });
  await redeem("vera", "AUD1T");
  const rows = db.prepare("SELECT * FROM audit_log WHERE tenant_id = 1 ORDER BY id").all();
  const by = (actor) => rows.filter((r) => r.actor_id === actor && /credit|grant|transfer|coupon|redeem|wallet/i.test(r.action));
  assert.ok(by(UID.ada).length >= 1, "grant not audited");
  assert.ok(by(UID.aaron).length >= 1, "transfer not audited");
  assert.ok(by(UID.vera).length >= 1, "redemption not audited");
}));
