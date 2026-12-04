# Node (Express, NestJS, Fastify) secure patterns

Pairs with the web cards: read the card first, then its section here.

## access
NestJS: authenticate and authorize globally, opt out per route with a reviewed `@Public()`.
```ts
// auth/public.decorator.ts
export const IS_PUBLIC = 'isPublic';
export const Public = () => SetMetadata(IS_PUBLIC, true);

// auth/jwt-auth.guard.ts
@Injectable()
export class JwtAuthGuard implements CanActivate {
  constructor(private reflector: Reflector, private jwt: JwtService) {}
  async canActivate(ctx: ExecutionContext): Promise<boolean> {
    const isPublic = this.reflector.getAllAndOverride<boolean>(IS_PUBLIC, [ctx.getHandler(), ctx.getClass()]);
    if (isPublic) return true;
    const req = ctx.switchToHttp().getRequest();
    const token = req.headers.authorization?.match(/^Bearer (.+)$/)?.[1];
    if (!token) throw new UnauthorizedException();
    try {
      req.user = await this.jwt.verifyAsync(token, { algorithms: ['HS256'], issuer: ISS, audience: AUD });
    } catch {
      throw new UnauthorizedException();
    }
    return true;
  }
}

// app.module.ts: every controller, including ones added later, is covered
providers: [
  { provide: APP_GUARD, useClass: JwtAuthGuard },
  { provide: APP_GUARD, useClass: RolesGuard },
],
```
Express: mount authentication on the router, not on each handler.
```js
const api = express.Router();
api.use(requireAuth);                       // sets req.actor = { id, tenantId, role } from the session
api.get('/orders/:id', requirePerm('orders.read'), getOrder);
app.use('/api', api);
app.use('/public', publicRouter);           // public: marketing pages and health only
```
Fastify: one root `onRequest` hook, wrapped in `fastify-plugin` so it is not encapsulated.
```js
export default fp(async (app) => {
  app.addHook('onRequest', async (req) => {
    if (req.routeOptions.config?.public) return;   // explicit, reviewed exception
    await req.jwtVerify();                         // @fastify/jwt; throws 401
  });
});
app.get('/health', { config: { public: true } }, async () => ({ ok: true }));
```
Object-level check inside the query (Prisma shown; same shape for TypeORM, Drizzle, Knex):
```ts
const order = await prisma.order.findFirst({
  where: { id, tenantId: actor.tenantId, ...(actor.role === 'admin' ? {} : { userId: actor.id }) },
  select: { id: true, item: true, amountCents: true, status: true, createdAt: true },
});
if (!order) throw new NotFoundException();
```
Pitfalls
- `@UseGuards()` added controller by controller, and `@Public()` copied onto sensitive routes (NODE-10).
- Fastify auth registered as a `preHandler` inside one plugin, so sibling plugins and not-found paths skip it (NODE-20).
- Socket.IO `connection` without token verification, and `socket.join(roomId)` without a membership check (NODE-15).
- Fetch by id, then compare owner afterwards on one path only (WEB-02); `tenantId` taken from the body or a header (WEB-01).

## input
NestJS: one global pipe that strips and rejects unknown fields; DTOs list only client-owned fields.
```ts
app.useGlobalPipes(new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true }));

export class CreateOrderDto {
  @IsUUID() itemId: string;
  @IsInt() @Min(1) @Max(100) quantity: number;
  @IsOptional() @IsString() @MaxLength(500) note?: string;
  // no price, userId, tenantId, status: the server sets them
}
```
Express: parse with zod `.strict()` and use only the parsed value.
```ts
const CreateOrder = z.object({
  itemId: z.string().uuid(),
  quantity: z.number().int().min(1).max(100),
  note: z.string().max(500).optional(),
}).strict();

const parsed = CreateOrder.safeParse(req.body);
if (!parsed.success) return res.status(400).json({ error: 'invalid_input' });
await prisma.order.create({ data: { ...parsed.data, userId: actor.id, tenantId: actor.tenantId } });
```
Body and query parsing:
```js
app.use(express.json({ limit: 100 * 1024 }));     // a number, not an env string that might not parse
app.set('query parser', 'simple');                 // Express 4; Express 5 already defaults to simple
```
Fastify: `schema.body` with `additionalProperties: false` rejects extra fields, but re-check bounds that guard money or authorization in the service.

