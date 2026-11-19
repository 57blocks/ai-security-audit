# sec-web items: XSS, frontend, CSRF, CORS and WebSocket

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### D. XSS and frontend


### WEB-29 XSS: raw HTML sinks, output context and DOM sources · default P1 (stored XSS that can hijack sessions; reflected P2)
- **What to look for**: `dangerouslySetInnerHTML`, `v-html`, `[innerHTML]`/`bypassSecurityTrustHtml`, `el.innerHTML =`, `document.write`, jQuery `.html()`, Jinja `|safe`/`Markup()`, Django `mark_safe`, Blade `{!! !!}`, Thymeleaf `th:utext`, Go `template.HTML(x)`; Markdown rendering with raw HTML enabled; server-side string concatenation of HTML emails/pages (`String.format("<link href=\"%s\">", v)`, `"<meta content=\"" + v + "\">"`).
- **Output context**: HTML-escaping is wrong or insufficient inside `<script>` blocks, `on*=` handlers, unquoted attributes, JS template literals, `<style>`/`style=`, and URL attributes (see WEB-30). `JSON.stringify(data)` written into an inline `<script>` needs `<`, `>` , `&`, U+2028/2029 escaped (`</script>` breaks out) — use the framework's JSON-in-script helper (`json_script`, `serialize-javascript`, `htmlsafe_json_dumps`).
- **DOM sources and sinks**: `location.hash/search`, `document.referrer`, `window.name`, `localStorage`/`sessionStorage`, message data (WEB-32) flowing into `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `Range.createContextualFragment`, `eval`/`setTimeout(string)`, jQuery `$(location.hash)`/`$(userString)` (selector parsed as HTML).
- **mXSS / sanitizer misuse**: HTML modified, concatenated or re-parsed after sanitizing; server-side DOMPurify on jsdom/happy-dom without matching the browser parser; sanitizer allowlists permitting `<style>`, `<svg>`, `<math>`, `<noscript>`, `<template>`; `bleach`/`sanitize-html` configs adding `on*`/`style`.
  Error paths are sinks too: 404, 400 and validation responses, plain-string error bodies served as `text/html` (Flask/Express default), and log or debug pages that echo the path, query or a route parameter.
- **How to confirm**: Store a canary like `"><b>xss-canary</b>` (or `<img src=x onerror=alert(1)>`) in a displayed field and check whether markup is rendered; for script context, check whether `</script>` survives into the page source.
- **False positives**: Ordinary React/Vue/Angular interpolation is escaped automatically; content comes from a trusted CMS admin and the business accepts this. "Admin-only input" is **not** a dismissal by itself: when lower-privileged admins/editors/tenant owners can set the value, or it renders to anonymous visitors, report it and say who can set it (rate P2 when the setter already has a documented raw-HTML injection feature).
- **Fix**:
  ```tsx
  import DOMPurify from 'isomorphic-dompurify';
  <div dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(html) }} />
  ```
  Encode for the actual context (attribute encoding for attributes, JS-string encoding in scripts); sanitize last, render immediately.
- **Source**: CWE-79, CWE-83, CWE-116; ASVS 5.0 1.2.1, 3.2.2; PortSwigger "DOM-based XSS", "Dangling markup"; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "precedents: React/Angular"; affaan-m/ECC@b38be6a7 skills/security-review "XSS Prevention"; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "DOM-based XSS"; bench web-4 GHSA-cfgg-7xw9-788j

### WEB-30 URL-context XSS and URL-derived DOM sinks: `javascript:` links · default P1 (P2 for non-script DOM sinks)
- **What to look for**: `<a href={user.website}>`, `window.location = params.get('to')`, `<iframe src={url}>`, `router.push(userUrl)`; React does not block `javascript:` hrefs.
- Location/user-derived values written into other DOM sinks: `new WebSocket(base + params.get('ws'))` (WebSocket-URL poisoning), `xhr.setRequestHeader(name, fromUrl)`, `fetch(url, { headers })` with header names/values from the URL, `document.cookie = 'x=' + params.get('v')` (cookie injection, `;` adds attributes), `<script src>`/`import()` from query values.
- **How to confirm**: Enter `javascript:alert(document.cookie)` in a URL field; for other sinks, put a canary in the query/hash and check where it lands (devtools Network/Application tabs).
- **False positives**: The protocol is already validated as http/https; the target host is fixed and only a path segment is user-supplied and encoded.
- **Fix**:
  ```ts
  const safe = (u: string) => { try { return ['http:', 'https:'].includes(new URL(u).protocol) ? u : '#'; } catch { return '#'; } };
  ```
  Use a fixed WebSocket/API base; allowlist header names; `encodeURIComponent` cookie values.
