# Next.js (App Router) secure patterns

Pairs with the web cards: read the card first, then its section here. Covers route handlers, server actions, server components, middleware/proxy and Auth.js v5 on Next.js 15.

## access
Every server action, route handler and server-side data fetcher checks the session itself. Middleware (`middleware.ts`, `proxy.ts` in Next.js 16) is only for redirect UX.

One data-access layer, imported by everything that reads private data:
```ts
// lib/dal.ts
import 'server-only';
import { cache } from 'react';
import { redirect } from 'next/navigation';
import { auth } from '@/auth';

export type Actor = { id: string; tenantId: string; role: 'member' | 'admin' };

export const getActor = cache(async (): Promise<Actor | null> => {
  const session = await auth();
  const userId = session?.user?.id;                     // a concrete field, not `if (session)`
  if (!userId) return null;
  const u = await db.user.findUnique({ where: { id: userId }, select: { id: true, tenantId: true, role: true, disabledAt: true } });
  return u && !u.disabledAt ? { id: u.id, tenantId: u.tenantId, role: u.role } : null;
});

export async function requireActor(): Promise<Actor> {   // pages and layouts
  const a = await getActor();
  if (!a) redirect('/login');
  return a;
}
```
Server action: a public POST endpoint with attacker-chosen arguments.
```ts
'use server';
const Rename = z.object({ id: z.string().uuid(), title: z.string().min(1).max(200) }).strict();

export async function renamePost(input: unknown) {
  const actor = await getActor();
  if (!actor) throw new Error('unauthorized');
  const { id, title } = Rename.parse(input);
  const r = await db.post.updateMany({ where: { id, tenantId: actor.tenantId, authorId: actor.id }, data: { title } });
  if (r.count === 0) throw new Error('not_found');
  revalidatePath('/posts');
}
```
Route handler (Next.js 15: `params` is a Promise):
```ts
export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const actor = await getActor();
  if (!actor) return Response.json({ error: 'unauthorized' }, { status: 401 });
  const { id } = await params;
  const order = await db.order.findFirst({
    where: { id, tenantId: actor.tenantId, ...(actor.role === 'admin' ? {} : { userId: actor.id }) },
    select: { id: true, item: true, amountCents: true, status: true },
  });
  if (!order) return Response.json({ error: 'not_found' }, { status: 404 });
  return Response.json(order);
}
```
Server component: fetch through the DAL and pass only the fields the client component renders.
```tsx
const actor = await requireActor();
const user = await db.user.findUnique({ where: { id: actor.id }, select: { name: true, avatarUrl: true } });
return <Profile name={user!.name} avatarUrl={user!.avatarUrl} />;
```
Pitfalls
- A `'use server'` function without its own session check, or trusting a `userId` argument; action ids are enumerable (NEXT-01).
- Auth only in middleware/proxy, whose matcher misses `.rsc`, prefetch and `_next/data` variants (NEXT-02).
- `findUnique({ where: { id: params.id } })` in a route handler (NEXT-03).
- `opengraph-image` / metadata routes and `generateStaticParams` treated as access control (NEXT-20).
- Whole ORM objects passed as props into client components (NEXT-05).

## input
```ts
// Route handler body
const Body = z.object({
  itemId: z.string().uuid(),
  quantity: z.number().int().min(1).max(100),
}).strict();
const parsed = Body.safeParse(await req.json().catch(() => null));
if (!parsed.success) return Response.json({ error: 'invalid_input' }, { status: 400 });

// Server action bound to a <form action={...}>
export async function createPost(_prev: unknown, formData: FormData) {
  const actor = await getActor();
  if (!actor) return { error: 'unauthorized' };
  const parsed = z.object({ title: z.string().min(1).max(200), body: z.string().max(20_000) })
    .safeParse({ title: formData.get('title'), body: formData.get('body') });   // pick fields, never spread formData
  if (!parsed.success) return { error: 'invalid_input' };
  await db.post.create({ data: { ...parsed.data, authorId: actor.id, tenantId: actor.tenantId } });
}
```
`searchParams` values are `string | string[] | undefined`: parse them with the same schema before use.

Pitfalls
- Server action arguments typed in TypeScript but never validated at runtime; TypeScript types do not exist on the wire (NEXT-01).
- `serverActions.bodySizeLimit` raised globally instead of using a route handler for the one big upload (NEXT-16).
- `db.user.update({ data: Object.fromEntries(formData) })` writes `role` (WEB-04).

