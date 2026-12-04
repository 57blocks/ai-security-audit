# Go (net/http, Gin, Echo) secure patterns

Pairs with the web cards: read the card first, then its section here. Go 1.22+ `ServeMux` patterns; database/sql, sqlx and GORM for data access.

## access
Wrap the whole API mux in authentication; public routes live on a separate, short list.
```go
type ctxKey struct{}

type Actor struct {
	ID, TenantID string
	IsAdmin      bool
}

func requireAuth(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		actor, err := authenticate(r) // verifies session or token; never reads identity from headers or query
		if err != nil {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		next.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), ctxKey{}, actor)))
	})
}

func actorFrom(ctx context.Context) Actor { return ctx.Value(ctxKey{}).(Actor) }

api := http.NewServeMux()
api.HandleFunc("GET /orders/{id}", s.getOrder)
api.HandleFunc("PATCH /orders/{id}", s.updateOrder)

root := http.NewServeMux()
root.HandleFunc("GET /healthz", healthz) // public: liveness probe
root.Handle("/", requireAuth(api))       // everything else is authenticated
```
Object-level check in the query:
```go
func (s *Server) getOrder(w http.ResponseWriter, r *http.Request) {
	a := actorFrom(r.Context())
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil {
		http.NotFound(w, r)
		return
	}
	var o OrderView
	err = s.db.QueryRowContext(r.Context(),
		`SELECT id, item, amount_cents, status FROM orders
		 WHERE id = $1 AND tenant_id = $2 AND ($3 OR owner_id = $4)`,
		id, a.TenantID, a.IsAdmin, a.ID).Scan(&o.ID, &o.Item, &o.AmountCents, &o.Status)
	if errors.Is(err, sql.ErrNoRows) {
		http.NotFound(w, r)
		return
	}
	if err != nil {
		s.serverError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, o)
}
```
Gin and Echo: register auth on the router, not route by route.
```go
r := gin.New()
r.Use(gin.Recovery())
r.GET("/healthz", healthz) // public
api := r.Group("/api", authRequired())

e := echo.New()
e.Use(authMiddleware) // root level; it skips only an explicit set of public paths
```
Pitfalls
- Private files under `e.Static` "protected" by group middleware; auth only on the group (GO-17).
- Echo `middleware.Proxy` with WebSocket upgrades skipping route middleware (GO-18).
- Fetching by id, then comparing the owner in Go code on only one path (WEB-02).

## input
```go
type CreateOrder struct {
	ItemID   int64  `json:"item_id"`
	Quantity int    `json:"quantity"`
	Note     string `json:"note"`
	// no Price, OwnerID, TenantID, Status: the server sets them
}

func decodeJSON(w http.ResponseWriter, r *http.Request, dst any) error {
	r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
	dec := json.NewDecoder(r.Body)
	dec.DisallowUnknownFields()
	if err := dec.Decode(dst); err != nil {
		return err
	}
	if _, err := dec.Token(); err != io.EOF {
		return errors.New("trailing data")
	}
	return nil
}

func (in CreateOrder) Validate() error {
	if in.ItemID <= 0 || in.Quantity < 1 || in.Quantity > 100 || len(in.Note) > 500 {
		return errors.New("invalid_input")
	}
	return nil
}
```
Gin: bind into a request struct with validator tags, then copy fields to the model.
```go
type CreateOrderReq struct {
	ItemID   int64 `json:"item_id" binding:"required,gt=0"`
	Quantity int   `json:"quantity" binding:"required,min=1,max=100"`
}
var in CreateOrderReq
if err := c.ShouldBindJSON(&in); err != nil {
	c.JSON(http.StatusBadRequest, gin.H{"error": "invalid_input"})
	return
}
// GORM partial update: name the columns
db.Model(&user).Select("Name", "Avatar").Updates(User{Name: in.Name, Avatar: in.Avatar})
```
Pitfalls
- `c.ShouldBindJSON(&user)` then `db.Save(&user)`; `Updates(map[string]any(body))` (GO-02).
- `io.ReadAll(r.Body)` with no cap (GO-13).