- **Source**: CWE-79, CWE-20; PortSwigger "DOM-based vulnerabilities" (WebSocket-URL poisoning, cookie manipulation); cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "DOM-based XSS", "Client-side navigation confusion"

### WEB-31 Missing CSP and security response headers · default P3 (P2 when the app renders user HTML or sensitive responses are cacheable)
- **What to look for**: No `Content-Security-Policy`, or one containing `'unsafe-inline' 'unsafe-eval' *`; missing `X-Content-Type-Options: nosniff`, `frame-ancestors` (clickjacking, see WEB-118), HSTS.
- Third-party `<script src="https://cdn…">` without `integrity=` (SRI) or pinned versions; no `Referrer-Policy` (or `unsafe-url`) when URLs carry tokens, reset codes or private ids; authenticated/sensitive responses (account pages, API responses with PII, file downloads) without `Cache-Control: no-store` (shared-cache side: see WEB-64).
- CSP built from input (`res.setHeader('Content-Security-Policy', "... report-uri " + req.query.x)`, nonce reused or derived from request); script-src allowlisting CDNs/hosts that serve JSONP or user uploads (`*.googleapis.com`, own `/uploads/`), which defeats the policy; dangling-markup leaks (unclosed `<img src='…` injection stealing tokens in the page) where CSP has no `img-src`/`form-action`.
- **How to confirm**: Inspect the response headers; check whether any allowlisted script host serves JSONP or user files.
- **False positives**: Headers are set centrally by the CDN/gateway (check the config; needs-verification if that config is outside the repo). Missing headers are not a vulnerability by themselves, only defense in depth.
- **Fix**: Express `helmet()`; Django `SecurityMiddleware` + `django-csp`; Spring `headers()`; Next.js `headers()` or a nonce CSP set in middleware. Per-request random nonces; `strict-dynamic` instead of host allowlists; `Referrer-Policy: strict-origin-when-cross-origin`; `Cache-Control: no-store` on authenticated responses.
- **Source**: OWASP ASVS 5.0 V3; ASVS 5.0 3.4.3, 3.4.4, 3.4.5, 3.6.1, 14.3.2; CWE-693, CWE-353, CWE-525; PortSwigger "Content security policy", "Dangling markup injection"; affaan-m/ECC@b38be6a7 skills/security-review "Content Security Policy"

### WEB-32 `postMessage` without origin or source checks · default P1
- **What to look for**: `window.addEventListener('message', e => { ... e.data ... })` without checking `e.origin`; `postMessage(data, '*')` sending tokens; validating with `origin.includes('example.com')`/`startsWith`/`endsWith`/unanchored regex.
- When several frames share an allowed origin (widgets, OAuth popups, embedded editors), the handler must also check `e.source` against the expected window (`e.source === popupRef`, `iframe.contentWindow`); replies via `e.source.postMessage(secret, '*')` leak to whoever sent the message.
- **How to confirm**: Can a malicious page (iframe/opener) send messages that trigger sensitive actions or receive tokens?
- **False positives**: Message contents trigger no sensitive actions and contain no secrets.
- **Fix**: `if (e.origin !== 'https://app.example.com' || e.source !== expectedWin) return;`, and specify the exact targetOrigin when sending.
- **Source**: CWE-346; ASVS 5.0 3.5.5; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "postMessage origin and source trust"

