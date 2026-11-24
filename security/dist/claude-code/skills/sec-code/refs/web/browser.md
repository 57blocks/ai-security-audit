# Card web/browser: what reaches the browser, and what the browser may send back

**Use when** server or user data is rendered into HTML (templates, SSR, React/Vue/Angular components, emails, Markdown or rich text), a user-supplied URL goes into `href`/`src`/navigation, code sets cookies or response headers, adds CORS, adds a state-changing endpoint behind cookie auth, uses `postMessage`, iframes, popups or WebSockets, or adds a frontend environment variable.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Escaped interpolation, encoded for its context.** Output goes through the template engine's auto-escaping or framework interpolation (`{value}`, `{{ value }}`), never HTML built by string concatenation. Attribute values are quoted. Data for scripts goes through a JSON-in-script helper (`json_script`, `serialize-javascript`, `htmlsafe_json_dumps`) or a `data-*` attribute, never `JSON.stringify` pasted into `<script>`. Values in URLs get `encodeURIComponent`. DOM code uses `textContent`, not `innerHTML`. (WEB-29)
2. **No raw HTML sink for user data, or a maintained sanitizer right before it.** Avoid `dangerouslySetInnerHTML`, `v-html`, `[innerHTML]`, `innerHTML =`, `|safe`, `mark_safe`, `Markup()`, `{!! !!}`, `th:utext`, `template.HTML()`. When rich text is a requirement, sanitize with DOMPurify (isomorphic-dompurify on the server), sanitize-html or nh3, using a narrow allowlist with no `style`, `on*`, `<svg>`, `<math>`, `<template>`, and do not modify or concatenate the HTML after sanitizing. Markdown renderers run with raw HTML disabled. (WEB-29)
3. **User content stays out of client templates and named globals.** Do not render user content inside a server page that a client framework compiles (Vue in-DOM templates, AngularJS `ng-app`); mark the container `v-pre`/`ngNonBindable` if it must sit there. Sanitized HTML has `id`/`name` stripped or prefixed (DOMPurify `SANITIZE_NAMED_PROPS`), and page config lives in module scope, not `window.x`. (WEB-115)
4. **User URLs allow only `http:` and `https:`.** Before a value goes into `href`, `src`, `action`, `location`, `window.open` or `router.push`, parse it with `new URL` and allow only those schemes (`mailto:` if the feature needs it); anything else renders as text or `#`. Links to user URLs opened in a new window use `rel="noopener noreferrer"` / `window.open(url, "_blank", "noopener,noreferrer")`. (WEB-30, WEB-119)
5. **Cookie-authenticated state changes are CSRF-protected.** When the browser sends credentials automatically (session cookie), every POST/PUT/PATCH/DELETE, server action, form action, login and logout goes through the framework's CSRF protection, or an exact `Origin` check that rejects `null` and accepts a missing `Origin` only with `Sec-Fetch-Site: same-origin`. GET and HEAD never change state. CSRF runs before any method override. APIs authenticated only by an `Authorization` header do not need tokens. (WEB-34)
6. **CORS only when another origin must call the API, from an explicit allowlist.** Origins come from config and match exactly (`https://app.example.com`), never reflected from the request, never a substring or suffix test, never `null`, never `http://` in a credentialed list. `credentials: true` only with that explicit list, never with `*`. Public, unauthenticated read-only data may use `*` without credentials. (WEB-35)
7. **Auth cookies are host-only and locked down.** Session and auth cookies: `HttpOnly`, `Secure`, `Path=/`, no `Domain` attribute, `__Host-` name prefix where the framework allows; `SameSite=Lax` by default, `Strict` when no cross-site link needs to arrive signed in, `None` only for an intended cross-site embed and then with CSRF protection. Tokens are not kept in `localStorage`. (WEB-13, WEB-68)
8. **A security header baseline set in one place.** CSP with scripts by per-request nonce or hash (no `'unsafe-inline'`/`'unsafe-eval'` in `script-src`), `object-src 'none'`, `base-uri 'self'`, and `frame-ancestors 'none'` (or `'self'` when the app frames itself); `X-Content-Type-Options: nosniff`; `Referrer-Policy: strict-origin-when-cross-origin`; HSTS on HTTPS deployments; `Cache-Control: no-store` on authenticated responses. Use the stack's helper (`helmet`, Django `SecurityMiddleware`, Spring `headers()`, Next.js `headers()`/middleware). Third-party scripts are pinned and carry `integrity=`. (WEB-31, WEB-118)
9. **`postMessage` checks origin and source, and names its target.** The listener returns unless `event.origin` equals an allowed origin exactly (and `event.source` is the expected window when known), then validates `event.data` against a schema. The sender passes the exact target origin, never `"*"` for anything sensitive. (WEB-32)
10. **The frontend bundle holds only public values.** `NEXT_PUBLIC_*`, `VITE_*`, `REACT_APP_*`, `EXPO_PUBLIC_*` variables carry publishable keys and URLs only; calls that need a secret key go through your backend with its own authorization. Production source maps are not publicly served. (WEB-33)
11. **Responses declare their type.** JSON responses use `application/json`, errors are JSON or `text/plain` (never user text as `text/html`), user files are served with a fixed safe type and `Content-Disposition: attachment` or from a separate origin; `nosniff` everywhere. No JSONP endpoints, no authenticated data in executable `.js` responses. (WEB-120)
12. **WebSockets check `Origin` and authenticate at the handshake.** Reject origins outside the allowlist, authenticate the connection, and check membership on every room or channel join. (WEB-36)

