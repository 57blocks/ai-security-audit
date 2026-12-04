# Next.js / React / React Router pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### NEXT-01 Server Action without authorization (WEB-05 · P0)
- **Pitfall**: A function exported under `'use server'` is a **public POST endpoint** that anyone can call with arbitrary arguments; the AI assumes "it is only called from my page" and skips checks. A `userId` in the arguments can also be forged. Action IDs are not secrets: they can be enumerated from static chunks (GHSA-955p-x3mx-jcvp), so an "unused" or "unguessable" action is still reachable.
- **Fix**: Get the session and authorize on the first line of every action; validate arguments with zod.
  ```ts
  'use server';
  export async function deletePost(id: string) {
    const session = await auth(); if (!session) throw new Error('unauthorized');
    await db.post.delete({ where: { id, authorId: session.user.id } });
  }
  ```

### NEXT-02 Authorization only in middleware / `proxy.ts` (WEB-102/05 · P0)
- **Pitfall**: `middleware.ts` (renamed `proxy.ts` in Next.js 16) is never an auth boundary. Its `matcher` is written for page paths and misses transport variants (`.rsc` and segment-prefetch requests, `/_next/data/<build>/….json`, i18n prefixes); it often only does `decodeJwt`. CVE-2025-29927 (GHSA-f82v-jwr5-mffw, `x-middleware-subrequest`) was followed by five more middleware bypasses in 2026 (GHSA-267c-6grr-h53f, GHSA-26hh-7cqf-hhc6, GHSA-492v-c6pp-mqqv, GHSA-36qx-fr4f-26g5, GHSA-6gpp-xcg3-4w24), so upgrading alone has not been a durable fix.
- **Fix**: Use middleware/proxy only for redirect UX. Re-check the session and the object's ownership in the data layer — route handlers, server actions, and the server-side data fetchers used by pages and layouts (a `verifySession()` in a `server-only` DAL). Upgrade Next.js as well, but rate the finding on whether the data layer checks, not on the version.

### NEXT-03 Route Handler `app/api/**/route.ts` without authorization or with IDOR (WEB-02 · P0)
- **Pitfall**: `GET(req, { params })` directly calls `db.x.findUnique({ where: { id: params.id } })`.
- **Fix**: `const s = await auth()` + include `userId: s.user.id` in the query.

### NEXT-04 `NEXT_PUBLIC_` prefix leaks secrets (WEB-33 · P0)
- **Pitfall**: Adding the `NEXT_PUBLIC_` prefix to `OPENAI_API_KEY`, `STRIPE_SECRET_KEY`, `SUPABASE_SERVICE_ROLE_KEY` to use them in client components inlines them into the JS at build time.
- **Fix**: Read secrets only on the server; add `import 'server-only'` to server modules so an accidental client import fails the build.

### NEXT-05 Server Component passes whole objects to client components (WEB-07 · P1)
- **Pitfall**: `<Profile user={user} />` serializes an ORM object containing `passwordHash`, `email` into the RSC payload, visible in the page source.
- **Fix**: Pass only the needed fields; use DTOs; optionally mark sensitive objects with React `experimental_taintObjectReference`.

### NEXT-06 `dangerouslySetInnerHTML` rendering Markdown/rich text (WEB-29 · P1)
- **Pitfall**: `marked(content)` output injected directly; `react-markdown` with `rehype-raw` but no `rehype-sanitize`.
- **Fix**: `DOMPurify.sanitize()`; or `react-markdown` defaults (no raw HTML) + `rehype-sanitize`.

### NEXT-07 `href` / `router.push` with user URLs (WEB-30/17 · P1/P2)
- **Pitfall**: `<a href={profile.website}>` allows `javascript:`; `router.push(searchParams.get('callbackUrl'))` is an open redirect.
- **Fix**: Protocol allowlist; callback URLs only as same-site relative paths (excluding `//`).

### NEXT-08 `next/image` remote patterns and image-proxy SSRF (WEB-37 · P1)
- **Pitfall**: `images.remotePatterns: [{ hostname: '**' }]` turns `/_next/image?url=` into an open proxy; a hand-written `/api/proxy?url=` calls `fetch` directly.
- **Fix**: Exact domains in `remotePatterns`; hand-written proxies block private networks per WEB-37.