### WEB-33 Secrets in the frontend bundle · default P0
- **What to look for**: Stripe secret keys, OpenAI keys, Supabase `service_role`, database URLs, AWS keys in `NEXT_PUBLIC_*`, `VITE_*`, `REACT_APP_*`, `EXPO_PUBLIC_*`; the frontend calling paid third-party APIs directly; public source maps.
- **How to confirm**: `grep -r "sk_live\|service_role\|sk-" .next/static dist build`.
- **False positives**: Keys public by design (Stripe publishable `pk_`, Supabase anon key + RLS enabled, Firebase web config + security rules, Google Maps with referrer restrictions).
- **Fix**: Keep secrets server-side only; the frontend goes through your own backend proxy with authorization and rate limiting; rotate any leaked key immediately.
- **Source**: CWE-200, CWE-798; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "API-key exposure and unsafe transport"

### E. CSRF / CORS / WebSocket


### WEB-34 CSRF: cookie-authenticated state-changing endpoints and hand-rolled defenses · default P1 (P2 for low-value operations)
- **What to look for**: Cookie/session auth + no CSRF token, `SameSite=None`; `csrf_exempt`, `VerifyCsrfToken::$except`, Spring `csrf().disable()` while still using session cookies; GET requests that change state (`GET /delete?id=`); JSON endpoints that accept `text/plain`/form-encoded bodies.
- **Hand-rolled tokens**: checked only on POST (PUT/PATCH/DELETE skipped) or only when the parameter is present (`if (req.body.csrf && req.body.csrf !== session.csrf)`); not bound to the session (any valid token accepted, or bound to a separate non-session cookie); double-submit cookie without `__Host-` prefix (sibling subdomains can set it, see WEB-68); token not rotated at login (fixation).
- **Method override**: `_method`/`X-HTTP-Method-Override`/`MethodOverride` applied before the CSRF check, or a GET/HEAD route reaching a mutating handler (Echo GHSA-r7w9-592q-9vg4; see WEB-102).
- **Origin/Referer checks**: pass when the header is missing, use substring/prefix/regex match, or treat `Origin: null` as "no Origin" — `null` (sandboxed iframes, `data:` documents, some redirects) is cross-origin and must be rejected; a missing Origin falls back to the token or Fetch Metadata (`Sec-Fetch-Site`), never to allow (Next.js Server Actions GHSA-mq59-m269-xvcx). Go `http.CrossOriginProtection.AddInsecureBypassPattern` entries match more than intended (GO-2025-3955); gorilla/csrf behind a TLS terminator never ran its Referer check (GHSA-rq77-p4h8-4crw).
- **Login CSRF and SameSite gaps**: login/OAuth-callback endpoints without CSRF (attacker logs victim into attacker account); `SameSite=Strict`/`Lax` defeated by an on-site open redirect or client-side redirect gadget that re-issues the request same-site (see WEB-17), or by same-site sibling subdomains; framework-mode actions (React Router/Remix `action`, RSC server actions) with cookie sessions.
- **How to confirm**: Can an auto-submitted form on a third-party page complete a transfer/email change/password change? Locally: replay the request with the token removed, with another session's token, with `Origin: null`, and without `Origin`/`Referer`.
- **False positives**: Pure `Authorization: Bearer` header auth (browsers do not attach it automatically); `SameSite=Lax/Strict` with no state-changing GETs, no override, and no redirect gadgets (still watch same-site subdomains).
- **Fix**: Keep the framework's default CSRF middleware; or check the `Origin` header (exact match, reject `null` and missing unless `Sec-Fetch-Site: same-origin`) + `SameSite=Lax` + state changes only via POST/PUT/DELETE; run CSRF before method override.
- **Source**: CWE-352; ASVS 5.0 3.5.1, 3.5.2, 3.5.3, 3.3.2; PortSwigger "CSRF" (token validation flaws, SameSite bypasses, Referer validation); cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Ordinary CSRF"; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-csrf-attack-simulation; GHSA-mq59-m269-xvcx; GHSA-r7w9-592q-9vg4; GHSA-rq77-p4h8-4crw; GO-2025-3955

