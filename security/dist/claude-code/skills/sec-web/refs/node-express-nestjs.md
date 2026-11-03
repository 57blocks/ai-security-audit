# Node.js / Express / NestJS pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### NODE-01 Using `jwt.decode` for authentication (WEB-08 · P0)
- **Pitfall**: `jsonwebtoken`'s `decode()` does not verify the signature; the AI often uses it to "just get the userId first". The same applies to `jose.decodeJwt`.
- **Fix**: `jwt.verify(token, key, { algorithms: ['HS256'], audience, issuer })`; `jose.jwtVerify(token, key, { algorithms: ['RS256'] })`.

### NODE-02 Async errors before Express 5 and the default error page (WEB-43 · P2)
- **Pitfall**: In Express 4, errors thrown by async handlers do not reach error middleware (the request hangs or the process crashes); the default error handler returns stack traces when `NODE_ENV` is not `production`.
- **Fix**: Production must set `NODE_ENV=production`; register a final error middleware that returns a generic message; on Express 4 use `express-async-errors` or a wrapper.

### NODE-03 `cors()` defaults and reflected origins (WEB-35 · P1)
- **Pitfall**: `cors()` with no arguments = `*`; `cors({ origin: true, credentials: true })` = reflect any origin with cookies. Same for NestJS `app.enableCors({ origin: true, credentials: true })`.
- **Fix**: Set `origin` to an exact array or a check function `(o, cb) => cb(null, ALLOW.has(o))`.

### NODE-04 `qs` parses objects, causing NoSQL injection (WEB-22 · P0)
- **Pitfall**: `?password[$ne]=x` is parsed into an object by `express.urlencoded({ extended: true })`/the default query parser and goes straight into a Mongo query.
- **Fix**: Force `string` with zod/class-validator; `mongoose.set('sanitizeFilter', true)`; or `app.set('query parser', 'simple')`.

### NODE-05 `trust proxy` set to `true` (WEB-18 · P1)
- **Pitfall**: `req.ip` becomes the client-forgeable leftmost `X-Forwarded-For` value, defeating rate limiting and IP allowlists.
- **Fix**: `app.set('trust proxy', 1)` (exact hop count) or the proxy subnet.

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

### NODE-13 `vm` / `vm2` are not sandboxes (WEB-25 · P0)
- **Pitfall**: Running user scripts with `vm.runInNewContext`; `vm2` is unmaintained and has escapes.
- **Fix**: Do not execute user code; if you must, use a separate process/container + `isolated-vm`, with resource limits.

### NODE-14 Prototype pollution (WEB-28 · P1/P2)
- **Pitfall**: Hand-written `merge(defaults, req.body)`; `lodash.set(obj, req.body.path, v)`.
- **Fix**: Reject `__proto__`/`constructor`/`prototype`; use objects produced by schema parsing; start Node with `--disable-proto=delete`.

### NODE-15 Socket.IO authentication and room authorization (WEB-36 · P1)
- **Pitfall**: `io.on('connection')` does not verify the token; `socket.join(data.roomId)` does not check membership; `cors: { origin: '*' }` + cookie auth.
- **Fix**: `io.use((socket, next) => verify(socket.handshake.auth.token))`; check the membership table before joining.

Source: cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md, CLIENT-SIDE.md; affaan-m/ECC@b38be6a7 skills/security-review; Express official Security Best Practices; NestJS docs Validation / Guards; OWASP Node.js Cheat Sheet.