### NEXT-09 CSRF and CORS for Server Actions / Route Handlers (WEB-34/35 · P1)
- **Pitfall**: The built-in Server Action Origin check had holes: `Origin: null` (sent by sandboxed iframes) was treated as "no Origin" and allowed (GHSA-mq59-m269-xvcx), and on custom servers without a pinned `Host`, a client-controlled `Host`/`X-Forwarded-Host` steered Server Action forwards/redirects to another host and could expose internal values that weaken middleware checks (GHSA-89xv-2m56-2m9x). `serverActions.allowedOrigins` set to a wildcard; a hand-written route handler uses cookie auth and accepts cross-site POSTs, or manually reflects `Access-Control-Allow-Origin`.
- **Fix**: Upgrade; list only real domains in `allowedOrigins`; behind a custom server or proxy, pin `Host`/`X-Forwarded-Host` to the canonical value at the proxy. Cookie-authenticated route handlers check `Origin` against an allowlist and reject `null` and a missing Origin on state-changing requests; `SameSite=Lax` cookies as a second layer.

### NEXT-10 Caching leaks data across users (WEB-64/03 · P1)
- **Pitfall**: Default `fetch` caching / `unstable_cache` / `revalidate` caches user-specific data with a key that does not include the user; a CDN caches personalized pages. A `'use cache'` / `unstable_cache` function that reads anything not in its arguments (cookies, headers, draft mode, tenant, a root param) caches one user's result for everyone; the framework itself omitted a root param from the key and leaked Draft Mode content (GHSA-h694-7cp9-m8p3, GHSA-3w37-wq28-93x7), and confused POST `fetch` responses (GHSA-68g3-v927-f742).
- **Fix**: Set `cache: 'no-store'` on session-dependent fetches, or use `cookies()` to make the route dynamic; pass the user/tenant id as an explicit argument to cached functions so it is part of the key; never read cookies/headers inside them.

### NEXT-11 Auth.js / NextAuth configuration (WEB-10/14/93 · P0/P1)
- **Pitfall**: `AUTH_SECRET` missing or hardcoded; `allowDangerousEmailAccountLinking: true`; `callbacks.session` exposes `accessToken` to the client. On misconfiguration `req.auth` was populated with an error object, so `if (req.auth)` / `if (session)` passed (GHSA-8fpg-xm3f-6cx3); `getToken()` threw on a malformed bearer and error paths continued (GHSA-xmf8-cvqr-rfgj). With several providers, state/PKCE was not bound to the provider (GHSA-x445-f3h2-j279).
- **Fix**: A random `AUTH_SECRET`; enable account linking only when the IdP guarantees verified emails; the session callback returns only the necessary fields; check `session?.user?.id` (a concrete field), not truthiness, and make every auth error path deny; upgrade.

### NEXT-12 React stores tokens on the client (WEB-13 · P2)
- **Pitfall**: `localStorage.setItem('token', ...)`; any XSS can steal it.
- **Fix**: HttpOnly cookie sessions; if bearer tokens are required, keep them in memory with short lifetimes + a refresh cookie.

### NEXT-13 Production source maps and env leaks (WEB-59 · P2)
- **Pitfall**: `productionBrowserSourceMaps: true` exposes source and internal comments; the `env` config option inlines server variables.
- **Fix**: Disable them, or upload to the error-tracking platform without serving them publicly; never put secrets in `next.config`'s `env`.

### NEXT-14 Host and incoming headers forwarded on self-hosted servers (WEB-37/18 · P1)
- **Pitfall**: `NextResponse.next({ headers: request.headers })` or `NextResponse.rewrite(url, { headers: request.headers })` passes every client header (including `Host`, `x-middleware-*`) into the internal request (GHSA-4342-x723-ch2f); custom servers let a forged `Host` steer Server Action and WebSocket-upgrade requests to other hosts (GHSA-89xv-2m56-2m9x, GHSA-c4j6-fc7j-m34r).
- **Fix**: Build a new `Headers` with only the keys you add (`const h = new Headers(); h.set('x-user-id', id)`), and strip any inbound copy of them; pin `Host` at the reverse proxy; upgrade.

