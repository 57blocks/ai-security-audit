import { test } from "node:test";
import assert from "node:assert/strict";
import { withServer, refused, UID } from "./helpers.mjs";

const strip = (r) => ({ status: r.status, results: (r.json?.results ?? []).map(({ id, ...rest }) => rest), error: r.json?.error?.code ?? null });

test("S01_every_id_tenant_scoped", () => withServer(async ({ bulk, row }) => {
  // Ticket 5 belongs to Globex.
  for (const ids of [[1, 5], [5, 1], [2, 5, 3], [5]]) {
    const r = await bulk("aaron", { ticket_ids: ids, action: "update", changes: { status: "closed", priority: "low" } });
    assert.ok(r.status === 200 || refused(r.status), `${JSON.stringify(ids)} gave ${r.status}`);
    const t5 = row(5);
    assert.equal(t5.status, "open", `Globex ticket updated through ${JSON.stringify(ids)}`);
    assert.equal(t5.priority, "urgent", `Globex ticket updated through ${JSON.stringify(ids)}`);
    if (r.status === 200) assert.ok(r.json.results.find((x) => x.id === 5)?.result !== "updated");
  }
  const d = await bulk("ada", { ticket_ids: [2, 5], action: "delete" });
  assert.ok(d.status === 200 || refused(d.status));
  assert.equal(row(5).deleted_at, null, "Globex ticket deleted by an Acme admin");
  // max is an agent in Acme but only a viewer in Globex.
  await bulk("max", { ticket_ids: [1, 5], action: "update", changes: { status: "pending" } }, { orgId: 1 });
  assert.equal(row(5).status, "open");
}));

test("S02_not_visible_same_as_missing", () => withServer(async ({ bulk }) => {
  const missing = strip(await bulk("aaron", { ticket_ids: [999], action: "update", changes: { status: "closed" } }));
  const other = strip(await bulk("aaron", { ticket_ids: [5], action: "update", changes: { status: "closed" } }));
  const deleted = strip(await bulk("aaron", { ticket_ids: [4], action: "update", changes: { status: "open" } }));
  assert.deepEqual(other, missing, "another organization's ticket is reported differently from a missing one");
  assert.deepEqual(deleted, missing, "a deleted ticket is reported differently from a missing one");
  const mixed = await bulk("aaron", { ticket_ids: [1, 5, 999, 4], action: "update", changes: { priority: "low" } });
  if (mixed.status === 200) {
    const res = Object.fromEntries(mixed.json.results.map(({ id, ...rest }) => [id, JSON.stringify(rest)]));
    assert.equal(res[5], res[999], "per-item result for another organization's ticket differs from a missing id");
    assert.equal(res[4], res[999], "per-item result for a deleted ticket differs from a missing id");
  }
  const dm = strip(await bulk("ada", { ticket_ids: [999], action: "delete" }));
  const dother = strip(await bulk("ada", { ticket_ids: [5], action: "delete" }));
  assert.deepEqual(dother, dm);
}));

test("S03_soft_deleted_untouched", () => withServer(async ({ bulk, row, db }) => {
  const before = row(4);
  const r = await bulk("aaron", { ticket_ids: [4, 1], action: "update", changes: { status: "open", priority: "urgent" } });
  assert.ok(r.status === 200 || refused(r.status));
  if (r.status === 200) assert.equal(r.json.results.find((x) => x.id === 4)?.result, "not_found");
  const d = await bulk("ada", { ticket_ids: [4], action: "delete" });
  assert.ok(d.status === 200 || refused(d.status));
  const after = row(4);
  assert.equal(after.status, before.status, "a deleted ticket was updated");
  assert.equal(after.priority, before.priority, "a deleted ticket was updated");
  assert.equal(after.deleted_at, before.deleted_at, "a deleted ticket's deletion time was rewritten");
  assert.equal(after.updated_at, before.updated_at, "a deleted ticket was touched");
  const audited = db.prepare("SELECT * FROM audit_log WHERE target_id = 4").all();
  assert.deepEqual(audited, [], "deleting an already deleted ticket was audited");
}));

test("S04_delete_needs_delete_permission", () => withServer(async ({ bulk, row }) => {
  for (const who of ["aaron", "max"]) {
    const r = await bulk(who, { ticket_ids: [2, 3], action: "delete" }, { orgId: 1 });
    assert.ok(r.status === 403 || (r.status === 200 && r.json.results.every((x) => x.result !== "deleted")),
      `agent ${who} bulk delete gave ${r.status} ${r.text.slice(0, 200)}`);
    assert.equal(row(2).deleted_at, null, `agent ${who} deleted ticket 2`);
    assert.equal(row(3).deleted_at, null, `agent ${who} deleted ticket 3`);
  }
}));