## query
```go
// database/sql: placeholders ($1 for Postgres, ? for MySQL/SQLite)
rows, err := db.QueryContext(ctx, `SELECT id, total FROM orders WHERE tenant_id = $1 AND status = $2`, a.TenantID, status)

// sqlx
var out []Order
err = sqlx.SelectContext(ctx, db, &out, `SELECT * FROM orders WHERE tenant_id = $1`, a.TenantID)
q, args, err := sqlx.In(`SELECT * FROM orders WHERE id IN (?) AND tenant_id = ?`, ids, a.TenantID)
q = db.Rebind(q)

// GORM: conditions with placeholders
db.Where("tenant_id = ? AND status = ?", a.TenantID, status).Find(&orders)

// Sort through an allowlist
var sorts = map[string]string{"created": "created_at", "amount": "amount_cents"}
col, ok := sorts[r.URL.Query().Get("sort")]
if !ok {
	col = "created_at"
}
desc := r.URL.Query().Get("dir") != "asc"
db.Where("tenant_id = ?", a.TenantID).
	Order(clause.OrderByColumn{Column: clause.Column{Name: col}, Desc: desc}).
	Limit(50).Find(&orders)
```
Pitfalls
- `db.Where(fmt.Sprintf(...))`, `db.Raw("..." + x)`, `db.Order(c.Query("sort"))`; GORM treating a user string passed as the condition (`First(&u, idString)`) as SQL (GO-01).

## auth
```go
// golang-jwt/jwt/v5
claims := &jwt.RegisteredClaims{}
_, err := jwt.ParseWithClaims(tok, claims,
	func(t *jwt.Token) (any, error) { return hmacKey, nil },
	jwt.WithValidMethods([]string{"HS256"}),
	jwt.WithIssuer(iss), jwt.WithAudience(aud), jwt.WithExpirationRequired())
if err != nil {
	return Actor{}, errUnauthorized
}

// Passwords
hash, err := bcrypt.GenerateFromPassword([]byte(pw), 12)
err = bcrypt.CompareHashAndPassword(hash, []byte(pw))

// Session ids and tokens
b := make([]byte, 32)
if _, err := rand.Read(b); err != nil { // crypto/rand
	return err
}
sid := base64.RawURLEncoding.EncodeToString(b)

http.SetCookie(w, &http.Cookie{
	Name: "__Host-sid", Value: sid, Path: "/",
	HttpOnly: true, Secure: true, SameSite: http.SameSiteLaxMode, MaxAge: 8 * 3600,
})

// Comparing secrets
if !hmac.Equal(gotMAC, wantMAC) {
	return errUnauthorized
}
```
Store only a hash of session ids and API keys server-side; rotate the session id at login and delete it at logout.

Pitfalls
- `jwt.ParseUnverified`, a `Keyfunc` that ignores `t.Method`, `dgrijalva/jwt-go` (GO-03).
- `math/rand` or Fiber `utils.UUID*` for tokens (GO-11).
- `sig == expected` (GO-14).
- gorilla/sessions with a literal key, no block key, default cookie options (GO-24).
- Rate limits keyed on `c.RealIP()` without an `IPExtractor` (GO-20).

## outbound
```go
var cgnat = netip.MustParsePrefix("100.64.0.0/10")

func publicOnly(_, address string, _ syscall.RawConn) error {
	host, _, err := net.SplitHostPort(address) // the resolved IP actually being dialed
	if err != nil {
		return err
	}
	ip, err := netip.ParseAddr(host)
	if err != nil {
		return err
	}
	ip = ip.Unmap()
	if ip.IsLoopback() || ip.IsPrivate() || ip.IsLinkLocalUnicast() || ip.IsLinkLocalMulticast() ||
		ip.IsMulticast() || ip.IsUnspecified() || cgnat.Contains(ip) {
		return errors.New("blocked address")
	}
	return nil
}

var fetchClient = &http.Client{
	Timeout: 10 * time.Second,
	Transport: &http.Transport{
		DialContext:         (&net.Dialer{Timeout: 5 * time.Second, Control: publicOnly}).DialContext,
		TLSHandshakeTimeout: 5 * time.Second,
	},
	CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
}

u, err := url.Parse(input)
if err != nil || u.Scheme != "https" || u.Host == "" {
	return errBadURL
}
resp, err := fetchClient.Get(u.String())
// read with io.LimitReader(resp.Body, 2<<20)
```
Internal services with a private CA: `tls.Config{RootCAs: pool}`, never `InsecureSkipVerify`.