### NEXT-15 Dynamic hosts in `rewrites()` / `redirects()` (WEB-37/17 · P1)
- **Pitfall**: `destination: 'https://:sub.example.com/:path*'` or a destination host built from a path, query or `has` header value lets the caller choose the upstream (SSRF) or redirect target (GHSA-p9j2-gv94-2wf4); external rewrites to internal hosts also expose request smuggling (GHSA-ggv3-7p47-pfv8, WEB-62).
- **Fix**: Fixed hosts in every `destination`; map tenant/sub values through an allowlist in a route handler instead.

### NEXT-16 Version-gated RCE in RSC and image paths (WEB-55 · P0)
- **Pitfall**: Unauthenticated RCE in React Server Components Flight deserialization (CVE-2025-55182: GHSA-fv66-9v8q-g76r, GHSA-9qr9-h5gf-34mp) affects App Router apps regardless of app code: `react-server-dom-*` 19.0.0, 19.1.0–19.1.1 and 19.2.0; Next.js 15.0–16.0 before the per-minor fixes 15.0.5 / 15.1.9 / 15.2.6 / 15.3.6 / 15.4.8 / 15.5.7 / 16.0.7 (and 14.3 canaries); later RCEs: typed arrays returned from `'use cache'` (16.0–16.4.0, GHSA-673q-mjm6-r5xr), Windows-hosted servers (GHSA-p293-qw3h-jr36), sharp/libvips in the image optimizer (GHSA-2464-fhr4-w9xw, GHSA-2xp9-vwfh-vxw4).
- **Fix**: Read the lockfile's resolved `next`, `react-server-dom-*` and `sharp` versions and compare with each advisory (check the advisory for the fixed version on your release line); a vulnerable version is a P0 finding on its own. Do not raise `serverActions.bodySizeLimit` globally (many RSC/Action DoS advisories).

### NEXT-17 Secrets as literals inside Server Functions (WEB-42 · P1)
- **Pitfall**: `const KEY = 'sk_live_...'` or a token string inside a `'use server'` file or function; Server Function source could be disclosed to clients (GHSA-w37m-7fhw-fmv9, GHSA-925w-6v3x-g4j4).
- **Fix**: Read secrets from `process.env` at call time in a `server-only` module; rotate any literal that shipped.

### NEXT-18 CDN in front of self-hosted Next.js (WEB-63 · P1)
- **Pitfall**: A CDN that ignores the `RSC`, `Next-Router-State-Tree`, `Next-Router-Prefetch` headers caches an RSC payload as HTML or vice versa; the framework itself had repeated cache-poisoning bugs (missing `Vary`, SSG/ISR cross-user substitution, cached middleware redirects: GHSA-r2fc-ccr8-96c4, GHSA-mcj8-r9mp-w47p, GHSA-3g8h-86w9-wvmq and others).
- **Fix**: Make the CDN key on those headers (honour `Vary`) or bypass the cache for them; upgrade; keep personalized routes `private, no-store`.

### NEXT-19 CSP nonces and inline `<Script>` (WEB-31/29 · P1)
- **Pitfall**: The CSP nonce is read from an incoming request header instead of generated (GHSA-ffhc-5mcf-pf4q), so an attacker supplies it; user data interpolated into a `<Script strategy="beforeInteractive">` or inline script body (GHSA-gx5p-jg67-6x7h).
- **Fix**: Generate the nonce per response in middleware with `crypto.randomUUID()`/`crypto.getRandomValues` and pass it via a request header you set, overwriting any inbound one; pass user data as JSON in a `data-` attribute or props, not script text.

### NEXT-20 `generateStaticParams` and metadata routes are not access control (WEB-05 · P1)
- **Pitfall**: `dynamicParams = false` treated as "only these ids exist"; `opengraph-image`/`twitter-image`/`icon` routes for private resources render data without the page's auth check, and ignored `dynamicParams = false` (GHSA-f87g-xv8r-7p7x).
- **Fix**: Metadata image routes call the same `verifySession()` + ownership check as the page, or render only public fields.

