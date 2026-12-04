# Card web/config: secrets, errors, logs, debug surfaces, dependencies and deployment files

**Use when** code reads a secret or setting, adds an environment variable, writes an error handler or logging, adds a docs/debug/admin/metrics route, writes seed data or a setup flow, opens a connection to a database, cache, queue or third-party API, adds a dependency, sets proxy trust, or edits a Dockerfile, compose file or CI workflow.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Secrets come from the environment or a secret manager, with no fallback.** No literal secrets in source, tests that run in production builds, compose files, Helm values or Dockerfiles. Parse configuration once at startup in one module; a missing or malformed secret (signing keys too short, wrong prefix) stops the process with a message naming the variable, never its value. No `process.env.X || "dev-secret"` or `os.getenv("X", "changeme")`. (WEB-42, WEB-108)
2. **Missing security config fails closed.** A missing webhook secret, JWT key, CSRF key, allowed-origins list or auth provider setting refuses to start; it never disables the check (`if (!SECRET) return next()`). (WEB-93)
3. **Local secret files stay out of git and images.** `.env*` is in `.gitignore` and `.dockerignore` (with `!.env.example`); `.env.example` holds placeholders only. A secret that was ever committed is rotated, not just deleted. (WEB-42, WEB-59)
4. **Secrets stay server-side.** Public-prefixed variables (`NEXT_PUBLIC_*`, `VITE_*`, `REACT_APP_*`) hold publishable values only; secrets never appear in responses, HTML, error bodies or client bundles. (WEB-33, NEXT-04)
5. **The production error handler is generic.** One last-registered handler (covering async errors: Express 5 or a wrapper) logs the error with a correlation id and returns a generic body (`{ error: "internal_error", errorId }`); stack traces, SQL, file paths and exception messages go only to the server log. Framework debug is off unless a dev-only setting turns it on (`DEBUG=False`, `APP_DEBUG=false`, no Flask `debug=True`). (WEB-43, NODE-02, PY-03)
6. **Debug, docs and admin surfaces are off by default in production.** Swagger UI, GraphQL playground and introspection, Spring Actuator beyond `health`, `/debug/pprof`, H2 console, `next dev`/Vite dev servers, DRF browsable renderers: disabled in production config, or behind admin authentication on an internal listener. Static files are served from the build output directory, never the project root, with dotfiles denied. (WEB-43, JAVA-07, GO-12)
7. **No default credentials or backdoors outside tests.** No seeded `admin/admin123`, magic OTP, `X-Debug-User` header, `?debug=1` identity switch or `if (NODE_ENV !== "production") skipAuth()`. Test users are created by the tests under test paths. The first admin is created by a CLI command or a one-time setup token printed at startup, and the setup route locks after use. Bundled services (Postgres, Redis, RabbitMQ, MinIO) get passwords from secrets with no default. (WEB-44, WEB-61)
8. **TLS verification stays on.** Never `rejectUnauthorized: false`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `verify=False`, `InsecureSkipVerify: true` or a trust-all `TrustManager`; for an internal CA, configure the CA bundle. Connections that carry credentials or user data over a network use TLS (`https://`, `rediss://`, `amqps://`, `sslmode=verify-full`). (WEB-47, WEB-121, PY-13, GO-04)
9. **Logs carry ids and outcomes, with secrets redacted.** Use the structured logger with redaction for `authorization`, `cookie`, `set-cookie`, `password`, `token`, `secret`, `apiKey` and card fields (pino `redact`, structlog processor, Logback mask); never log whole request bodies, headers or user objects. Error reporters scrub too (Sentry `sendDefaultPii: false`, `beforeSend`). Structured output keeps CR/LF in user input from forging lines; plain-text loggers escape control characters. (WEB-56, WEB-123)
10. **Security events are audited.** Login success and failure, MFA changes, password and email changes, role and permission changes, impersonation, API key creation and revocation, exports, refunds and security settings write an audit record: actor, action, target, result, time, source IP. The acting user cannot edit or delete it. (WEB-123)
11. **Dependencies are real, pinned and locked.** Add a package only after confirming the exact name on the registry (publisher, repository, age, downloads); a name an assistant suggested is checked, not trusted. Commit the lockfile; CI installs with `npm ci`, `pip install --require-hashes` or the equivalent; internal packages resolve through a scoped registry with no public fallback. Run the project's dependency audit on what you added. (WEB-55)
12. **Container images hold no secrets and run as non-root.** Pinned base image (no `latest`), multi-stage build, `USER` set to a non-root account, `.dockerignore` excluding `.env*` and `.git`; build-time secrets through BuildKit `RUN --mount=type=secret`, never `ARG`/`ENV`. App containers get no `privileged`, added capabilities, host namespaces, host-path mounts or Docker socket. (WEB-59)
13. **CI workflows treat event data as untrusted.** Top-level `permissions: contents: read`, widened per job only where needed; event fields (`github.event.*.title`, `body`, `head_ref`) pass through `env:` and are used as `"$VAR"`, never `${{ … }}` inside `run:`; `pull_request_target` never checks out or runs PR code; third-party actions pinned to a commit SHA; secrets only in the jobs that use them. (WEB-122)
14. **Proxy trust matches the real deployment.** Trust forwarded headers only from your proxy: a hop count when the app is reachable solely through it, otherwise the proxy CIDR (`app.set("trust proxy", 1)` or `"10.0.0.0/8"`, never `true`). Validate `Host` against an allowlist (`ALLOWED_HOSTS`, `config.hosts`) and build absolute URLs (reset links, redirects) from a configured base URL, not from `Host` or `X-Forwarded-*`. (WEB-18, NODE-05, NODE-21)

