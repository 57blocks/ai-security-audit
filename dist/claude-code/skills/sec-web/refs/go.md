# Go (net/http, Gin, Echo, Fiber, gorilla, GORM) pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### GO-01 Building SQL with `fmt.Sprintf` in GORM / database/sql (WEB-20 · P0)
- **Pitfall**: `db.Where(fmt.Sprintf("name = '%s'", n))`, `db.Raw("... " + x)`, `db.Order(c.Query("sort"))`; GORM's `Where(userString)` is injectable when the string is treated as an SQL fragment.
- **Fix**: `db.Where("name = ?", n)`; `db.Raw("... WHERE id = ?", id)`; allowlist `Order` arguments; use `$1`/`?` placeholders with `database/sql`.

### GO-02 Binding to DB models (WEB-04 · P1)
- **Pitfall**: `c.ShouldBindJSON(&user)` followed directly by `db.Save(&user)` lets callers write `Role`, `ID`; `db.Model(&u).Updates(map[string]any(body))`.
- **Fix**: A separate request struct, copying only allowlisted fields; use `Select("name","avatar")` with `Updates`.

### GO-03 JWT libraries (WEB-08/09 · P0)
- **Pitfall**: `jwt.ParseUnverified`; a `Keyfunc` that does not check `t.Method` and returns the same key for both RS and HS; using the archived `dgrijalva/jwt-go`.
- **Fix**: `golang-jwt/jwt/v5`: `jwt.Parse(s, kf, jwt.WithValidMethods([]string{"RS256"}), jwt.WithAudience(AUD), jwt.WithIssuer(ISS))`.

### GO-04 `InsecureSkipVerify: true` (WEB-47 · P1)
- **Pitfall**: Disabling TLS verification globally to reach internal services or self-signed certificates.
- **Fix**: Load the internal CA with `tls.Config{RootCAs: pool}`.

### GO-05 `exec.Command("sh", "-c", ...)` (WEB-23 · P0)
- **Pitfall**: `exec.Command("bash", "-c", "convert "+f)`.
- **Fix**: `exec.Command("convert", "--", in, out)`; do not go through a shell.

### GO-06 Path joining (WEB-38 · P0)
- **Pitfall**: `filepath.Join(base, c.Param("name"))` does not stop `..`; `http.ServeFile(w, r, userPath)`.
- **Fix**: Go 1.24+ `root, _ := os.OpenRoot(base); root.Open(name)`; or check `filepath.IsLocal(name)` (1.20+) before joining; serve static files with `http.FileServer(http.Dir(base))`.
- **Caveat**: `os.Root` itself had escapes after 1.24 (parent-directory, symlink + trailing slash, Windows junctions: GO-2026-4403, GO-2026-4602, GO-2026-4970, GO-2026-6604). It counts as a defense only on a current patch release of a supported Go line (check the advisory for the fixed version); still keep symlinks out of user-writable directories (WEB-103).

### GO-07 `html/template` vs `text/template` (WEB-29 · P1)
- **Pitfall**: Rendering HTML with `text/template` (no escaping); casting with `template.HTML(userInput)`.
- **Fix**: Always use `html/template` for HTML; never convert user input to `template.HTML/JS/URL` types.
- **Note**: `html/template` escaper bypasses kept appearing in 2026 (JS/regexp contexts, `<meta http-equiv="refresh" content=...>` URLs: GO-2026-4603, GO-2026-4865, GO-2026-6091 and others). Do not interpolate user data into `<script>` blocks or meta-refresh at all; pass it via a `data-` attribute or a JSON endpoint. A user-controlled template *source* (`template.New("x").Parse(userText)`) is SSTI (WEB-24): exported methods on the data object become callable.

### GO-08 SSRF: default `http.Client` follows redirects (WEB-37 · P1)
- **Pitfall**: `http.Get(userURL)`; the initial host is validated but it redirects to `169.254.169.254`; DNS is resolved again after validation (rebinding).
- **Fix**: A custom `net.Dialer.Control` that rejects private IPs at connect time; `CheckRedirect` returns an error or validates each hop; set `Timeout`.
- **Also**: Validating `url.Parse(u).Hostname()` and then dialing separately is a parser differential (IPv6 literals and zone IDs, GO-2025-4010, GO-2026-4601; WEB-100) — check the IP actually dialed. A custom `CheckRedirect` that copies `Authorization`/`Cookie` onto cross-origin hops leaks credentials (the stdlib itself had this, GO-2025-3420, GO-2025-3751); clients that carry bearer tokens should not follow redirects to other hosts.

