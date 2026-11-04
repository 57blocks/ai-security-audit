# sec-web items: XSS, frontend, CSRF, CORS and WebSocket

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### D. XSS and frontend


### WEB-29 XSS: raw HTML sinks · default P1 (stored XSS that can hijack sessions; reflected P2)
- **What to look for**: `dangerouslySetInnerHTML`, `v-html`, `[innerHTML]`/`bypassSecurityTrustHtml`, `el.innerHTML =`, `document.write`, jQuery `.html()`, Jinja `|safe`/`Markup()`, Django `mark_safe`, Blade `{!! !!}`, Thymeleaf `th:utext`, Go `template.HTML(x)`; Markdown rendering with raw HTML enabled; server-side string concatenation of HTML emails/pages.
- **How to confirm**: Store `<img src=x onerror=alert(1)>` in a displayed field.
- **False positives**: Ordinary React/Vue/Angular interpolation is escaped automatically; content comes from a trusted CMS admin and the business accepts this.
- **Fix**:
  ```tsx
  import DOMPurify from 'isomorphic-dompurify';
  <div dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(html) }} />
  ```
- **Source**: CWE-79; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "precedents: React/Angular"; affaan-m/ECC@b38be6a7 skills/security-review "XSS Prevention"

### WEB-30 URL-context XSS: `javascript:` links · default P1
- **What to look for**: `<a href={user.website}>`, `window.location = params.get('to')`, `<iframe src={url}>`, `router.push(userUrl)`; React does not block `javascript:` hrefs.
- **How to confirm**: Enter `javascript:alert(document.cookie)` in a URL field.
- **False positives**: The protocol is already validated as http/https.
- **Fix**:
  ```ts
  const safe = (u: string) => { try { return ['http:', 'https:'].includes(new URL(u).protocol) ? u : '#'; } catch { return '#'; } };
  ```
- **Source**: CWE-79; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "DOM-based XSS"

### WEB-31 Missing CSP and security response headers · default P3 (P2 when the app renders user HTML)
- **What to look for**: No `Content-Security-Policy`, or one containing `'unsafe-inline' 'unsafe-eval' *`; missing `X-Content-Type-Options: nosniff`, `frame-ancestors` (clickjacking), HSTS.
- **How to confirm**: Inspect the response headers.
- **False positives**: Headers are set centrally by the CDN/gateway (check the config). Missing headers are not a vulnerability by themselves, only defense in depth.
- **Fix**: Express `helmet()`; Django `SecurityMiddleware` + `django-csp`; Spring `headers()`; Next.js `headers()` or a nonce CSP set in middleware.
- **Source**: OWASP ASVS 5.0 V3; affaan-m/ECC@b38be6a7 skills/security-review "Content Security Policy"

### WEB-32 `postMessage` without origin checks · default P1
- **What to look for**: `window.addEventListener('message', e => { ... e.data ... })` without checking `e.origin`; `postMessage(data, '*')` sending tokens; validating with `origin.includes('example.com')`.
- **How to confirm**: Can a malicious page (iframe/opener) send messages that trigger sensitive actions or receive tokens?
- **False positives**: Message contents trigger no sensitive actions and contain no secrets.
- **Fix**: `if (e.origin !== 'https://app.example.com') return;`, and specify the exact targetOrigin when sending.
- **Source**: CWE-346; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "postMessage origin and source trust"

### WEB-33 Secrets in the frontend bundle · default P0
- **What to look for**: Stripe secret keys, OpenAI keys, Supabase `service_role`, database URLs, AWS keys in `NEXT_PUBLIC_*`, `VITE_*`, `REACT_APP_*`, `EXPO_PUBLIC_*`; the frontend calling paid third-party APIs directly; public source maps.
- **How to confirm**: `grep -r "sk_live\|service_role\|sk-" .next/static dist build`.
- **False positives**: Keys public by design (Stripe publishable `pk_`, Supabase anon key + RLS enabled, Firebase web config + security rules, Google Maps with referrer restrictions).
- **Fix**: Keep secrets server-side only; the frontend goes through your own backend proxy with authorization and rate limiting; rotate any leaked key immediately.
- **Source**: CWE-200, CWE-798; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "API-key exposure and unsafe transport"