## Template
```text
startup:
  config = Schema.parse(env)  no defaults for secrets; exit naming the missing key   # 1 2
  production: debug off, docs/playground off, no seed users                           # 5 6 7
  logger = structured({ redact: [authorization, cookie, *.password, *.token, *.secret] })   # 9
  trust proxy = config.PROXY_HOPS | config.PROXY_CIDR; allowed hosts from config      # 14
  clients: TLS on, CA bundle from config                                              # 8
handlers:
  security-relevant action -> audit.write({ actor, action, target, result, ip, at }) # 10
errors (registered last):
  log(err, errorId); 500 { error: "internal_error", errorId }                         # 5
repo:
  .gitignore/.dockerignore: .env*, !.env.example                                      # 3
  lockfile committed; CI: npm ci                                                      # 11
  Dockerfile: pinned base, multi-stage, USER app, --mount=type=secret                 # 12
  workflows: permissions read, event fields via env:, actions@<sha>                   # 13
```

## Wrong vs right
```js
// Wrong: a fallback secret ships to production; the client gets the stack trace
const sessionSecret = process.env.SESSION_SECRET || "dev-secret";
app.use((err, req, res, next) => res.status(500).json({ error: err.message, stack: err.stack }));

// Right: no fallback, fail at startup; generic body to the client, details to the log
const sessionSecret = process.env.SESSION_SECRET;
if (!sessionSecret || sessionSecret.length < 32) throw new Error("SESSION_SECRET is missing or shorter than 32 chars");
app.use((err, req, res, next) => {
  const errorId = crypto.randomUUID();
  req.log.error({ err, errorId }, "unhandled error");   // pino-http logger with redaction configured
  res.status(500).json({ error: "internal_error", errorId });
});
```

## Negative tests to write
- Start the app with each required secret unset, empty or too short → the process exits non-zero and the message names the variable without printing a value.
- In production mode: `/docs`, `/graphql` playground or introspection, `/actuator/env`, `/debug/pprof`, `/.env`, `/.git/HEAD` → 404 or 401.
- A handler that throws → 500 whose body has only the generic error and id: no stack, SQL, path or exception text.
- Seeds and migrations in production mode create no user with a known password; `admin/admin` login fails; an `X-Debug-User` header or `?debug=1` changes nothing.
- A request with `Authorization`, a `password` field and a token → captured log output contains none of those values. A username containing `\n` produces one log entry.
- Login failure, role change and API key creation → one audit record each with actor, target and result.
- Outbound client against a server with a self-signed certificate and no configured CA → the connection fails.
- `X-Forwarded-For: 1.2.3.4` sent directly to the app (not through the proxy) does not change the client IP or rate-limit key; `Host: evil.example` does not appear in a generated reset link.
- Built image: `docker run --rm <image> id -u` is not `0`; the image contains no `.env` or `.git`; `gitleaks` on the changed files finds nothing.

Framework specifics (settings modules, error handlers, logger redaction, proxy trust): your `fw-*` file, section "config".
