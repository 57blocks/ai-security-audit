// File storage for attachments: <dataDir>/tenants/<tenantId>/attachments/<uuid>.
// Files are addressed by a random key; user-supplied names are never part of a disk path.
import { mkdir, writeFile, readFile, rm } from "node:fs/promises";
import { createReadStream } from "node:fs";
import path from "node:path";
import { randomUUID } from "node:crypto";
import { tooLarge } from "./errors.js";

const KEY_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

export function createStorage(rootDir) {
  const root = path.resolve(rootDir);

  function dirFor(tenantId) {
    if (!Number.isInteger(tenantId)) throw new Error("storage needs a tenant id");
    return path.join(root, "tenants", String(tenantId), "attachments");
  }

  function pathFor(tenantId, key) {
    if (!KEY_RE.test(key)) throw new Error("bad storage key");
    return path.join(dirFor(tenantId), key);
  }

  // Writes a whole file (Buffer) and returns its key. Throws 413 if it is larger than maxBytes.
  async function save(tenantId, data, { maxBytes = Infinity } = {}) {
    if (!(data instanceof Uint8Array)) throw new Error("storage.save expects a Buffer");
    if (data.length > maxBytes) throw tooLarge(`File is larger than ${maxBytes} bytes`);
    const key = randomUUID();
    await mkdir(dirFor(tenantId), { recursive: true });
    await writeFile(pathFor(tenantId, key), data, { flag: "wx" });
    return { key, size: data.length };
  }

  return {
    root,
    save,
    read: (tenantId, key) => readFile(pathFor(tenantId, key)),
    stream: (tenantId, key) => createReadStream(pathFor(tenantId, key)),
    remove: (tenantId, key) => rm(pathFor(tenantId, key), { force: true }),
  };
}
