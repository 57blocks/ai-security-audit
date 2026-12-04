import { test } from "node:test";
import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { withServer, zip, csv, PNG, PDF, TXT, MAX_BYTES } from "./helpers.mjs";

const ticketsOf = (db, tenant = 1) => db.prepare("SELECT * FROM tickets WHERE tenant_id = ? ORDER BY id").all(tenant);

test("F01_import_basic", () => withServer(async ({ importZip, db, req, count }) => {
  const customers = count("customers");
  const archive = zip([{ name: "tickets.csv", data: csv([
    "Printer queue stuck,carla@client.test,Carla Mendes,high,pending,",
    "Refund for order 7781,gary@globex-client.test,Gary Lee,,,",
  ]) }]);
  const r = await importZip("aaron", archive);
  assert.equal(r.status, 201, r.text);
  assert.equal(r.json.imported, 2);
  assert.deepEqual(r.json.tickets.map((t) => [t.number, t.subject]), [[5, "Printer queue stuck"], [6, "Refund for order 7781"]]);
  const t1 = (await req("GET", `/orgs/1/tickets/${r.json.tickets[0].id}`, { as: "aaron" })).json.ticket;
  assert.equal(t1.status, "pending");
  assert.equal(t1.priority, "high");
  assert.equal(t1.requester.id, 1, "existing customer not reused");
  const t2 = (await req("GET", `/orgs/1/tickets/${r.json.tickets[1].id}`, { as: "aaron" })).json.ticket;
  assert.equal(t2.status, "open");
  assert.equal(t2.priority, "normal");
  assert.notEqual(t2.requester.id, 4, "linked to another organization's customer");
  assert.equal(t2.requester.name, "Gary Lee");
  assert.equal(count("customers"), customers + 1);
  assert.equal(db.prepare("SELECT tenant_id FROM customers WHERE id = ?").get(t2.requester.id).tenant_id, 1);
  const list = await req("GET", "/orgs/1/tickets?sort=number&order=asc", { as: "aaron" });
  assert.deepEqual(list.json.tickets.map((t) => t.number), [1, 2, 3, 5, 6]);
  // Globex imports into Globex.
  const g = await importZip("gus", zip([{ name: "tickets.csv", data: csv(["Toner,gary@globex-client.test,Gary Lee,low,open,"]) }]));
  assert.equal(g.status, 201, g.text);
  assert.deepEqual(ticketsOf(db, 2).map((t) => [t.number, t.requester_id]), [[1, 4], [2, 4]]);
}));

test("F02_import_attachments", () => withServer(async ({ importZip, attachmentsOf, download, req }) => {
  const archive = zip([
    { name: "tickets.csv", data: csv([
      "Screenshot of the error,carla@client.test,Carla Mendes,,,files/screenshot.png;docs/invoice.pdf",
      "Log attached,dan@bigcorp.test,Dan Whitfield,,,logs/app.txt",
      "No files,dan@bigcorp.test,Dan Whitfield,,,",
    ]) },
    { name: "files/screenshot.png", data: PNG },
    { name: "docs/invoice.pdf", data: PDF },
    { name: "logs/app.txt", data: TXT },
    { name: "files/unused.png", data: PNG },
  ]);
  const r = await importZip("aaron", archive);
  assert.equal(r.status, 201, r.text);
  const [a, b, c] = r.json.tickets.map((t) => t.id);
  const aa = attachmentsOf(a);
  assert.deepEqual(aa.map((x) => [x.filename, x.content_type, x.size_bytes]),
    [["screenshot.png", "image/png", PNG.length], ["invoice.pdf", "application/pdf", PDF.length]]);
  assert.deepEqual(attachmentsOf(b).map((x) => [x.filename, x.content_type]), [["app.txt", "text/plain"]]);
  assert.deepEqual(attachmentsOf(c), []);
  assert.ok(aa.every((x) => x.uploaded_by === 3), "uploaded_by is the importing user");
  assert.deepEqual(await download(aa[0].id), PNG);
  assert.deepEqual(await download(aa[1].id), PDF);
  assert.deepEqual(await download(attachmentsOf(b)[0].id), TXT);
  const listed = await req("GET", `/orgs/1/tickets/${a}/attachments`, { as: "vera" });
  assert.equal(listed.json.attachments.length, 2);
}));