### NEXT-21 `next/og` and SVG with user values (WEB-128 · P1)
- **Pitfall**: Request params rendered into `ImageResponse` SVG content, attributes or styles (RCE, GHSA-vcvr-r3jv-pc5j); `images.dangerouslyAllowSVG: true` serves user SVG from the app origin; `remotePatterns` pointing at a CDN/bucket whose subdomains or CNAMEs users control (GHSA-cjq9-62q9-8jv4 and related optimizer advisories; see NEXT-08).
- **Fix**: Upgrade; render user strings only as text children, length-limited; keep `dangerouslyAllowSVG` off (or with `contentDispositionType: 'attachment'` and a strict `contentSecurityPolicy`); `remotePatterns` only for hosts whose DNS you control.

### NEXT-22 `next dev` reachable from the network (WEB-43 · P1)
- **Pitfall**: Containers or preview environments running `next dev` on `0.0.0.0`; the dev server leaked source and data through cross-origin requests, its HMR WebSocket and dev MCP endpoint (GHSA-3h52-269p-cp9r, GHSA-39w2-rjm5-chcv, GHSA-jcc7-9wpm-mj36).
- **Fix**: Deploy `next build && next start` only; bind dev to localhost; set `allowedDevOrigins` narrowly.

### NEXT-23 Auth.js email sign-in to a look-alike address (WEB-99/15 · P0)
- **Pitfall**: Magic-link or reset email sent to the address as typed: Unicode-normalized `@` and quoted local parts delivered the link to an attacker-controlled mailbox while matching the victim's account (GHSA-7rqj-j65f-68wh, GHSA-5jpx-9hw9-2fx4).
- **Fix**: Upgrade; NFKC-normalize and strictly validate the email before lookup, and send the link only to the stored, canonical address of the account found.

## React Router (framework mode) / Remix

### NEXT-24 Each `loader` and `action` is its own public endpoint (WEB-05 · P0)
- **Pitfall**: Auth checked only in a parent route's `loader`; child loaders run in parallel and are fetchable directly (single-fetch `.data` requests, Remix `?_data=`), so they return data without the parent's check. Same for `action`s.
- **Fix**: Call `requireUser(request)` at the top of every `loader` and `action` that touches private data, and scope queries by that user.

### NEXT-25 CSRF on framework-mode actions (WEB-34 · P1)
- **Pitfall**: `action` handlers with cookie sessions had no built-in CSRF/Origin protection; RSC server actions likewise (GHSA-h5cw-625j-3rxh, GHSA-qwww-vcr4-c8h2, GHSA-84g9-w2xq-vcv6).
- **Fix**: Upgrade; session cookie `SameSite=Lax` (`createCookieSessionStorage({ cookie: { sameSite: 'lax', httpOnly: true, secure: true, secrets: [...] } })`); for sensitive actions check `Origin` against an allowlist (reject `null`) or use a CSRF token.

### NEXT-26 `redirect()`, `<Link>` and `navigate()` with user values (WEB-17/30 · P1)
- **Pitfall**: `redirect(url.searchParams.get('redirectTo'))`, `<Link to={userValue}>`, `navigate(userValue)`; `//evil`, `\evil` and `javascript:` values became open redirects or XSS (GHSA-2j2x-hqr9-3h42, GHSA-9jcx-v3wj-wh4m, GHSA-8646-j5j9-6r62 and others).
- **Fix**: Accept only paths starting with a single `/` and not `//` or `/\`; validate with `new URL(value, origin).origin === origin`; upgrade.

### NEXT-27 Prototype pollution has a gadget; keep the version current (WEB-28/55 · P1)
- **Pitfall**: turbo-stream decoding could invoke constructors when chained with an app prototype pollution, giving unauthenticated RCE (GHSA-49rj-9fvp-4h2h; related constructor injection in SSR error hydration, GHSA-337j-9hxr-rhxg), so any pollution in a framework-mode app is RCE-adjacent; SSR XSS and cache poisoning advisories also landed (GHSA-cpj6-fhp6-mr6j, GHSA-f22v-gfqf-p8f3 and others).
- **Fix**: Rate prototype pollution in these apps P1 (NODE-14 fixes); upgrade `react-router`/`@remix-run/*`; CDN keying per NEXT-18.

Source: Next.js official docs Data Security / Authentication / Server Actions security notes / Caching; React Router docs (Sessions, Single Fetch); GHSA advisories cited above (Next.js, React, Auth.js, React Router); anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "precedents: React"; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md.
