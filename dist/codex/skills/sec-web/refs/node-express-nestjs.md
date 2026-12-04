# Node.js / Express / NestJS / Fastify pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### NODE-01 Using `jwt.decode` for authentication (WEB-08 · P0)
- **Pitfall**: `jsonwebtoken`'s `decode()` does not verify the signature; the AI often uses it to "just get the userId first". The same applies to `jose.decodeJwt`.
- **Fix**: `jwt.verify(token, key, { algorithms: ['HS256'], audience, issuer })`; `jose.jwtVerify(token, key, { algorithms: ['RS256'] })`.

### NODE-02 Async errors before Express 5 and the default error page (WEB-43/98 · P2)
- **Pitfall**: In Express 4, errors thrown by async handlers do not reach error middleware (the request hangs or the process crashes); the default error handler returns stack traces when `NODE_ENV` is not `production`.
- **Fix**: Production must set `NODE_ENV=production`; register a final error middleware that returns a generic message; on Express 4 use `express-async-errors` or a wrapper.

### NODE-03 `cors()` defaults and reflected origins (WEB-35 · P1)
- **Pitfall**: `cors()` with no arguments = `*`; `cors({ origin: true, credentials: true })` = reflect any origin with cookies. Same for NestJS `app.enableCors({ origin: true, credentials: true })`.
- **Fix**: Set `origin` to an exact array or a check function `(o, cb) => cb(null, ALLOW.has(o))`. The same applies to `@fastify/cors` (`origin: true` reflects).

### NODE-04 `qs` parses objects, causing NoSQL injection (WEB-22 · P0)
- **Pitfall**: `?password[$ne]=x` is parsed into an object by `express.urlencoded({ extended: true })`/the default query parser and goes straight into a Mongo query.
- **Fix**: Force `string` with zod/class-validator; `mongoose.set('sanitizeFilter', true)`; or `app.set('query parser', 'simple')`.

### NODE-05 `trust proxy` set to `true` (WEB-18 · P1)
- **Pitfall**: `req.ip` becomes the client-forgeable leftmost `X-Forwarded-For` value, defeating rate limiting and IP allowlists. A hop count (`1`) is also spoofable whenever the app port is reachable without the proxy (container port published, internal callers, a second ingress): the client's own `X-Forwarded-For` entry is then "one hop" away. The same mistake in Fastify was the subject of GHSA-3m5p-2c4r-xxw2.
- **Fix**: Prefer the proxy address/CIDR: `app.set('trust proxy', ['10.0.0.0/8'])` or `'loopback'`/`'uniquelocal'`; use a hop count only when the network guarantees every request crosses exactly that many proxies.

### NODE-06 `res.sendFile` / `express.static` and paths (WEB-38 · P0)
- **Pitfall**: `res.sendFile(path.join(__dirname, 'uploads', req.params.name))` allows traversal; `express.static('.')` exposes `.env`, `.git`.
- **Fix**: `res.sendFile(name, { root: UPLOAD_DIR })` (rejects escaping the root) + a filename allowlist; point static directories only at `public/`.

### NODE-07 `child_process.exec` with template strings (WEB-23 · P0)
- **Pitfall**: `` exec(`git clone ${url}`) ``; `spawn(cmd, { shell: true })` also goes through a shell.
- **Fix**: `execFile('git', ['clone', '--', url])`, and validate the `url` scheme to prevent argument injection such as `--upload-pack=`.

### NODE-08 Prisma / TypeORM / Sequelize raw queries (WEB-20 · P0)
- **Pitfall**: `$queryRawUnsafe`, `$executeRawUnsafe`, `Prisma.raw()`, TypeORM `.query(str)` and `` .where(`x = '${v}'`) ``, Sequelize `query(str)` / `literal()`.
- **Fix**: Prisma tagged templates `` $queryRaw`... ${v}` ``; TypeORM `.where('x = :v', { v })`; Sequelize `replacements`/`bind`.

### NODE-09 NestJS `ValidationPipe` without whitelist (WEB-04 · P1)
- **Pitfall**: The default `ValidationPipe` does not strip fields outside the DTO; `Object.assign(entity, dto)` then `save()` writes `role`.
- **Fix**: `app.useGlobalPipes(new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true }))`.

