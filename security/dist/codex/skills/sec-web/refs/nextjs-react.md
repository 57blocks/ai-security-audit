# Next.js / React pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### NEXT-01 Server Action without authorization (WEB-05 · P0)
- **Pitfall**: A function exported under `'use server'` is a **public POST endpoint** that anyone can call with arbitrary arguments; the AI assumes "it is only called from my page" and skips checks. A `userId` in the arguments can also be forged.
- **Fix**: Get the session and authorize on the first line of every action; validate arguments with zod.
  ```ts
  'use server';
  export async function deletePost(id: string) {
    const session = await auth(); if (!session) throw new Error('unauthorized');
    await db.post.delete({ where: { id, authorId: session.user.id } });
  }
  ```

### NEXT-02 Authorization only in middleware (WEB-05 · P0)
- **Pitfall**: The `matcher` in `middleware.ts` misses paths; middleware runs on the Edge and only does `decodeJwt`; CVE-2025-29927 allowed bypassing middleware with the `x-middleware-subrequest` header (fixed in ≥ 15.2.3 / 14.2.25 and similar).
- **Fix**: Use middleware only for redirect UX; the data access layer (route handlers, server actions, server component data fetchers) verifies the session itself. Upgrade Next.js to a fixed version.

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
- **Pitfall**: Server Actions have built-in Origin checks, but `serverActions.allowedOrigins` is set to a wildcard; a hand-written route handler uses cookie auth and accepts cross-site POSTs, or manually reflects `Access-Control-Allow-Origin`.
- **Fix**: List only real domains in `allowedOrigins`; cookie-authenticated route handlers check the `Origin` header.

### NEXT-10 Caching leaks data across users (WEB-03 · P1)
- **Pitfall**: Default `fetch` caching / `unstable_cache` / `revalidate` caches user-specific data with a key that does not include the user; a CDN caches personalized pages.
- **Fix**: Set `cache: 'no-store'` on session-dependent fetches, or use `cookies()` to make the route dynamic; include the user/tenant in cache keys.

### NEXT-11 Auth.js / NextAuth configuration (WEB-10/14 · P0/P1)
- **Pitfall**: `AUTH_SECRET` missing or hardcoded; `allowDangerousEmailAccountLinking: true`; `callbacks.session` exposes `accessToken` to the client.
- **Fix**: A random `AUTH_SECRET`; enable account linking only when the IdP guarantees verified emails; the session callback returns only the necessary fields.

### NEXT-12 React stores tokens on the client (WEB-13 · P2)
- **Pitfall**: `localStorage.setItem('token', ...)`; any XSS can steal it.
- **Fix**: HttpOnly cookie sessions; if bearer tokens are required, keep them in memory with short lifetimes + a refresh cookie.

### NEXT-13 Production source maps and env leaks (WEB-59 · P2)
- **Pitfall**: `productionBrowserSourceMaps: true` exposes source and internal comments; the `env` config option inlines server variables.
- **Fix**: Disable them, or upload to the error-tracking platform without serving them publicly; never put secrets in `next.config`'s `env`.

Source: Next.js official docs Data Security / Authentication / Server Actions security notes; Next.js security advisory CVE-2025-29927; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "precedents: React"; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md.