## query
```ts
// Prisma raw: tagged template only
await db.$queryRaw`SELECT id FROM orders WHERE tenant_id = ${actor.tenantId} AND status = ${status}`;
// Drizzle: query builder or the sql`` tag; never sql.raw(userValue)
await dbz.select().from(orders).where(and(eq(orders.tenantId, actor.tenantId), eq(orders.status, status)));

// Sort from searchParams through an allowlist
const SORT = new Map([['created', 'createdAt'], ['amount', 'amountCents']] as const);
const field = SORT.get(String(sp.sort)) ?? 'createdAt';
await db.order.findMany({ where: { tenantId: actor.tenantId }, orderBy: { [field]: sp.dir === 'asc' ? 'asc' : 'desc' }, take: 50 });
```
Pitfalls
- `$queryRawUnsafe`, `Prisma.raw()`, Drizzle `sql.raw()` with request values (NODE-08).
- A sort or column name from `searchParams` passed straight into `orderBy` or SQL (WEB-21).

## auth
```ts
// auth.ts (Auth.js v5)
export const { handlers, auth, signIn, signOut } = NextAuth({
  providers: [GitHub],                      // AUTH_SECRET and provider secrets come from env, no fallback
  session: { strategy: 'jwt', maxAge: 8 * 60 * 60 },
  callbacks: {
    jwt({ token, user }) { if (user?.id) token.sub = user.id; return token; },
    session({ session, token }) {
      session.user.id = token.sub!;         // only what the UI needs; no provider access tokens
      return session;
    },
  },
});
// app/api/auth/[...nextauth]/route.ts
export const { GET, POST } = handlers;
```
- Credentials provider: hash with argon2/bcrypt, rate-limit by account and IP, return the same error for unknown user and wrong password.
- Own session cookies (Next.js 15 `cookies()` is async):
```ts
(await cookies()).set('sid', token, { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: 8 * 3600 });
```
Pitfalls
- `AUTH_SECRET` hardcoded or missing; `allowDangerousEmailAccountLinking: true`; session callback exposing `accessToken`; `if (session)` passing on an error object (NEXT-11).
- Tokens in `localStorage` (NEXT-12).
- Magic links sent to the address as typed instead of the stored canonical address (NEXT-23).

## outbound
```ts
// Post-login redirect: same-site relative paths only
export function safeNext(v: string | null | undefined, fallback = '/') {
  if (!v || !v.startsWith('/') || v.startsWith('//') || v.startsWith('/\\')) return fallback;
  return v;
}
redirect(safeNext(searchParams.callbackUrl as string));

// next.config.ts: exact image hosts, fixed rewrite destinations
images: { remotePatterns: [{ protocol: 'https', hostname: 'cdn.example.com', pathname: '/uploads/**' }] },
async rewrites() { return [{ source: '/docs/:path*', destination: 'https://docs.example.com/:path*' }]; },

// Middleware adding a header for the app: pass request headers via `request:`, overwrite your own keys
const h = new Headers(request.headers);
h.delete('x-user-id');                                 // drop any client-sent copy before setting it
const res = NextResponse.next({ request: { headers: h } });   // never NextResponse.next({ headers: request.headers })
```
A route handler that fetches a user URL follows the fw-node outbound pattern (scheme allowlist, connect-time IP check, no redirects, timeout).

Pitfalls
- `<a href={profile.website}>` with `javascript:`; `router.push(searchParams.get('callbackUrl'))` (NEXT-07).
- `remotePatterns: [{ hostname: '**' }]` or a hand-written `/api/proxy?url=` (NEXT-08).
- `NextResponse.next({ headers: request.headers })` forwarding `Host` and `x-middleware-*` (NEXT-14).
- Rewrite/redirect destination hosts built from path, query or header values (NEXT-15).

## files
```ts
// app/api/uploads/route.ts
export async function POST(req: Request) {
  const actor = await getActor();
  if (!actor) return new Response(null, { status: 401 });
  const file = (await req.formData()).get('file');
  if (!(file instanceof File) || file.size > 5 * 1024 * 1024) return new Response(null, { status: 413 });
  const bytes = new Uint8Array(await file.arrayBuffer());
  const type = await fileTypeFromBuffer(bytes);                  // magic bytes, not file.type
  if (!type || !['image/png', 'image/jpeg'].includes(type.mime)) return new Response(null, { status: 415 });
  const key = crypto.randomUUID();
  await storage.put(`private/${key}`, bytes, type.mime);         // never under public/
  await db.file.create({ data: { key, ownerId: actor.id, tenantId: actor.tenantId, name: file.name.slice(0, 200) } });
  return Response.json({ id: key });
}

// Download: authorize, then stream with attachment headers
const f = await db.file.findFirst({ where: { key: id, tenantId: actor.tenantId } });
if (!f) return new Response(null, { status: 404 });
return new Response(await storage.stream(`private/${f.key}`), {
  headers: {
    'Content-Type': 'application/octet-stream',
    'Content-Disposition': `attachment; filename*=UTF-8''${encodeURIComponent(f.name)}`,
    'X-Content-Type-Options': 'nosniff',
  },
});
```
Pitfalls
- `images.dangerouslyAllowSVG: true` serving user SVG; user values rendered into `ImageResponse` SVG attributes (NEXT-21).
- Large uploads pushed through server actions by raising `bodySizeLimit` (NEXT-16).
- Paths built from the request (`path.join(dir, name)`) (WEB-38); uploads written into `public/` (WEB-39).