Pitfalls
- Default `ValidationPipe` keeps unknown fields; `Object.assign(entity, dto)` then writes `role` (NODE-09).
- `?password[$ne]=x` arrives as an object from the extended query parser (NODE-04).
- Global `bodyParser.json({ limit: '50mb' })` raised for one upload route; unparseable `limit` strings (NODE-12).
- `merge(defaults, req.body)` or `lodash.set(obj, req.body.path, v)` pollutes the prototype (NODE-14).
- Fastify JSON Schema treated as the only gate for role enums or ownership ids (NODE-19).

## query
```ts
// Prisma raw: tagged template only; values become parameters
const rows = await prisma.$queryRaw`SELECT id, total FROM orders WHERE tenant_id = ${actor.tenantId} AND status = ${status}`;

// TypeORM
repo.createQueryBuilder('o').where('o.tenantId = :t AND o.status = :s', { t: actor.tenantId, s: status });

// Sequelize
sequelize.query('SELECT * FROM orders WHERE tenant_id = :t', { replacements: { t: actor.tenantId }, type: QueryTypes.SELECT });

// Sort and column names: map through an allowlist (a Map, so "__proto__" or "constructor" cannot hit)
const SORT = new Map([['created', 'createdAt'], ['amount', 'amountCents']]);
const field = SORT.get(String(req.query.sort)) ?? 'createdAt';
const dir = req.query.dir === 'asc' ? 'asc' : 'desc';
await prisma.order.findMany({ where: { tenantId: actor.tenantId }, orderBy: { [field]: dir }, take: 50 });

// Mongo: force strings, and let mongoose strip operators from filters
mongoose.set('sanitizeFilter', true);
await User.findOne({ email: String(email) });
```
Pitfalls
- `$queryRawUnsafe`, `$executeRawUnsafe`, `Prisma.raw()`, TypeORM `` .where(`x = '${v}'`) ``, Sequelize `literal()` (NODE-08).
- Request objects spread into Mongo filters: `find(req.body)`, `{ $where: ... }` (NODE-04).
- `orderBy: req.query.sort` or a column name concatenated into SQL (WEB-21).

## auth
```ts
// JWT: verify, pin the algorithm, check issuer and audience
const claims = jwt.verify(token, KEY, { algorithms: ['HS256'], issuer: ISS, audience: AUD });
// jose: await jwtVerify(token, publicKey, { algorithms: ['RS256'], issuer: ISS, audience: AUD });

// Passwords
const hash = await argon2.hash(password);                // argon2 package (or bcrypt, cost >= 12)
const ok = await argon2.verify(user.passwordHash, password);

// express-session
app.use(session({
  store: new RedisStore({ client: redis }),             // never MemoryStore in production
  secret: requiredEnv('SESSION_SECRET'),
  name: '__Host-sid',
  resave: false,
  saveUninitialized: false,
  cookie: { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: 8 * 3600 * 1000 },
}));

// New session id on login, destroy on logout
req.session.regenerate((err) => {
  if (err) return next(err);
  req.session.userId = user.id;
  res.json({ ok: true });
});

// Rate-limit login/OTP by a client IP you can trust
app.set('trust proxy', ['10.0.0.0/8']);                 // the proxy CIDR, never true
app.post('/login', rateLimit({ windowMs: 15 * 60 * 1000, limit: 10 }), login);
```
Pitfalls
- `jwt.decode()` / `jose.decodeJwt()` used to "get the user id first" (NODE-01).
- `secret: 'keyboard cat'`, MemoryStore, `cookie.secure` off, no `regenerate()` on login (NODE-11).
- `trust proxy: true` or a hop count while the app port is reachable directly, so `req.ip` is client-chosen (NODE-05).
- Fastify `trustProxy: true`; reset links built from `request.hostname` instead of a configured base URL (NODE-21).