### WEB-35 CORS reflecting any origin / trusting too broadly · default P1 (without credentials, P1/P2 depending on readable content)
- **What to look for**: `cors({ origin: true })`, `Access-Control-Allow-Origin: req.headers.origin`, the regex `/example\.com/` (`evilexample.com` passes), allowing the `null` origin, Spring `allowedOriginPatterns("*")` + `allowCredentials(true)`, workarounds for FastAPI `allow_origins=["*"]` + `allow_credentials=True`.
  Also: `http://` origins in a credentialed allowlist (any network attacker can serve them), wildcard subdomains (`*.example.com`, `endsWith('.example.com')` or without a dot boundary — Fiber GHSA-g5jq-qmqr-qrwf) when any subdomain hosts user content or can be taken over (WEB-69); JSONP endpoints and XSSI as CORS-free read paths (see WEB-120).
  For severity, first check whether credentials are included: origin reflected with `Allow-Credentials: true` (cookies attached automatically) → P1. **Report it even without credentials**; do not downgrade to P3 or ignore it on the grounds of "no credentialed CORS": (1) a default no-auth mode exists (single user/local install/no password set) or the service is protected only by network location (listening on localhost/intranet, reachable by drive-by web pages) → still P1; (2) authentication uses header tokens (Bearer/API key), but there are sensitive responses readable without a token (config, internal metadata, other users' data), or the frontend puts readable tokens/sensitive data in cross-origin-readable responses → P2.
- **How to confirm**: `curl -H 'Origin: https://evil.com' -i` to see whether it is reflected and whether `Allow-Credentials: true` is present; repeat with `Origin: http://app.example.com` and `Origin: https://x.example.com`; then confirm which endpoints are readable/writable "from the victim's browser, without the attacker's credentials", and whether the service has a default no-auth mode or listens only on localhost/intranet.
- **False positives**: `*` used for public read-only data, all non-public endpoints enforce header auth, there is no default no-auth mode, and access control does not rely on network location.
- **Fix**:
  ```ts
  app.use(cors({ origin: ['https://app.example.com'], credentials: true }));
  ```
- **Source**: CWE-942; ASVS 5.0 3.4.2; PortSwigger "CORS" (trusted insecure protocols, null origin); bench ai-1 GHSA-24qj-pw4h-3jmm; GHSA-g5jq-qmqr-qrwf; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Credentialed CORS trust", ATTACK-CLASSES.md "Obvious things"

### WEB-36 WebSocket handshake without Origin check / authentication · default P1
- **What to look for**: Socket.IO/`ws`/Spring WebSocket/gorilla `CheckOrigin: func(r) bool { return true }`; cookie authentication on connect without an Origin check (cross-site WebSocket hijacking); no per-message authorization after connecting (subscribing to arbitrary room/channel IDs).
- **Tickets and lifetime**: when the WS uses its own token, it should be a short-lived, single-use ticket issued by an authenticated HTTPS endpoint and bound to that user; long-lived tokens in the WS URL (logged by proxies), tickets reusable or accepted after logout are findings. Authorization decided only at connect: role change, membership removal, account disable or logout does not close the socket or remove room subscriptions (see WEB-83).
- **How to confirm**: Can a connection from another origin receive the victim's data? Subscribe to another user's room. Remove a test user from a room/role while connected and check whether messages still arrive.
- **False positives**: The handshake uses an explicit token in the query/message and does not rely on cookies, and that token is short-lived.
- **Fix**: Check the Origin allowlist and the token at handshake; verify membership before `join(room)` and on each sensitive message; disconnect sockets on revocation.
- **Source**: CWE-1385; ASVS 5.0 4.4.2, 4.4.3, 4.4.4; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-websocket-vulnerabilities; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Cross-site WebSocket request use"

### D2. Browser-side isolation


### WEB-115 DOM clobbering and client-side template injection · default P1 (P2 for clobbering without a script or URL gadget)
- **What to look for**: User HTML that keeps `id`/`name` attributes (sanitizer allows them: DOMPurify without `SANITIZE_DOM`/`SANITIZE_NAMED_PROPS`, custom allowlists) on pages whose scripts read globals or `document.x` for config: `window.config || {}`, `if (window.isAdmin)`, `document.getElementById(x).value`, `someForm.action`, script loaders using `window.CDN_URL + '/x.js'`.
- **CSTI**: server-rendered pages that put user content inside a client-framework root: AngularJS `ng-app` (any version 1.x) or Vue in-DOM templates (`new Vue({ el: '#app' })`, `createApp` mounting on server HTML) where `{{ }}` from user data is evaluated; missing `v-pre`/`ngNonBindable`; Alpine.js `x-data`/`x-html` on user content; Angular `bypassSecurityTrust*` or JIT-compiling user templates.
- **How to confirm**: Save `{{7*7}}` in a displayed field and see whether `49` renders; for clobbering, save `<a id="config" href="x-canary">` and check in devtools whether `window.config` becomes the element.
- **False positives**: The framework renders the user value via interpolation (escaped text node), not as template source; sanitizer strips `id`/`name`; scripts use module-scoped variables only.
- **Fix**: Declare config with `const`/module scope and type-check (`instanceof`); strip `id`/`name` or prefix them (`user-content-`); render user content outside the framework root or mark it `v-pre`/`ngNonBindable`; never compile user strings as templates.
- **Source**: CWE-79, CWE-1336; ASVS 5.0 3.2.3; PortSwigger "DOM clobbering", "Client-side template injection"; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "DOM clobbering"

### WEB-116 Service worker and client storage residue · default P2 (P1 when another account can read the data on a shared device or worker scope is takeable)
- **What to look for**: `navigator.serviceWorker.register(url)` with a user-influenced script path, `Service-Worker-Allowed` broadening scope to `/`, worker `importScripts()` from third parties or user upload paths; uploads served same-origin with a JS content type under the worker scope.
- Worker `fetch` handlers caching API/HTML responses (`cache.put(request, …)`, Workbox `StaleWhileRevalidate`/`NetworkFirst` on `/api/`) keyed only by URL, no user/tenant in cache name, not cleared on logout or account switch; offline fallbacks returning the previous user's page.
- Tokens, PII or authorization decisions (`isAdmin`, role, tenant) in `localStorage`/`IndexedDB`/Cache Storage/Redux-persist not cleared on logout (`localStorage.clear()`, `caches.delete`, `Clear-Site-Data` header); `storage` events or `BroadcastChannel` messages carrying identity or commands without binding to the current session.
- **How to confirm**: Locally log in as user A, browse, log out, log in as B (or go offline) and inspect Application > Cache Storage / IndexedDB / served responses for A's data.
- **False positives**: Worker caches only static versioned assets; storage holds non-sensitive UI preferences; logout clears storage and caches.
- **Fix**: Cache only public assets; partition caches by user id and delete on logout; send `Clear-Site-Data: "cache", "storage"` on logout; serve worker scripts from a fixed path with no user-controlled content under its scope.
- **Source**: CWE-524, CWE-922, CWE-668; ASVS 5.0 14.3.1, 14.3.3; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Service-worker registration and scope takeover", "Service-worker cache and identity confusion", "Browser-storage disclosure and stale authorization", "Cross-context storage and broadcast confusion"

### WEB-117 Cross-site leaks (XS-Leaks) · default P2 (P1 when it reveals private content, not just existence)
- **What to look for**: Authenticated endpoints whose observable behavior differs on a secret predicate and that load cross-site with cookies: search/filter endpoints (`/search?q=` returning 200 vs 404, different redirects, different frame/iframe counts, timing or response size), private-resource URLs that error vs load as `<img>`/`<script>`, redirects that reveal login state or account identity.
- Missing isolation: no `Cross-Origin-Opener-Policy: same-origin` on pages with private state (window references, frame counting); no `Cross-Origin-Resource-Policy: same-origin` on authenticated resources; no Fetch Metadata guard (`Sec-Fetch-Site: cross-site` rejected for non-navigation requests); session cookies `SameSite=None`.
- **How to confirm**: For one concrete secret predicate (does user have item X, does search term Y match a private doc), compare status/redirect/length for both answers with the victim's cookie; check whether the response would be sent to a `cross-site` request.
- **False positives**: Only public-resource availability or generic timing noise; cookies are `SameSite=Lax/Strict` and the endpoint is not a top-level GET navigation; a Fetch Metadata resource-isolation policy is in place.
- **Fix**: Resource-isolation middleware rejecting `Sec-Fetch-Site: cross-site` unless `Sec-Fetch-Mode: navigate` and GET; `CORP: same-origin`; `COOP: same-origin`; `SameSite=Lax`; uniform responses for search on private data.
- **Source**: CWE-203, CWE-1021; ASVS 5.0 3.4.8, 3.5.8; PortSwigger "Top 10 web hacking techniques" 2025 entries on cross-origin redirect and ETag-length leaks; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "XS-Leaks and cross-origin state oracles"

### WEB-118 Clickjacking and double-clickjacking · default P2 (P1 for OAuth consent, permission grants or account-takeover actions)
- **What to look for**: Pages with one-click sensitive actions (OAuth/consent "Allow", add collaborator/admin, delete account, connect integration, payment confirm, API key creation) served without `Content-Security-Policy: frame-ancestors 'none'|'self'` or `X-Frame-Options: DENY`; JS frame-busters as the only defense; per-route header overrides (`frameguard: false`, `@xframe_options_exempt`, `X-Frame-Options: ALLOW-FROM`) on those pages.
- Double-clickjacking: framing headers are irrelevant — attacker page opens the sensitive page via `window.open`, then swaps windows between mousedown and click. Look for consent/grant buttons that are active immediately on load with no delay, no re-confirmation, and no `Sec-Fetch-Site`/user-gesture check.
- **How to confirm**: Load the sensitive page in a local `<iframe>` from another origin; check whether the action button is enabled immediately on page load.
- **False positives**: Read-only pages; actions requiring typed input or re-authentication; headers set centrally at the CDN (needs-verification: name the CDN rule).
- **Fix**: `frame-ancestors 'none'` globally (`helmet`, Django `XFrameOptionsMiddleware`, Spring `frameOptions().deny()`); for consent buttons, disable until a short delay after focus/visibility, or require a second distinct gesture.
- **Source**: CWE-1021; ASVS 5.0 3.4.6; PortSwigger "Clickjacking"; DoubleClickjacking (Paulos Yibelo, PortSwigger "Top 10 web hacking techniques" 2024); cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Clickjacking"

### WEB-119 Reverse tabnabbing and opener abuse · default P3
- **What to look for**: `window.open(userUrl)` without `'noopener,noreferrer'`; `<a target="_blank" rel="opener">` or explicit `rel` lists dropping `noopener` on user-supplied links; code that keeps and uses `window.opener` (`opener.location = …`, `opener.postMessage(token, '*')`); named windows (`window.open(url, 'app')`) reused by untrusted pages; no `Cross-Origin-Opener-Policy` on the app.
- **How to confirm**: From an opened user link page, check whether `window.opener` is non-null and whether `opener.location` can be set.
- **False positives**: Modern browsers imply `noopener` for `target=_blank` anchors; only relevant for `window.open`, explicit `rel="opener"`, or supported legacy browsers.
- **Fix**: `window.open(url, '_blank', 'noopener,noreferrer')`; `rel="noopener noreferrer"`; `COOP: same-origin-allow-popups` or `same-origin`.
- **Source**: CWE-1022; ASVS 5.0 3.4.8; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Window and opener state disclosure", "Client-side navigation confusion"

### WEB-120 Response content type, JSONP and XSSI · default P2 (P1 when user content renders as HTML on the app origin)
- **What to look for**: User-controlled content or stored snapshots served with `text/html` or a guessed/missing type (`res.send(userString)` in Express defaults to `text/html`, Flask `return body` with no mimetype, `mimetypes.guess_type(user_filename)`, `Content-Type` from stored upload metadata); JSON errors echoing input as `text/html`; missing `charset` and `nosniff` on user-content responses.
- JSONP: `res.jsonp`, `c.JSONP(code, c.QueryParam("callback"), …)`, `callback=` params concatenated into JS (unvalidated callback name is XSS; any JSONP returning authenticated data is cross-site readable).
- XSSI: authenticated data in executable responses (`/config.js`, `/user.js` with `window.USER = {...}`, JS-templated tokens); legacy top-level JSON arrays without a `)]}'` prefix.
- **How to confirm**: Fetch a response containing a stored `<b>canary</b>` value and check `Content-Type` and `X-Content-Type-Options`; request a JSONP endpoint with `callback=canary123` and a cookie.
- **False positives**: User content served from a separate sandbox domain with `Content-Disposition: attachment`; JSONP returns only public data with a validated `^[\w.]+$` callback.
- **Fix**: Set explicit `Content-Type: application/json`/`text/plain; charset=utf-8` and `nosniff`; serve user files as attachments or from a separate origin (see WEB-39); remove JSONP in favor of CORS (WEB-35); keep user data out of script responses.
- **Source**: CWE-79, CWE-430, CWE-200; ASVS 5.0 3.2.1, 3.4.4, 3.5.6, 3.5.7; GHSA-h9g5-28mm-hx3g; bench web-5 bonus 624dee60

### WEB-130 Desktop wrapper turns web content into code execution (Electron, Tauri, webviews) · default P1 (P0 when content another user can author, such as a link or stored XSS in shared data, reaches Node/OS APIs or opens arbitrary URL schemes)
- **What to look for**: Desktop builds of the web app (`desktop/`, `electron/`, `src-tauri/`, `main.js` with `new BrowserWindow`):
  - Renderer hardening off: `nodeIntegration: true`, `contextIsolation: false`, `sandbox: false`, `webSecurity: false`, `allowRunningInsecureContent: true`, `nodeIntegrationInSubFrames`, `webviewTag: true`; any XSS (WEB-29) in the web frontend then runs with OS access.
  - Navigation not pinned to the app origin: no `will-navigate`/`will-redirect` handler, so a plain `<a href>` in user content, a redirect or `location =` loads an attacker page into the privileged window; `setWindowOpenHandler` that only covers `window.open`.
  - `shell.openExternal(url)` (often inside `setWindowOpenHandler`) or Tauri shell `open` without a scheme allowlist: `file:`, `smb:`, `ms-msdt:`, `vscode:` and other registered handlers launch local programs.
  - Preloads that expose `ipcRenderer`, `require`, `fs` or a generic "invoke any channel" bridge via `contextBridge`; `ipcMain` handlers that run commands or touch files without checking `event.senderFrame.url`; Tauri capabilities granting shell/fs commands to `remote` URLs; the app loading remote content (`loadURL('https://…')`) in a window that has any of the above.
- **How to confirm**: In a local desktop build, put a link to a local test page in a shared task or comment, click it as a second user and check whether the page loads in the app window and `typeof require`/`process.versions` are defined there; add a `target="_blank"` link to `file:///` or a custom scheme and see whether the OS opens it.
- **False positives**: `nodeIntegration` off, `contextIsolation` and `sandbox` on (defaults in current Electron), navigation and new windows restricted to the app origin, `openExternal` limited to `https:`/`mailto:`, and a preload exposing only named, validated functions.
- **Fix**: Keep the Electron defaults (`nodeIntegration: false`, `contextIsolation: true`, `sandbox: true`, `webviewTag: false`); block `will-navigate` to any origin but the app's and send other links to the system browser; parse URLs and allow only `https:` (and `mailto:` if needed) before `openExternal`; expose narrow functions through `contextBridge` and validate the sender in every IPC handler.
- **Source**: CWE-94, CWE-829, CWE-939; Electron security checklist (https://www.electronjs.org/docs/latest/tutorial/security); https://github.com/go-vikunja/vikunja/security/advisories/GHSA-83w9-9jf6-88vf, https://github.com/go-vikunja/vikunja/security/advisories/GHSA-xh67-63q3-hf7g, https://github.com/go-vikunja/vikunja/security/advisories/GHSA-6q44-85gc-cjvf