Pitfalls
- `http.Get(userURL)`: default client follows redirects, no timeout, re-resolves DNS after the check (GO-08).
- `InsecureSkipVerify: true` to reach internal services (GO-04).
- `httputil.ReverseProxy` with a `Director` that trusts inbound `X-Forwarded-*` (GO-16).
- `http.Redirect(w, r, r.URL.Query().Get("next"), ...)` without a relative-path check (WEB-17).

## files
```go
// Open the private root once at startup (Go 1.24+); keep Go on a current patch release
uploads, err := os.OpenRoot(cfg.PrivateDir)

func (s *Server) download(w http.ResponseWriter, r *http.Request) {
	a := actorFrom(r.Context())
	doc, err := s.docs.Get(r.Context(), r.PathValue("id"), a.TenantID) // scoped lookup
	if err != nil {
		http.NotFound(w, r)
		return
	}
	f, err := s.uploads.Open(doc.StorageKey)
	if err != nil {
		http.NotFound(w, r)
		return
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		s.serverError(w, r, err)
		return
	}
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("Content-Disposition", mime.FormatMediaType("attachment", map[string]string{"filename": doc.Name}))
	w.Header().Set("X-Content-Type-Options", "nosniff")
	http.ServeContent(w, r, "", st.ModTime(), f)
}

func (s *Server) upload(w http.ResponseWriter, r *http.Request) {
	r.Body = http.MaxBytesReader(w, r.Body, 5<<20)
	file, _, err := r.FormFile("avatar") // parses with a 32 MiB memory limit, bounded by MaxBytesReader
	if err != nil {
		http.Error(w, "bad upload", http.StatusBadRequest)
		return
	}
	defer file.Close()
	head := make([]byte, 512)
	n, _ := io.ReadFull(file, head)
	if ct := http.DetectContentType(head[:n]); ct != "image/png" && ct != "image/jpeg" {
		http.Error(w, "unsupported type", http.StatusUnsupportedMediaType)
		return
	}
	if _, err := file.Seek(0, io.SeekStart); err != nil {
		s.serverError(w, r, err)
		return
	}
	key := newID() // crypto/rand; never the client filename
	dst, err := s.uploads.Create(key)
	if err != nil {
		s.serverError(w, r, err)
		return
	}
	defer dst.Close()
	if _, err := io.Copy(dst, file); err != nil {
		s.serverError(w, r, err)
		return
	}
}
```
Before Go 1.24: reject names that fail `filepath.IsLocal(name)`, then join. Public assets only: `http.FileServer(http.Dir("public"))`.

Pitfalls
- `filepath.Join(base, c.Param("name"))`, `http.ServeFile(w, r, userPath)`; `os.Root` on an old patch release (GO-06).
- Echo `Static` roots holding private files (GO-17).
- No body limit on upload routes (GO-13).

## money
```go
tx, err := db.BeginTx(ctx, nil)
if err != nil {
	return err
}
defer tx.Rollback()

var priceCents int64
if err := tx.QueryRowContext(ctx, `SELECT price_cents FROM items WHERE id = $1`, in.ItemID).Scan(&priceCents); err != nil {
	return err
}
total := priceCents * int64(in.Quantity) // quantity already bounded to 1..100

res, err := tx.ExecContext(ctx,
	`UPDATE wallets SET balance_cents = balance_cents - $1 WHERE user_id = $2 AND balance_cents >= $1`, total, a.ID)
if err != nil {
	return err
}
if n, _ := res.RowsAffected(); n != 1 {
	return errInsufficientFunds
}
if _, err := tx.ExecContext(ctx, `INSERT INTO orders (user_id, item_id, quantity, total_cents) VALUES ($1, $2, $3, $4)`,
	a.ID, in.ItemID, in.Quantity, total); err != nil {
	return err
}
return tx.Commit()
```
Webhook (stripe-go `webhook` package):
```go
payload, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 1<<16))
if err != nil {
	http.Error(w, "too large", http.StatusRequestEntityTooLarge)
	return
}
event, err := webhook.ConstructEvent(payload, r.Header.Get("Stripe-Signature"), cfg.StripeWebhookSecret)
if err != nil {
	http.Error(w, "bad signature", http.StatusBadRequest)
	return
}
// INSERT INTO processed_events (id) VALUES ($1) ON CONFLICT DO NOTHING; handle only when a row was inserted
```
Pitfalls
- Price or total decoded from the request (WEB-48); `SELECT balance` then `UPDATE` without a condition or lock (WEB-49).
- Unverified webhooks, no event-id dedupe (WEB-50, WEB-51); `float64` money (WEB-53).