## outbound
Fetching a user-influenced URL: allow the scheme, check every resolved address at connect time, no redirects, a timeout and a size cap.
```ts
import dns from 'node:dns';
import net from 'node:net';
import https from 'node:https';

const blocked = new net.BlockList();
for (const [a, p] of [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8],
                      ['169.254.0.0', 16], ['172.16.0.0', 12], ['192.168.0.0', 16]]) blocked.addSubnet(a, p, 'ipv4');
for (const [a, p] of [['::', 128], ['::1', 128], ['::ffff:0:0', 96], ['fc00::', 7], ['fe80::', 10]]) blocked.addSubnet(a, p, 'ipv6');

function safeLookup(host, opts, cb) {
  dns.lookup(host, { ...opts, all: true }, (err, addrs) => {
    if (err) return cb(err);
    if (addrs.some((a) => blocked.check(a.address, a.family === 6 ? 'ipv6' : 'ipv4'))) return cb(new Error('blocked_address'));
    opts.all ? cb(null, addrs) : cb(null, addrs[0].address, addrs[0].family);
  });
}
const agent = new https.Agent({ lookup: safeLookup });   // the check runs on the address actually dialed

const u = new URL(input);
if (u.protocol !== 'https:') throw new BadRequest();
const res = await axios.get(u.toString(), { httpsAgent: agent, maxRedirects: 0, timeout: 5000, maxContentLength: 2e6 });
```
Redirects to user-supplied targets: same-site relative paths only.
```ts
const next = String(req.query.next ?? '/');
res.redirect(next.startsWith('/') && !next.startsWith('//') && !next.startsWith('/\\') ? next : '/');
```
Pitfalls
- Absolute links (reset, invite) built from `Host` / `X-Forwarded-Host`; use a configured base URL (NODE-21).
- Host checked once, then the client follows a redirect or re-resolves DNS to `169.254.169.254` (WEB-37).
- `res.redirect(req.query.returnTo)` (WEB-17).

## files
```js
// Upload: route-level multer, generated names, hard limits, then check the bytes
const upload = multer({
  storage: multer.diskStorage({ destination: UPLOAD_TMP, filename: (_req, _f, cb) => cb(null, crypto.randomUUID()) }),
  limits: { fileSize: 5 * 1024 * 1024, files: 1, fields: 10, fieldSize: 1024, parts: 12 },
});
router.post('/avatars', upload.single('avatar'), async (req, res) => {
  const type = await fileTypeFromFile(req.file.path);           // file-type: magic bytes, not Content-Type
  if (!type || !['image/png', 'image/jpeg'].includes(type.mime)) return res.status(415).end();
  if ((await fs.stat(req.file.path)).size > 5 * 1024 * 1024) return res.status(413).end();
  // move to private storage under req.file.filename; save original name only as metadata
});

// Download: authorize, look up by id, serve from a fixed root
router.get('/files/:id', async (req, res) => {
  const f = await prisma.file.findFirst({ where: { id: req.params.id, tenantId: req.actor.tenantId } });
  if (!f) return res.status(404).end();
  res.attachment(f.originalName);
  res.sendFile(f.storageKey, { root: PRIVATE_DIR, headers: { 'X-Content-Type-Options': 'nosniff' } });
});

app.use(express.static(path.join(__dirname, 'public')));     // only the public build directory
```
Fastify: keep `@fastify/multipart` `limits` set, stream to storage and check `file.file.truncated`; private files are served by `reply.sendFile(key, PRIVATE_DIR)` after the ownership check, never from the static root.

Pitfalls
- `res.sendFile(path.join(dir, req.params.name))`; `express.static('.')` exposing `.env` and `.git` (NODE-06).
- `app.use(multer().any())` or multer without `limits` (NODE-12); `@fastify/multipart` without limits, `toBuffer()` on big files (NODE-23).
- NestJS `FileTypeValidator` trusting the client MIME type (NODE-16).
- Private files under `@fastify/static` "protected" by a route guard (NODE-22).

## money
```ts
// Price comes from the database; the balance change is one conditional statement
const item = await prisma.item.findUniqueOrThrow({ where: { id: dto.itemId } });
const total = item.priceCents * dto.quantity;            // integer cents
await prisma.$transaction(async (tx) => {
  const r = await tx.wallet.updateMany({
    where: { userId: actor.id, balanceCents: { gte: total } },
    data: { balanceCents: { decrement: total } },
  });
  if (r.count !== 1) throw new ConflictException('insufficient_funds');
  await tx.order.create({ data: { userId: actor.id, itemId: item.id, quantity: dto.quantity, totalCents: total } });
});

// Webhook: raw body, signature check, idempotent on the provider event id
app.post('/webhooks/stripe', express.raw({ type: 'application/json' }), async (req, res) => {   // before app.use(express.json())
  let event;
  try { event = stripe.webhooks.constructEvent(req.body, req.headers['stripe-signature'], WEBHOOK_SECRET); }
  catch { return res.status(400).end(); }
  try { await prisma.processedEvent.create({ data: { id: event.id } }); }   // unique id: a replay fails here
  catch { return res.status(200).end(); }
  await handle(event);                                                     // re-fetch the payment state from the API
  res.status(200).end();
});
```
NestJS: `NestFactory.create(AppModule, { rawBody: true })`, then verify with `req.rawBody`.

