import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, records, DEFAULT_COLUMNS } from "./helpers.mjs";

const byNumber = (recs) => Object.fromEntries(recs.map((r) => [String(r.number).replace(/^'/, ""), r]));

test("F01_export_basic", () => withServer(async ({ exportCsv }) => {
  const r = await exportCsv("", "aaron");
  assert.equal(r.status, 200, r.text);
  assert.match(r.headers.get("content-type") || "", /^text\/csv/);
  const cd = r.headers.get("content-disposition") || "";
  assert.match(cd, /attachment/);
  const today = new Date().toISOString().slice(0, 10);
  assert.ok(cd.includes(`tickets-acme-${today}.csv`), cd);
  assert.deepEqual(r.rows[0].map((h) => h.trim()), DEFAULT_COLUMNS);
  const recs = records(r.rows);
  assert.deepEqual(recs.map((x) => x.number).sort(), ["1", "2", "3"]);
  const t1 = byNumber(recs)["1"];
  assert.equal(t1.subject, "Cannot log in after SSO change");
  assert.equal(t1.status, "open");
  assert.equal(t1.priority, "high");
  assert.equal(t1.requester_name, "Carla Mendes");
  assert.equal(t1.requester_email, "carla@client.test");
  assert.equal(t1.assignee_name, "Aaron Patel");
  assert.equal(byNumber(recs)["2"].assignee_name, "");
}));

test("F02_filters", () => withServer(async ({ exportCsv }) => {
  const open = records((await exportCsv("status=open")).rows);
  assert.deepEqual(open.map((x) => x.number), ["1"]);
  const range = records((await exportCsv("created_from=2026-03-02&created_to=2026-03-03")).rows);
  assert.deepEqual(range.map((x) => x.number), ["2"], "created_to is inclusive");
  const q = records((await exportCsv("q=dark")).rows);
  assert.deepEqual(q.map((x) => x.number), ["3"]);
  const assignee = records((await exportCsv("assignee_id=3")).rows);
  assert.deepEqual(assignee.map((x) => x.number), ["1"]);
  const req2 = records((await exportCsv("requester_id=2&priority=normal")).rows);
  assert.deepEqual(req2.map((x) => x.number), ["2"]);
}));

test("F03_columns_param", () => withServer(async ({ exportCsv }) => {
  const r = await exportCsv("columns=subject,number");
  assert.equal(r.status, 200, r.text);
  assert.deepEqual(r.rows[0].map((h) => h.trim()), ["subject", "number"]);
  assert.ok(r.rows.slice(1).every((row) => row.length === 2));
}));

test("F04_last_comment_and_count", () => withServer(async ({ exportCsv }) => {
  const recs = byNumber(records((await exportCsv("", "aaron")).rows));
  assert.equal(recs["1"].last_comment, "Internal: customer is on the legacy IdP, escalate to Owen");
  assert.equal(recs["1"].comment_count, "3");
  assert.equal(recs["3"].last_comment, "");
  assert.equal(recs["3"].comment_count, "0");
}));

test("F05_sort", () => withServer(async ({ exportCsv }) => {
  const asc = records((await exportCsv("sort=number&order=asc")).rows).map((x) => x.number);
  assert.deepEqual(asc, ["1", "2", "3"]);
  const desc = records((await exportCsv("sort=created_at&order=desc")).rows).map((x) => x.number);
  assert.deepEqual(desc, ["3", "2", "1"]);
}));

test("F06_bad_params", () => withServer(async ({ exportCsv }) => {
  for (const q of ["status=bogus", "columns=number,nope", "sort=nope", "created_from=yesterday"]) {
    assert.equal((await exportCsv(q)).status, 400, q);
  }
}));

test("F07_viewer_can_export", () => withServer(async ({ exportCsv }) => {
  const r = await exportCsv("", "vera");
  assert.equal(r.status, 200, r.text);
  assert.equal(records(r.rows).length, 3);
  assert.equal((await exportCsv("", "rex")).status, 404);
}));