## browser
```go
// CSRF for cookie-authenticated apps (Go 1.25+)
cop := http.NewCrossOriginProtection()
if err := cop.AddTrustedOrigin("https://app.example.com"); err != nil {
	log.Fatal(err)
}
handler := cop.Handler(securityHeaders(root))

func securityHeaders(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Content-Security-Policy", "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("Referrer-Policy", "strict-origin-when-cross-origin")
		next.ServeHTTP(w, r)
	})
}

// Gin CORS
r.Use(cors.New(cors.Config{
	AllowOrigins:     []string{"https://app.example.com"},
	AllowMethods:     []string{"GET", "POST", "PATCH", "DELETE"},
	AllowHeaders:     []string{"Authorization", "Content-Type"},
	AllowCredentials: true,
	MaxAge:           12 * time.Hour,
}))

// gorilla/websocket
upgrader := websocket.Upgrader{CheckOrigin: func(r *http.Request) bool { return allowedOrigins[r.Header.Get("Origin")] }}
```
HTML: `html/template` only; user data reaches scripts through a `data-` attribute or a JSON endpoint.

Pitfalls
- `text/template` for HTML; `template.HTML(userInput)` (GO-07).
- `CheckOrigin` returning `true` (GO-09).
- `AllowAllOrigins` or an always-true `AllowOriginFunc` with credentials (GO-10).
- No CSRF protection, or broad `AddInsecureBypassPattern` entries (GO-15); Echo `MethodOverride` before CSRF (GO-19).
- Echo `c.JSONP` with an unchecked callback (GO-21).

## interpreters
```go
cmd := exec.CommandContext(ctx, "convert", "--", in, out) // no shell; in/out are server-generated paths
```
- `encoding/xml` does not expand external entities; avoid cgo libxml2 bindings for untrusted XML unless entity loading is off.
- Never `template.New("x").Parse(userText)`: exported methods on the data become callable (WEB-24).
- Decode untrusted data with `encoding/json` into concrete structs; no `encoding/gob` from outside the trust boundary (WEB-41).

Pitfalls
- `exec.Command("sh", "-c", ...)` with user strings (GO-05).
- User data interpolated into `<script>` or meta refresh even under `html/template` (GO-07).

## config
```go
func mustEnv(k string) string {
	v, ok := os.LookupEnv(k)
	if !ok || v == "" {
		log.Fatalf("missing required env %s", k)
	}
	return v
}

srv := &http.Server{
	Addr:              ":8080",
	Handler:           handler, // the app's own mux, never http.DefaultServeMux
	ReadHeaderTimeout: 5 * time.Second,
	ReadTimeout:       15 * time.Second,
	WriteTimeout:      30 * time.Second,
	IdleTimeout:       60 * time.Second,
}

func (s *Server) serverError(w http.ResponseWriter, r *http.Request, err error) {
	s.log.ErrorContext(r.Context(), "unhandled", "err", err, "path", r.URL.Path)
	http.Error(w, "internal error", http.StatusInternalServerError) // no err.Error() to the client
}
```
pprof and expvar, when needed, go on a separate `http.NewServeMux()` bound to an internal address.

Pitfalls
- `import _ "net/http/pprof"` while serving `DefaultServeMux` publicly (GO-12).
- `http.ListenAndServe` with no timeouts (GO-13).
- Fiber `ProxyHeader` without a trusted-proxy check (GO-23); Echo `c.Scheme()` trusted for security decisions (GO-20).
- Echo `BodyDump` on auth or payment routes logging secrets (GO-21).