### NODE-10 NestJS Guard applied to only some controllers (WEB-05 · P0)
- **Pitfall**: `@UseGuards(AuthGuard)` added one by one, so new controllers miss it; the `@Public()` decorator gets copied onto sensitive routes.
- **Fix**: Register the JWT guard + RolesGuard globally via `APP_GUARD`, mark public routes explicitly with `@Public()`, and review every `@Public()`.

### NODE-11 `express-session` defaults (WEB-12/13 · P2)
- **Pitfall**: MemoryStore in production; `secret: 'keyboard cat'`; `cookie.secure` not enabled; no `regenerate` after login.
- **Fix**: Redis store; a random secret from environment variables; `cookie: { httpOnly: true, secure: true, sameSite: 'lax' }`; `req.session.regenerate()` on login.

### NODE-12 Body size and JSON parsing (WEB-54 · P2)
- **Pitfall**: `bodyParser.json({ limit: '50mb' })` raised globally for image uploads; `multer` without `limits`.
- **Fix**: Global `express.json({ limit: '100kb' })`; configure upload routes separately with `multer({ limits: { fileSize: 5e6, files: 1 } })`.
- **Also**: A `limit` string that does not parse (`'50 mb '`, `process.env.BODY_LIMIT` undefined) silently disabled size enforcement in body-parser (GHSA-v422-hmwv-36x6) — use numbers or validate at startup. multer: mount it only on upload routes (never `app.use(multer().any())`), always set `limits.fields`/`fieldSize`/`parts` (multer had repeated DoS advisories in 2025–2026), and re-check file size after upload because an async `fileFilter` did not enforce `fileSize` (GHSA-qvfw-j98x-7q72).

### NODE-13 `vm` / `vm2` are not sandboxes (WEB-25 · P0)
- **Pitfall**: Running user scripts with `vm.runInNewContext`; `vm2` is unmaintained and has escapes.
- **Fix**: Do not execute user code; if you must, use a separate process/container + `isolated-vm`, with resource limits.

### NODE-14 Prototype pollution (WEB-28 · P1/P2)
- **Pitfall**: Hand-written `merge(defaults, req.body)`; `lodash.set(obj, req.body.path, v)`.
- **Fix**: Reject `__proto__`/`constructor`/`prototype`; use objects produced by schema parsing; start Node with `--disable-proto=delete`.

### NODE-15 Socket.IO authentication and room authorization (WEB-36 · P1)
- **Pitfall**: `io.on('connection')` does not verify the token; `socket.join(data.roomId)` does not check membership; `cors: { origin: '*' }` + cookie auth.
- **Fix**: `io.use((socket, next) => verify(socket.handshake.auth.token))`; check the membership table before joining.

### NODE-16 NestJS file validation by MIME type only (WEB-39 · P1)
- **Pitfall**: `new ParseFilePipe({ validators: [new FileTypeValidator({ fileType: /image/ })] })` trusts the client `Content-Type`; `@nestjs/common` before 10.4.16 / 11.0.16 could be driven to code execution through it (GHSA-cj7v-w2c7-cp7c, CVE-2024-29409).
- **Fix**: Upgrade; check magic bytes server-side (`file-type`), store under a generated name outside the web root, and set `MaxFileSizeValidator` plus multer `limits`.

### NODE-17 Route patterns with catastrophic backtracking (WEB-96 · P2)
- **Pitfall**: App-defined Express/Koa routes using path-to-regexp with two params in one segment (`/:a-:b`), sequential optional groups, or several wildcards compile to backtracking regexes (GHSA-rhx6-c78j-4q9w, GHSA-37ch-88jc-xwx2, GHSA-j3q9-mxjg-w52f).
- **Fix**: Upgrade path-to-regexp (Express 5 uses the 8.x line, which dropped inline regex groups but still needed 8.4.0 for GHSA-j3q9-mxjg-w52f); one param per segment; parse compound segments inside the handler.