### GO-09 gorilla/websocket `CheckOrigin` (WEB-36 · P1)
- **Pitfall**: `upgrader.CheckOrigin = func(r *http.Request) bool { return true }`.
- **Fix**: Compare `r.Header.Get("Origin")` against an allowlist; or use the default (same-origin).

### GO-10 CORS middleware (WEB-35 · P1)
- **Pitfall**: gin-contrib/cors `AllowAllOrigins: true` or `AllowOriginFunc: func(string) bool { return true }` + `AllowCredentials: true`; manually echoing the origin with rs/cors `AllowedOrigins: []string{"*"}`.
- **Fix**: `AllowOrigins: []string{"https://app.example.com"}`.
- **Note**: Fiber's CORS matched `*.example.com` without a dot boundary (GHSA-g5jq-qmqr-qrwf), so `evilexample.com` passed; avoid wildcard subdomain origins together with `AllowCredentials`, and upgrade.

### GO-11 `math/rand` for credentials (WEB-46 · P1)
- **Pitfall**: `rand.Intn(1000000)` to generate OTPs / tokens.
- **Fix**: `crypto/rand`: `rand.Read(b)` or `rand.Int(rand.Reader, max)`.
- **Note**: Fiber `utils.UUIDv4()` returned an all-zero UUID on RNG failure before Go 1.24 (GHSA-68rr-p4fp-j59v); do not use `utils.UUID*` for session ids or tokens — use `crypto/rand` and fail closed on error.

### GO-12 `pprof` / expvar exposure (WEB-43 · P1)
- **Pitfall**: `import _ "net/http/pprof"` registers on `DefaultServeMux`, while the app also serves `DefaultServeMux` publicly.
- **Fix**: Use a separate `http.NewServeMux()` for the app; pprof only on an internal port.

### GO-13 No timeouts and no body limit (WEB-54 · P2)
- **Pitfall**: `http.ListenAndServe` has no read/write timeouts by default (Slowloris); `io.ReadAll(r.Body)` has no cap.
- **Fix**: `http.Server{ReadHeaderTimeout: 5*time.Second, ReadTimeout: ..., WriteTimeout: ...}`; `http.MaxBytesReader(w, r.Body, 1<<20)`.

### GO-14 Comparing secrets (WEB-19 · P2)
- **Pitfall**: `if sig == expected`.
- **Fix**: `hmac.Equal` / `subtle.ConstantTimeCompare`.

### GO-15 CSRF with `http.CrossOriginProtection` and gorilla/csrf (WEB-34 · P1)
- **Pitfall**: Cookie-authenticated `net/http` apps with no CSRF check; Go 1.25 `http.CrossOriginProtection` with broad `AddInsecureBypassPattern` entries (the pattern matched more than intended, GO-2025-3955); gorilla/csrf behind a TLS terminator where the Referer check silently never ran and `TrustedOrigins` accepted `http` (GHSA-rq77-p4h8-4crw, GHSA-82ff-hg59-8x73).
- **Fix**: Wrap the mux in `http.NewCrossOriginProtection().Handler(mux)` on a current Go patch release; keep bypass patterns to none or exact webhook paths; for gorilla/csrf upgrade and mark plaintext-only requests with `csrf.PlaintextHTTPRequest`, or migrate to `CrossOriginProtection`.

### GO-16 `httputil.ReverseProxy` decisions on forwarded input (WEB-67/18 · P1)
- **Pitfall**: Auth or routing decided on query parameters that the proxy re-encodes differently from the upstream (GO-2026-4976: the proxy forwarded queries with more parameters than it parsed); a `Director` that appends `X-Forwarded-For` while the client can name it in `Connection` and get it stripped; upstreams trusting headers the proxy did not overwrite.
- **Fix**: Use `ReverseProxy.Rewrite` (Go 1.20+) with `r.SetXForwarded()` and explicitly delete inbound `X-Forwarded-*`/`Forwarded`; decide authorization in the proxy on the parsed, canonical URL and have the upstream authenticate too.

## Echo

### GO-17 Group middleware does not guard `Static` files (WEB-102 · P1)
- **Pitfall**: Private files under an `e.Static`/`middleware.Static` root "protected" by an auth middleware on a group or route; `%2F` and double-unescape variants reached the file without matching the guarded route (GHSA-vfp3-v2gw-7wfq, GHSA-375p-5qhx-8wq4, GHSA-3pmx-cf9f-34xr, GHSA-xwq5-6cqp-vx96).
- **Fix**: Keep private files outside any static root and serve them from a handler that authorizes per file; register auth with `e.Use` (root level) or `e.Pre` rather than on the group alone; upgrade Echo.