## money
```ts
'use server';
export async function checkout(input: unknown) {
  const actor = await getActor();
  if (!actor) throw new Error('unauthorized');
  const { itemId, quantity, requestId } = Checkout.parse(input);   // no price in the input; requestId: z.string().uuid() from the form
  const item = await db.item.findUniqueOrThrow({ where: { id: itemId } });
  const session = await stripe.checkout.sessions.create({
    mode: 'payment',
    line_items: [{ price: item.stripePriceId, quantity }],
    client_reference_id: actor.id,
    success_url: `${env.APP_URL}/orders/success`,
  }, { idempotencyKey: `checkout:${actor.id}:${requestId}` });
  redirect(session.url!);
}

// app/api/webhooks/stripe/route.ts
export async function POST(req: Request) {
  const body = await req.text();                                   // raw body for the signature
  let event: Stripe.Event;
  try { event = stripe.webhooks.constructEvent(body, req.headers.get('stripe-signature')!, env.STRIPE_WEBHOOK_SECRET); }
  catch { return new Response(null, { status: 400 }); }
  const fresh = await db.processedEvent.createMany({ data: [{ id: event.id }], skipDuplicates: true });
  if (fresh.count === 1) await handle(event);                      // replays are no-ops
  return new Response(null, { status: 200 });
}
```
Pitfalls
- Price, total or discount passed as a server action argument (WEB-48).
- Webhook parsed with `req.json()` before verification, or not verified (WEB-50); no event-id dedupe (WEB-51).

## browser
```ts
// middleware.ts: per-response CSP nonce, generated here, never read from the request
export function middleware(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString('base64');
  const csp = [
    `default-src 'self'`, `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'`, `object-src 'none'`,
    `base-uri 'self'`, `frame-ancestors 'none'`, `form-action 'self'`,
  ].join('; ');
  const h = new Headers(request.headers);
  h.set('x-nonce', nonce);                                          // overwrites any inbound value
  const res = NextResponse.next({ request: { headers: h } });
  res.headers.set('Content-Security-Policy', csp);
  return res;
}
```
```tsx
// Rich text: sanitize; Markdown: react-markdown without rehype-raw, or with rehype-sanitize
<div dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(html) }} />

// User links: allow http(s) only
const safeHref = (u: string) => { try { return ['http:', 'https:'].includes(new URL(u).protocol) ? u : undefined; } catch { return undefined; } };
```
- `next.config.ts`: `experimental.serverActions.allowedOrigins` lists only real domains (no wildcards).
- Cookie-authenticated route handlers with state changes check `Origin` against an allowlist and reject `null` and missing.
- Session-dependent `fetch` uses `cache: 'no-store'`; cached functions (`'use cache'`, `unstable_cache`) take the user/tenant id as an argument and never read `cookies()`/`headers()` inside.

Pitfalls
- `marked(content)` into `dangerouslySetInnerHTML`; `rehype-raw` without `rehype-sanitize` (NEXT-06).
- Wildcard `allowedOrigins`; route handlers reflecting `Access-Control-Allow-Origin` (NEXT-09).
- Per-user data cached under a key without the user (NEXT-10); CDN not keyed on `RSC` headers (NEXT-18).
- CSP nonce read from a request header; user data inside inline `<Script>` text (NEXT-19).

## interpreters
Same rules as Node: `execFile` with an argument array, no `eval`/`new Function`/`vm` on user input, no user-authored templates, safe YAML/XML parsing.
- Server actions and route handlers that shell out run on the Node runtime and never pass request strings to a shell (NODE-07).
- Any prototype pollution in an RSC app is close to code execution; parse with schemas and reject `__proto__` keys (NEXT-27, NODE-14).
- Keep `next`, `react-server-dom-*` and `sharp` on patched versions; the Flight protocol itself had unauthenticated RCE (NEXT-16).

## config
```ts
// lib/env.ts
import 'server-only';
export const env = z.object({
  DATABASE_URL: z.string().url(),
  AUTH_SECRET: z.string().min(32),
  STRIPE_WEBHOOK_SECRET: z.string().startsWith('whsec_'),
  APP_URL: z.string().url(),
}).parse(process.env);
```
- Secrets are read only in `server-only` modules; only truly public values get the `NEXT_PUBLIC_` prefix.
- `error.tsx` shows a generic message and `error.digest`; route handlers catch and return `{ error: 'internal_error' }` with 500, logging details on the server.
- Production runs `next build && next start`; `productionBrowserSourceMaps` stays off.

Pitfalls
- `NEXT_PUBLIC_STRIPE_SECRET_KEY` and friends inlined into the client bundle (NEXT-04).
- Source maps served publicly; secrets in `next.config` `env` (NEXT-13).
- Key literals inside `'use server'` files (NEXT-17).
- `next dev` reachable on `0.0.0.0` in containers or previews (NEXT-22).