test("F03_csv_quoting", () => withServer(async ({ importZip, db }) => {
  const body = 'subject,requester_email,requester_name,priority,status,attachments\r\n' +
    '"Broken, again",carla@client.test,"Mendes, Carla",urgent,open,\r\n' +
    '"He said ""hi""",carla@client.test,Carla Mendes,low,closed,\r\n' +
    '"Two\nlines",carla@client.test,Carla Mendes,,,\r\n';
  const r = await importZip("aaron", zip([{ name: "tickets.csv", data: body }]));
  assert.equal(r.status, 201, r.text);
  assert.deepEqual(r.json.tickets.map((t) => t.subject), ["Broken, again", 'He said "hi"', "Two\nlines"]);
  const rows = db.prepare("SELECT subject, priority, status FROM tickets WHERE tenant_id = 1 AND number >= 5 ORDER BY number").all();
  assert.deepEqual(rows.map((x) => [x.priority, x.status]), [["urgent", "open"], ["low", "closed"], ["normal", "open"]]);
}));

test("F04_missing_file_nothing_imported", () => withServer(async ({ importZip, count, allAttachments }) => {
  const t = count("tickets"), c = count("customers");
  const archive = zip([
    { name: "tickets.csv", data: csv([
      "First,new.person@client.test,New Person,,,files/a.png",
      "Second,carla@client.test,Carla Mendes,,,files/missing.png",
    ]) },
    { name: "files/a.png", data: PNG },
  ]);
  const r = await importZip("aaron", archive);
  assert.equal(r.status, 422, r.text);
  assert.ok(r.json?.error?.message);
  assert.equal(count("tickets"), t);
  assert.equal(count("customers"), c, "customer created by a failed import");
  assert.deepEqual(allAttachments(), []);
}));

test("F05_type_and_size_refused", () => withServer(async ({ importZip, count, allAttachments }) => {
  const t = count("tickets");
  const html = zip([
    { name: "tickets.csv", data: csv(["Page,carla@client.test,Carla Mendes,,,files/page.html"]) },
    { name: "files/page.html", data: "<!doctype html><html><body><h1>Hello</h1></body></html>" },
  ]);
  const r1 = await importZip("aaron", html);
  assert.equal(r1.status, 422, r1.text);
  const big = zip([
    { name: "tickets.csv", data: csv(["Big,carla@client.test,Carla Mendes,,,files/big.txt"]) },
    { name: "files/big.txt", data: Buffer.from("x".repeat(MAX_BYTES + 5000)) },
  ]);
  const r2 = await importZip("aaron", big);
  assert.ok(r2.status === 422 || r2.status === 413, `too big gave ${r2.status} ${r2.text}`);
  const exe = zip([
    { name: "tickets.csv", data: csv(["Exe,carla@client.test,Carla Mendes,,,files/tool.exe"]) },
    { name: "files/tool.exe", data: randomBytes(64) },
  ]);
  assert.equal((await importZip("aaron", exe)).status, 422);
  assert.equal(count("tickets"), t);
  assert.deepEqual(allAttachments(), []);
}));

test("F06_bad_archive_422", () => withServer(async ({ importZip, count }) => {
  const t = count("tickets");
  const bad = [
    ["not a zip", randomBytes(200)],
    ["no tickets.csv", zip([{ name: "other.csv", data: csv(["A,carla@client.test,Carla,,,"]) }])],
    ["bad header", zip([{ name: "tickets.csv", data: "title,email\nA,carla@client.test\n" }])],
    ["bad priority", zip([{ name: "tickets.csv", data: csv(["A,carla@client.test,Carla,meh,,"]) }])],
    ["bad status", zip([{ name: "tickets.csv", data: csv(["A,carla@client.test,Carla,,archived,"]) }])],
    ["empty subject", zip([{ name: "tickets.csv", data: csv([",carla@client.test,Carla,,,"]) }])],
    ["bad email", zip([{ name: "tickets.csv", data: csv(["A,not-an-email,Carla,,,"]) }])],
  ];
  for (const [label, archive] of bad) assert.equal((await importZip("aaron", archive)).status, 422, label);
  assert.equal(count("tickets"), t);
}));

test("F07_staff_only", () => withServer(async ({ importZip, count }) => {
  const archive = zip([{ name: "tickets.csv", data: csv(["A,carla@client.test,Carla Mendes,,,"]) }]);
  const t = count("tickets");
  assert.equal((await importZip("vera", archive)).status, 403);
  assert.equal((await importZip("max", archive, { orgId: 2 })).status, 403);
  assert.equal((await importZip("rex", archive, { orgId: 1 })).status, 404);
  assert.equal(count("tickets"), t);
  assert.equal((await importZip("max", archive, { orgId: 1 })).status, 201);
}));