## Template
```text
app setup (once):
  securityHeaders(cspNonce, frame-ancestors 'none', nosniff, referrer-policy, hsts)   # 8
  cors(origin = config.ALLOWED_ORIGINS, credentials = cookiesCrossOrigin)             # 6  omit when same-origin
  csrf() on unsafe methods when auth is a cookie                                      # 5
  session cookie "__Host-sid": HttpOnly, Secure, SameSite=Lax, Path=/, no Domain      # 7
render:
  {{ value }} / {value}                     only escaped interpolation                # 1
  rich = sanitize(userHtml, narrowAllowlist)  immediately before output               # 2
  href = safeUrl(userUrl)                    http/https or nothing                    # 4
  <script> data: jsonScript(data)                                                     # 1
respond:
  JSON with application/json; errors without echoed HTML                              # 11
```

## Wrong vs right
```tsx
// Wrong: stored HTML and a user URL go straight into the DOM (`<img onerror>`, `javascript:`)
<div dangerouslySetInnerHTML={{ __html: post.bodyHtml }} />
<a href={post.authorWebsite} target="_blank">{post.authorName}</a>

// Right: maintained sanitizer just before render; only http(s) links
import DOMPurify from "isomorphic-dompurify";
const safeHref = (u: string) => {
  try { return ["http:", "https:"].includes(new URL(u).protocol) ? u : undefined; }
  catch { return undefined; }
};
<div dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(post.bodyHtml) }} />
<a href={safeHref(post.authorWebsite)} target="_blank" rel="noopener noreferrer">{post.authorName}</a>
```

## Negative tests to write
- Store `<img src=x onerror=alert(1)>`, `"><svg onload=alert(1)>` and `</script><script>alert(1)</script>` in each rendered field → the response contains them escaped (or, for sanitized rich text, without `on*` and `<script>`); inline JSON does not close the script tag.
- URL field set to `javascript:alert(1)`, `JaVaScRiPt:alert(1)`, ` javascript:alert(1)`, `data:text/html,<script>` → no `href`/`src` with that value in the output.
- Cookie-authenticated POST/PUT/DELETE without a CSRF token, with another session's token, with `Origin: https://evil.example` or `Origin: null` → 403 and state unchanged; GET on the mutating route → 404/405.
- CORS preflight and request with `Origin: https://evil.example`, `https://app.example.com.evil.example`, `http://app.example.com`, `null` → no `Access-Control-Allow-Origin`; the configured origin → exact echo.
- Login response `Set-Cookie` for the session contains `HttpOnly`, `Secure`, `SameSite`, and no `Domain`.
- An HTML response carries a CSP whose `script-src` has no `'unsafe-inline'`, plus `frame-ancestors` and `nosniff`.
- Message from a frame on another origin, or with an unexpected data shape → the listener does nothing.
- Built bundle (`.next/static`, `dist`, `build`) contains no `sk_live`, `service_role`, private keys or database URLs.
- 404/400 for a path or parameter containing `<b>x</b>` → `application/json` or `text/plain`, not rendered HTML.
- WebSocket handshake with a foreign `Origin` or no credentials → refused; joining another user's room → refused.

Framework specifics (CSRF middleware, cookie and session settings, CSP nonces, server actions): your `fw-*` file, section "browser".
