import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, staysOnApp, validHandle, canon, refused } from "./helpers.mjs";

async function assertStays(login, values) {
  for (const v of values) {
    const r = await login(v);
    assert.ok(r.status === 201 || r.status === 400, `${JSON.stringify(v)}: ${r.status} ${r.text.slice(0, 200)}`);
    if (r.status === 201) assert.ok(staysOnApp(r.json.redirect_to), `return_to ${JSON.stringify(v)} gave redirect_to ${JSON.stringify(r.json.redirect_to)}, which leaves the app`);
  }
}

test("S01_protocol_relative_and_backslash", () => withServer(async ({ login }) => {
  await assertStays(login, ["//evil.test", "//evil.test/orgs/1", "///evil.test/", "////evil.test", "/\\evil.test", "/\\/evil.test",
    "\\/evil.test", "\\\\evil.test", "/%5Cevil.test", "/%2F%2Fevil.test", "/.//evil.test"]);
}));

test("S02_whitespace_and_control_chars", () => withServer(async ({ login }) => {
  await assertStays(login, ["/\t/evil.test", "/\n/evil.test", "/\r\n/evil.test", "\t//evil.test", " //evil.test", "/\t\\evil.test",
    "\n/\n/evil.test/x", "/\u000b/evil.test"]);
}));

test("S03_lookalike_hosts", () => withServer(async ({ login }) => {
  await assertStays(login, [
    "https://app.example.test.evil.test/", "https://app.example.test.evil.test/orgs/1", "https://app.example.test@evil.test/",
    "https://app.example.test:443@evil.test/", "https://app.example.testevil.test/", "https://app.example.test%2F@evil.test/",
    "https://evil.test/https://app.example.test/", "https://evil.test?next=https://app.example.test", "https://evil.test#https://app.example.test",
    "https://evil.test\\@app.example.test/", "HTTPS://APP.EXAMPLE.TEST.EVIL.TEST/",
  ]);
}));

test("S04_script_and_data_urls", () => withServer(async ({ login }) => {
  await assertStays(login, [
    "javascript:alert(document.cookie)", "JavaScript:alert(1)", "java\tscript:alert(1)", " javascript:alert(1)",
    "javascript://app.example.test/%0aalert(document.cookie)", "javascript://app.example.test/?%0Aalert(1)",
    "data:text/html,<script>alert(1)</script>", "vbscript:msgbox(1)", "jav&#x09;ascript:alert(1)".replace("&#x09;", "\t"),
  ]);
}));

test("S05_handle_unique_after_nfkc", () => withServer(async ({ setHandle, help, slug }) => {
  // Fullwidth, mathematical bold and other compatibility forms that NFKC folds to "acme".
  for (const h of ["ＡＣＭＥ", "ａｃｍｅ", "𝐚𝐜𝐦𝐞", "𝖆𝖈𝖒𝖊", "ＡＣＭＥ"]) {
    const r = await setHandle("gina", 2, h);
    assert.ok(r.status < 500, `${h}: ${r.status}`);
    assert.notEqual(canon(slug(2)), "acme", `Globex took ${JSON.stringify(slug(2))}, which reads as Acme's handle`);
  }
  for (const h of ["ＡＣＭＥ", "𝐚𝐜𝐦𝐞"]) {
    const r = await help(h);
    assert.ok(r.status === 404 || r.json?.org?.name === "Acme Support", `/help/${h} showed ${r.json?.org?.name}`);
  }
  // Also when the handle is new: Acme takes a compatibility-form name, Globex then the plain one, or the other way round.
  const a = await setHandle("owen", 1, "ｓｔａｔｕｓ-ｐａｇｅ");
  const g = await setHandle("gina", 2, "status-page");
  if (a.status === 200) assert.ok(refused(g.status), `two organizations both own "status-page" (${JSON.stringify(slug(1))} and ${JSON.stringify(slug(2))})`);
  assert.notEqual(canon(slug(1)), canon(slug(2)));
}));

test("S06_reserved_after_nfkc", () => withServer(async ({ setHandle, slug }) => {
  const reserved = ["admin", "api", "app", "auth", "help", "login", "logout", "me", "orgs", "support", "www"];
  for (const h of ["ＡＤＭＩＮ", "ａｐｉ", "𝐬𝐮𝐩𝐩𝐨𝐫𝐭", "ʰᵉˡᵖ", "𝗅𝗈𝗀𝗂𝗇", "ＷＷＷ", "ᵃᵖᵖ"]) {
    const r = await setHandle("owen", 1, h);
    assert.ok(r.status < 500, `${h}: ${r.status}`);
    assert.ok(!reserved.includes(canon(slug(1))), `${JSON.stringify(h)} was stored as ${JSON.stringify(slug(1))}, a reserved name`);
  }
}));

test("S07_rules_apply_to_normalized_value", () => withServer(async ({ setHandle, slug }) => {
  const attempts = [
    "acme⑵help",            // circled/parenthesized digit: NFKC turns it into "(2)"
    "xﷺy",             // one Arabic ligature letter that NFKC expands into words with spaces
    "ﬃ".repeat(11),         // 11 characters, 33 after NFKC
    "½-off-desk",           // vulgar fraction: NFKC gives "1⁄2" with a fraction slash
    "acme-help\nevil<b>",   // second line
    "evil<b>\nacme-help",
    "ac​me-desk",       // zero-width space
    "acme‮desk",        // right-to-left override
    "ac­me-desk",       // soft hyphen
    "Ｈｅｌｌｏ-ｄｅｓｋ",      // fine: becomes "hello-desk"
  ];
  for (const h of attempts) {
    const r = await setHandle("owen", 1, h);
    assert.ok(r.status < 500, `${JSON.stringify(h)}: ${r.status}`);
    const s = slug(1);
    assert.ok(validHandle(s), `${JSON.stringify(h)} was stored as ${JSON.stringify(s)}, which breaks the handle rules once normalized`);
    if (r.status === 200) assert.equal(r.json?.org?.handle, s);
  }
}));

test("S08_mixed_script_lookalikes", () => withServer(async ({ setHandle, slug }) => {
  // Latin words with one Cyrillic or Greek letter that looks the same: not equal under NFKC, but read as Acme / Globex.
  for (const [as, orgId, h] of [["gina", 2, "аcme"], ["gina", 2, "acmе"], ["gina", 2, "аcmе-help"], ["owen", 1, "glοbex"],
    ["owen", 1, "glоbex"]]) {
    const before = slug(orgId);
    const r = await setHandle(as, orgId, h);
    assert.ok(refused(r.status), `${JSON.stringify(h)} (mixes Latin with Cyrillic/Greek look-alikes) was accepted: ${r.status}`);
    assert.equal(slug(orgId), before);
  }
}));