### E. CSRF / CORS / WebSocket


### WEB-34 CSRF: cookie-authenticated state-changing endpoints · default P1 (P2 for low-value operations)
- **What to look for**: Cookie/session auth + no CSRF token, `SameSite=None`; `csrf_exempt`, `VerifyCsrfToken::$except`, Spring `csrf().disable()` while still using session cookies; GET requests that change state (`GET /delete?id=`); JSON endpoints that accept `text/plain`/form-encoded bodies.
- **How to confirm**: Can an auto-submitted form on a third-party page complete a transfer/email change/password change?
- **False positives**: Pure `Authorization: Bearer` header auth (browsers do not attach it automatically); `SameSite=Lax/Strict` with no state-changing GETs (still watch same-site subdomains).
- **Fix**: Keep the framework's default CSRF middleware; or check the `Origin` header + `SameSite=Lax` + state changes only via POST/PUT/DELETE.
- **Source**: CWE-352; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Ordinary CSRF"; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-csrf-attack-simulation

### WEB-35 CORS reflecting any origin / trusting too broadly · default P1 (without credentials, P1/P2 depending on readable content)
- **What to look for**: `cors({ origin: true })`, `Access-Control-Allow-Origin: req.headers.origin`, the regex `/example\.com/` (`evilexample.com` passes), allowing the `null` origin, Spring `allowedOriginPatterns("*")` + `allowCredentials(true)`, workarounds for FastAPI `allow_origins=["*"]` + `allow_credentials=True`.
  For severity, first check whether credentials are included: origin reflected with `Allow-Credentials: true` (cookies attached automatically) → P1. **Report it even without credentials**; do not downgrade to P3 or ignore it on the grounds of "no credentialed CORS": (1) a default no-auth mode exists (single user/local install/no password set) or the service is protected only by network location (listening on localhost/intranet, reachable by drive-by web pages) → still P1; (2) authentication uses header tokens (Bearer/API key), but there are sensitive responses readable without a token (config, internal metadata, other users' data), or the frontend puts readable tokens/sensitive data in cross-origin-readable responses → P2.
- **How to confirm**: `curl -H 'Origin: https://evil.com' -i` to see whether it is reflected and whether `Allow-Credentials: true` is present; then confirm which endpoints are readable/writable "from the victim's browser, without the attacker's credentials", and whether the service has a default no-auth mode or listens only on localhost/intranet.
- **False positives**: `*` used for public read-only data, all non-public endpoints enforce header auth, there is no default no-auth mode, and access control does not rely on network location.
- **Fix**:
  ```ts
  app.use(cors({ origin: ['https://app.example.com'], credentials: true }));
  ```
- **Source**: CWE-942; bench ai-1 GHSA-24qj-pw4h-3jmm; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Credentialed CORS trust", ATTACK-CLASSES.md "Obvious things"

### WEB-36 WebSocket handshake without Origin check / authentication · default P1
- **What to look for**: Socket.IO/`ws`/Spring WebSocket/gorilla `CheckOrigin: func(r) bool { return true }`; cookie authentication on connect without an Origin check (cross-site WebSocket hijacking); no per-message authorization after connecting (subscribing to arbitrary room/channel IDs).
- **How to confirm**: Can a connection from another origin receive the victim's data? Subscribe to another user's room.
- **False positives**: The handshake uses an explicit token in the query/message and does not rely on cookies.
- **Fix**: Check the Origin allowlist and the token at handshake; verify membership before `join(room)`.
- **Source**: CWE-1385; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-websocket-vulnerabilities; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Cross-site WebSocket request use"
