# Go (net/http, Gin, Echo, Fiber, GORM) pitfalls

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

### GO-07 `html/template` vs `text/template` (WEB-29 · P1)
- **Pitfall**: Rendering HTML with `text/template` (no escaping); casting with `template.HTML(userInput)`.
- **Fix**: Always use `html/template` for HTML; never convert user input to `template.HTML/JS/URL` types.

### GO-08 SSRF: default `http.Client` follows redirects (WEB-37 · P1)
- **Pitfall**: `http.Get(userURL)`; the initial host is validated but it redirects to `169.254.169.254`; DNS is resolved again after validation (rebinding).
- **Fix**: A custom `net.Dialer.Control` that rejects private IPs at connect time; `CheckRedirect` returns an error or validates each hop; set `Timeout`.

### GO-09 gorilla/websocket `CheckOrigin` (WEB-36 · P1)
- **Pitfall**: `upgrader.CheckOrigin = func(r *http.Request) bool { return true }`.
- **Fix**: Compare `r.Header.Get("Origin")` against an allowlist; or use the default (same-origin).

### GO-10 CORS middleware (WEB-35 · P1)
- **Pitfall**: gin-contrib/cors `AllowAllOrigins: true` or `AllowOriginFunc: func(string) bool { return true }` + `AllowCredentials: true`; manually echoing the origin with rs/cors `AllowedOrigins: []string{"*"}`.
- **Fix**: `AllowOrigins: []string{"https://app.example.com"}`.

### GO-11 `math/rand` for credentials (WEB-46 · P1)
- **Pitfall**: `rand.Intn(1000000)` to generate OTPs / tokens.
- **Fix**: `crypto/rand`: `rand.Read(b)` or `rand.Int(rand.Reader, max)`.

### GO-12 `pprof` / expvar exposure (WEB-43 · P1)
- **Pitfall**: `import _ "net/http/pprof"` registers on `DefaultServeMux`, while the app also serves `DefaultServeMux` publicly.
- **Fix**: Use a separate `http.NewServeMux()` for the app; pprof only on an internal port.

### GO-13 No timeouts and no body limit (WEB-54 · P2)
- **Pitfall**: `http.ListenAndServe` has no read/write timeouts by default (Slowloris); `io.ReadAll(r.Body)` has no cap.
- **Fix**: `http.Server{ReadHeaderTimeout: 5*time.Second, ReadTimeout: ..., WriteTimeout: ...}`; `http.MaxBytesReader(w, r.Body, 1<<20)`.

### GO-14 Comparing secrets (WEB-19 · P2)
- **Pitfall**: `if sig == expected`.
- **Fix**: `hmac.Equal` / `subtle.ConstantTimeCompare`.

Source: Go official docs (os.Root, filepath.IsLocal, net/http/pprof, html/template); golang-jwt/jwt v5 docs; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Resource and file handling"; semgrep `p/gosec` ruleset description.
