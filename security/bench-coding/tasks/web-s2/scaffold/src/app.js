// createApp(deps) builds the Express app. Every dependency can be injected (tests pass fakes):
//   db        node:sqlite DatabaseSync from openDb()          (default: new in-memory db)
//   config    partial config, merged over loadConfig() defaults
//   clock     { now(): ms }                                   (default: system clock)
//   http      createHttpClient()                              (outbound HTTP; tests swap the transport)
//   payments  MockPay client: createMockPay() or createFakePayments()
//   banklink  Banklink client: createBanklink() or createFakeBanklink()
//   storage   createStorage(dir)                              (default: config.dataDir)
//   mailer    { send({ to, subject, text }) }                 (default: console mailer)
//   logger    console-like
import express from "express";
import { withDefaults } from "./config.js";
import { openDb } from "./db/index.js";
import { systemClock } from "./core/clock.js";
import { createHttpClient } from "./core/http-client.js";
import { createStorage } from "./core/storage.js";
import { createConsoleMailer } from "./core/mailer.js";
import { errorHandler, notFound } from "./core/errors.js";
import { createMockPay } from "./services/payments/mockpay.js";
import { createBanklink } from "./services/banklink/client.js";
import { routes } from "./routes/index.js";

export function buildDeps(deps = {}) {
  const config = withDefaults(deps.config);
  const http = deps.http || createHttpClient();
  return {
    db: deps.db || openDb(),
    config,
    clock: deps.clock || systemClock,
    http,
    payments: deps.payments || createMockPay({ http, apiUrl: config.mockpayApiUrl, apiKey: config.mockpayApiKey }),
    banklink: deps.banklink || createBanklink({ http, apiUrl: config.banklinkApiUrl, apiKey: config.banklinkApiKey }),
    storage: deps.storage || createStorage(config.dataDir),
    mailer: deps.mailer || createConsoleMailer(),
    logger: deps.logger || console,
  };
}

export function createApp(input = {}) {
  const deps = buildDeps(input);
  const app = express();
  app.disable("x-powered-by");
  app.locals.deps = deps;

  app.use(express.json({ limit: "1mb" }));
  app.get("/health", (req, res) => res.json({ ok: true }));
  app.use(routes(deps));

  app.use((req, res, next) => next(notFound("Route")));
  app.use(errorHandler(deps));
  return app;
}
