import { mkdirSync } from "node:fs";
import path from "node:path";
import { createApp } from "./app.js";
import { loadConfig } from "./config.js";
import { openDb } from "./db/index.js";
import { seed } from "./db/seed.js";

const config = loadConfig();
mkdirSync(path.dirname(config.databaseFile), { recursive: true });
const db = openDb(config.databaseFile);
if (!db.prepare("SELECT 1 FROM tenants LIMIT 1").get()) seed(db);
createApp({ db, config }).listen(config.port, () => console.log(`helpdesk listening on :${config.port}`));