### NODE-18 NestJS `@Sse()` event field injection (WEB-65 · P2)
- **Pitfall**: User-influenced `id`/`type`/`data` in `MessageEvent` objects can carry `\r\n` and forge extra SSE events for other listeners (GHSA-36xv-jgw5-4q75).
- **Fix**: Upgrade; strip CR/LF from `id`/`type`, JSON-encode `data`.

## Fastify

### NODE-19 JSON schema validation is not the only gate (WEB-129 · P1)
- **Pitfall**: Role enums, ownership ids or numeric bounds enforced only in `schema.body`; malformed `Content-Type` values (leading space, tab, missing anchor) skipped body validation (GHSA-mg2h-6x62-wpwc, GHSA-jx2c-rxcm-jvmq, GHSA-573f-x89g-hqp9, GHSA-247c-9743-5963); `schema: { body: false }` used as a deny-all was ignored (GHSA-hwr6-493r-vm6h); a root-level primitive body schema validated the coerced value but handed the handler the original string (GHSA-w2qp-rph6-63g4); header-schema `dependencies` (e.g. `X-Admin` requires `X-Admin-Token`) were silently never enforced (GHSA-9q9j-q6p8-xq58).
- **Fix**: Upgrade; re-check security-relevant constraints in the handler/service against the session user; remove routes instead of disabling them with a `false` schema; never express authorization in JSON Schema.

### NODE-20 Auth hooks scoped to a plugin or to `preHandler` only (WEB-102/05 · P0)
- **Pitfall**: Auth registered as a `preHandler` inside one encapsulated plugin, or in `setNotFoundHandler({ preHandler })`; a malformed URL was dispatched to a sibling plugin's not-found handler that skipped it (GHSA-p68q-wchp-6fh7). Hooks added in a plugin not wrapped with `fastify-plugin` do not apply outside it, so routes registered elsewhere are open.
- **Fix**: Register authentication once at the root as an `onRequest` hook (wrapped with `fastify-plugin`) and mark public routes explicitly, e.g. via `config: { public: true }` checked in the hook; audit every `register()` prefix for routes outside that scope.

### NODE-21 `trustProxy` and forwarded host/proto (WEB-18 · P1)
- **Pitfall**: `trustProxy: true`, or a hop count while the app port is reachable directly (GHSA-3m5p-2c4r-xxw2); `request.hostname`/`request.protocol` honoured `X-Forwarded-Host`/`-Proto` from untrusted sockets (GHSA-444r-cwp2-x5xf) and feed reset links or redirects.
- **Fix**: `trustProxy: '10.0.0.0/8'` (the proxy CIDR); build absolute URLs from a configured base URL, not from the request host.

### NODE-22 `@fastify/static` with route-level guards (WEB-102 · P1)
- **Pitfall**: Private files placed under the static `root` and "protected" by a route guard or `allowedPath`; `%2F`, `..`, `//`, `/./` variants and pre-normalization `allowedPath` checks bypassed them (GHSA-x428-ghpx-8j92, GHSA-83w8-p2f5-377r, GHSA-8pvw-jcv7-9cmj, GHSA-pr96-94w5-mx2h).
- **Fix**: Keep private files outside the static root and serve them from an authorized handler with `reply.sendFile(name, privateRoot)` after an ownership check; upgrade the plugin.

### NODE-23 Fastify body and multipart limits (WEB-54 · P2)
- **Pitfall**: Global `bodyLimit` raised for one upload route; `@fastify/multipart` registered without `limits` (GHSA-27c6-mcxv-x3fh); `request.file()` streams consumed into memory with `toBuffer()`.
- **Fix**: Keep the default `bodyLimit` (1 MiB) globally and raise it per route; `register(multipart, { limits: { fileSize, files: 1, fields, parts } })`; stream to storage and check `file.file.truncated`.

Source: GHSA advisories cited above (NestJS, body-parser, multer, path-to-regexp, Fastify, @fastify/static); Fastify docs (Hooks, Encapsulation, Server `trustProxy`); cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md, CLIENT-SIDE.md; affaan-m/ECC@b38be6a7 skills/security-review; Express official Security Best Practices; NestJS docs Validation / Guards; OWASP Node.js Cheat Sheet.