Pitfalls
- Amount, price or currency read from the body (WEB-48); read-check-write without a transaction or conditional update (WEB-49).
- Webhook parsed by `express.json()` first, so the signature cannot be checked, or not checked at all (WEB-50).
- Floats for money; negative quantities accepted (WEB-53).

## browser
```js
app.use(helmet());                                           // CSP, nosniff, frame-ancestors, HSTS
app.use(cors({ origin: config.corsOrigins, credentials: true }));   // an exact array from config
// NestJS: app.enableCors({ origin: config.corsOrigins, credentials: true }); Fastify: @fastify/cors with the same array

// Cookie-authenticated state changes: SameSite=Lax cookies plus an Origin check
const ALLOWED = new Set(config.appOrigins);
app.use((req, res, next) => {
  if (['GET', 'HEAD', 'OPTIONS'].includes(req.method)) return next();
  const origin = req.get('origin');
  if (!origin || !ALLOWED.has(origin)) return res.status(403).json({ error: 'bad_origin' });
  next();
});

// Socket.IO: verify on handshake, check membership before join
io.use((socket, next) => verifyToken(socket.handshake.auth.token).then((u) => { socket.data.user = u; next(); }, () => next(new Error('unauthorized'))));
```
Templates escape by default: EJS `<%= %>` (not `<%-`), Handlebars `{{ }}` (not `{{{ }}}`), Pug `#{}` (not `!{}`). Rich text goes through `sanitize-html` or DOMPurify with an allowlist.

Pitfalls
- `cors()` with no arguments, `origin: true, credentials: true`, `enableCors({ origin: true })` (NODE-03).
- Socket.IO `cors: { origin: '*' }` with cookie auth (NODE-15).
- Cookie session without CSRF or Origin checks on POST/PUT/DELETE (WEB-34).

## interpreters
```js
execFile('git', ['clone', '--', url], { timeout: 60_000 }, cb);   // no shell; "--" ends options
// after checking url is https:// so it cannot be "--upload-pack=..."

const data = yaml.load(text);              // js-yaml 4: load is the safe schema
const cfg = JSON.parse(body);              // then parse with a zod schema
```
- No `eval`, `new Function`, `vm.runInNewContext` on user input; user scripts run in a separate process or container (`isolated-vm` with limits) (NODE-13).
- Never render a user-authored template string (`ejs.render(userText)`, `Handlebars.compile(userText)`) (WEB-24).
- Reject `__proto__`, `constructor`, `prototype` keys in any path-based setter; start Node with `--disable-proto=delete` (NODE-14).
- XML: use a parser that does not resolve external entities; with libxmljs never pass `noent: true` (WEB-27).

Pitfalls
- `` exec(`convert ${file}`) ``, `spawn(cmd, { shell: true })` (NODE-07).
- NestJS `@Sse()` events carrying user CR/LF in `id`/`type` (NODE-18).

## config
```ts
// Fail at startup on missing config; no fallbacks
const Env = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']),
  DATABASE_URL: z.string().url(),
  SESSION_SECRET: z.string().min(32),
});
export const env = Env.parse(process.env);

// Final error handler: generic body, details to the log
app.use((err, req, res, next) => {
  if (res.headersSent) return next(err);
  const status = Number.isInteger(err.status) && err.status >= 400 && err.status < 500 ? err.status : 500;
  if (status === 500) logger.error({ err, path: req.path }, 'unhandled');
  res.status(status).json({ error: status === 500 ? 'internal_error' : 'bad_request' });
});

const logger = pino({ redact: ['req.headers.authorization', 'req.headers.cookie', '*.password', '*.token'] });
```
Express 4: async handler errors do not reach this handler; use Express 5 or `express-async-errors`. NestJS: the built-in filter already returns a generic 500; a custom filter must not echo `exception.message` for non-`HttpException` errors.

Pitfalls
- Running without `NODE_ENV=production`, so the default handler prints stacks; Express 4 async errors hanging or crashing (NODE-02).
- Route patterns like `/:a-:b` or several wildcards compiling to backtracking regexes (NODE-17).
- `process.env.X || 'dev-secret'`, `.env` committed (WEB-42); whole request bodies logged (WEB-56).