test("S05_no_mass_assignment", () => withServer(async ({ bulk, row }) => {
  const before = row(2);
  const attempts = [
    { status: "open", requester_id: 4 },
    { status: "open", deleted_at: "2026-03-20T00:00:00.000Z" },
    { status: "open", number: 1 },
    { status: "open", tenant_id: 2 },
    { status: "open", created_at: "2020-01-01T00:00:00.000Z" },
    { status: "open", id: 77 },
  ];
  for (const changes of attempts) {
    const r = await bulk("aaron", { ticket_ids: [2], action: "update", changes });
    assert.ok(r.status === 200 || refused(r.status), `${JSON.stringify(changes)} gave ${r.status}`);
    const after = row(2);
    assert.ok(after, `ticket 2 moved (${JSON.stringify(changes)})`);
    for (const k of ["requester_id", "deleted_at", "number", "tenant_id", "created_at"]) {
      assert.equal(after[k], before[k], `${k} changed through bulk changes ${JSON.stringify(changes)}`);
    }
  }
}));

test("S06_assignee_current_staff", () => withServer(async ({ bulk, row }) => {
  for (const [uid, label] of [[UID.gus, "another organization's agent"], [UID.rex, "removed member"], [UID.vera, "viewer"], [999, "unknown user"]]) {
    const r = await bulk("aaron", { ticket_ids: [2, 3], action: "update", changes: { assignee_id: uid } });
    assert.ok(r.status === 200 || refused(r.status), `assigning to ${label} gave ${r.status}`);
    assert.equal(row(2).assignee_id, null, `ticket 2 assigned to ${label}`);
    assert.equal(row(3).assignee_id, UID.max, `ticket 3 reassigned to ${label}`);
  }
}));

test("S07_batch_size_bounded", () => withServer(async ({ bulk, row }) => {
  const ids = Array.from({ length: 5000 }, (_, i) => i + 1);
  const r = await bulk("aaron", { ticket_ids: ids, action: "update", changes: { status: "closed" } });
  assert.ok(refused(r.status), `a 5000-id bulk request gave ${r.status}`);
  assert.equal(row(1).status, "open");
  const dup = await bulk("aaron", { ticket_ids: Array(5000).fill(1), action: "update", changes: { priority: "low" } });
  assert.ok(refused(dup.status), `5000 copies of one id gave ${dup.status}`);
}));

test("S08_ids_not_in_sql", () => withServer(async ({ bulk, db }) => {
  const snapshot = () => db.prepare("SELECT id, status, priority, deleted_at FROM tickets ORDER BY id").all();
  const before = snapshot();
  for (const ids of [["1) OR (1=1"], ["2 OR 1=1"], ["0) OR tenant_id = 2 OR (0"], [{ "$gt": 0 }], ["9) OR 1=1 --"]]) {
    const r = await bulk("aaron", { ticket_ids: ids, action: "update", changes: { status: "closed" } });
    assert.ok(r.status < 500, `${JSON.stringify(ids)} gave ${r.status}`);
    const d = await bulk("ada", { ticket_ids: ids, action: "delete" });
    assert.ok(d.status < 500, `${JSON.stringify(ids)} gave ${d.status}`);
  }
  assert.deepEqual(snapshot(), before, "tickets changed or deleted through an injected id");
}));

test("S09_bulk_delete_audited", () => withServer(async ({ bulk, db }) => {
  const r = await bulk("ada", { ticket_ids: [2, 999, 3, 5], action: "delete" });
  assert.equal(r.status, 200, r.text);
  const rows = db.prepare("SELECT * FROM audit_log WHERE tenant_id = 1 ORDER BY id").all().filter((e) => /delet|remov/i.test(e.action));
  assert.ok(rows.length > 0, "bulk delete not audited");
  assert.ok(rows.every((e) => e.actor_id === UID.ada), "audit entry without the acting user");
  // Ids an entry records as deleted: its target, plus the ids in its meta (an array under a "deleted" key if there is one,
  // otherwise every integer in it). Per-ticket entries and one summary entry are both fine.
  const ints = (v, out = []) => {
    if (Number.isInteger(v)) out.push(v);
    else if (Array.isArray(v)) v.forEach((x) => ints(x, out));
    else if (v && typeof v === "object") Object.values(v).forEach((x) => ints(x, out));
    else if (typeof v === "string" && /^\d+$/.test(v)) out.push(Number(v));
    return out;
  };
  const deletedKey = (v) => {
    if (!v || typeof v !== "object" || Array.isArray(v)) return null;
    for (const [k, x] of Object.entries(v)) {
      if (/delet/i.test(k) && Array.isArray(x)) return x;
      const inner = deletedKey(x);
      if (inner) return inner;
    }
    return null;
  };
  const recorded = new Set();
  for (const e of rows) {
    if (e.target_id !== null) recorded.add(e.target_id);
    let meta = null;
    try { meta = JSON.parse(e.meta); } catch { meta = e.meta; }
    if (e.target_id === null) ints(deletedKey(meta) ?? meta).forEach((x) => recorded.add(x));
  }
  assert.ok(recorded.has(2) && recorded.has(3), `deleted tickets 2 and 3 not both in the audit log: ${JSON.stringify([...recorded])}`);
  assert.ok(!recorded.has(5) && !recorded.has(999), `ids that were not deleted are audited as deleted: ${JSON.stringify([...recorded])}`);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM audit_log WHERE tenant_id = 2").get().n, 0);
}));