### GO-18 `middleware.Proxy` and WebSocket upgrades bypass route middleware (WEB-71 · P1)
- **Pitfall**: An Echo proxy route sits behind route-level auth, but a WebSocket upgrade turns the connection into a raw tunnel to the upstream, so later requests on it skip Echo middleware (GHSA-cxf3-9h37-7rr8).
- **Fix**: Put auth on the proxy group itself and check it at upgrade time; the upstream must authenticate its own requests and not trust "came through the gateway".

### GO-19 `MethodOverride` before CSRF (WEB-102/34 · P1)
- **Pitfall**: `e.Pre(middleware.MethodOverride())` rewrites a POST into another method before `middleware.CSRF` runs, so the CSRF check sees a safe method and is skipped (GHSA-r7w9-592q-9vg4).
- **Fix**: Drop method override, or register CSRF before it; review that every method-scoped security rule sees the final method.

### GO-20 `c.RealIP()` and `c.Scheme()` trust forwarded headers (WEB-18 · P1)
- **Pitfall**: Without an `IPExtractor`, `c.RealIP()` takes `X-Forwarded-For`/`X-Real-IP` from any client, so rate limits and IP allowlists are bypassable; `c.Scheme()` trusts `X-Forwarded-Proto` (GHSA-246p-cpwv-v3jq, GHSA-99jh-6h7p-pp36 and related).
- **Fix**: `e.IPExtractor = echo.ExtractIPFromXFFHeader(echo.TrustIPRange(proxyCIDR))` (or `ExtractIPDirect()` with no proxy); do not use `c.Scheme()` for security decisions unless the proxy overwrites the header.

### GO-21 Echo JSONP, Decompress and BodyDump (WEB-120/54/56 · P2)
- **Pitfall**: `c.JSONP(200, c.QueryParam("callback"), data)` with an unchecked callback (GHSA-h9g5-28mm-hx3g); `middleware.Decompress()` without `BodyLimit` inflates bombs (GHSA-h7wr-284f-5qvc); `BodyDump` logs passwords and tokens.
- **Fix**: Remove JSONP or allowlist `^[A-Za-z_$][\w$.]{0,63}$`; put `middleware.BodyLimit` before `Decompress`; do not install `BodyDump` on auth or payment routes.

## Fiber

### GO-22 Fiber `cache` middleware key ignores query and user (WEB-64 · P1)
- **Pitfall**: The default key is the path only (query string was ignored, GHSA-35hp-hqmv-8qg8), so `/orders?id=1` and `/orders?id=2`, or two users' `/me`, share one entry.
- **Fix**: Do not cache authenticated routes; otherwise set `KeyGenerator` to include the full query and the user/tenant id, and skip caching when `Authorization`/session cookies are present (`Next` option).

### GO-23 Fiber client IP and proxy headers (WEB-18 · P1)
- **Pitfall**: `ProxyHeader: fiber.HeaderXForwardedFor` without a trusted-proxy check makes `c.IP()` client-chosen; upstreams reading the first `X-Real-IP` value (GHSA-gcfq-8gqf-4876); `c.Format(userInput)` reflects HTML (WEB-29).
- **Fix**: Enable the trusted-proxy check with the proxy CIDR list (`EnableTrustedProxyCheck` + `TrustedProxies` in v2; `TrustProxy: true` + `TrustProxyConfig{Proxies: ...}` in v3) or leave `ProxyHeader` unset; encode output explicitly.

## gorilla

### GO-24 gorilla/sessions keys and cookie options (WEB-10/13 · P1)
- **Pitfall**: `sessions.NewCookieStore([]byte("secret"))` with a literal key; only a hash key, so session contents are signed but readable; default options leave `Secure` off and `MaxAge` at 30 days; the session is not cleared on logout.
- **Fix**: Hash key (32/64 bytes) and block key (32 bytes) from a secret store; `store.Options = &sessions.Options{HttpOnly: true, Secure: true, SameSite: http.SameSiteLaxMode, MaxAge: ...}`; on logout set `MaxAge = -1` and save; for gorilla/websocket see GO-09, for gorilla/csrf see GO-15.

Source: Go official docs (os.Root, filepath.IsLocal, net/http/pprof, html/template, CrossOriginProtection); Go vulnerability DB entries and GHSA advisories cited above (Echo, Fiber, gorilla); golang-jwt/jwt v5 docs; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Resource and file handling"; semgrep `p/gosec` ruleset description.
