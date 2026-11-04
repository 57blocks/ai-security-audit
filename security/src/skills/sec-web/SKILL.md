---
name: sec-web
description: >-
  Security knowledge pack for web backends/frontends/APIs. Load when writing or reviewing HTTP endpoints,
  authentication/sessions/JWT/OAuth, permissions and multi-tenancy, database queries, templates and frontend
  rendering, file uploads, outbound URL requests, payments and orders, secrets and deployment config
  (Docker/Terraform/cloud storage). Covers high-frequency P0s in AI-generated code such as IDOR, injection,
  XSS, CSRF, CORS, SSRF, deserialization, race conditions and amount tampering.
globs: ["**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte}", "**/*.py", "**/*.java", "**/*.kt", "**/*.go", "**/*.php", "**/*.blade.php", "**/*.tf", "**/Dockerfile", "**/docker-compose*.yml", "**/.env*", "**/next.config.*", "**/application*.{yml,yaml,properties}", "**/settings*.py"]
user-invocable: false
---

# sec-web: Web / API security checklist

## Scope
Any web server, API, BFF, SSR/frontend code, plus the deployment and cloud configuration delivered with it.

## Read first
- `sec-core` (baseline rules and P0–P3 definitions).
- For LLM/Agent code also load `sec-ai-llm`; for wallet signing/DApp frontends also load `sec-wallet-dapp`.
- Framework pitfalls (must read when writing code for that framework):
  [Node/Express/NestJS](refs/node-express-nestjs.md) ·
  [Next.js/React](refs/nextjs-react.md) ·
  [Django/FastAPI/Flask](refs/python-django-fastapi.md) ·
  [Java/Spring](refs/java-spring.md) ·
  [Go](refs/go.md) ·
  [PHP/Laravel](refs/php-laravel.md)

## Three general principles
1. **Identity comes only from server-verified credentials** (session / signature-verified JWT), never from `userId`, `role`, `tenantId` in the body, query or headers.
2. **Every fetch by ID includes the ownership condition** (`WHERE id = ? AND owner_id = ?`), not "fetch first and forget to compare".
3. **Before user input reaches any interpreter (SQL, shell, template, HTML, URL, file path, deserializer), use parameterization/allowlists; never concatenate.**

---

## Checklist

### A. Access control

### WEB-01 Trusting client-supplied identity fields · default P0
- **What to look for**: `req.body.userId`, `?user_id=`, an `X-User-Id` header, a hidden form field `role` used directly as "the current user"; `createOrder({ userId: body.userId })`.
- **How to confirm**: Send a request with A's token, change `userId` to B, and see whether you read/write as B.
- **False positives**: Admin endpoints that already verify the caller is an admin; service-to-service calls where the header is injected by the gateway and the service cannot be reached directly (check the deployment).
- **Fix**:
  ```ts
  const userId = req.user.id;            // from the verified session/JWT
  await createOrder({ ...dto, userId }); // never read body.userId
  ```
- **Source**: OWASP Top 10 2025 A01; OWASP API Security Top 10 2023 API1; CWE-639; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Access control"

### WEB-02 IDOR / BOLA: fetching objects by ID without checking ownership · default P1 (P0 when reachable anonymously, or when a newly registered user can bulk-obtain this application's credentials/password hashes/session tokens; P2 when only names/counts/config metadata leak)
- **What to look for**: `findById(req.params.id)`, `Order.objects.get(pk=id)`, `repo.findById(id)` followed by a direct return or modification; download/invoice/attachment endpoints; `PUT /users/:id`. Only "logged in" is checked.
- **How to confirm**: Swap resource IDs between two regular accounts (including update/delete/download/export). Sequential IDs that can be enumerated in bulk only mean higher exploitability; severity still follows the IDOR tiers in severity.md.
- **False positives**: The resource is public by design; the ID is an unguessable UUID **and** the endpoint is read-only and non-sensitive (a UUID does not replace authorization; it only lowers exploitability, by at most one level).
- **Fix**:
  ```ts
  const order = await db.order.findFirst({ where: { id, userId: req.user.id } });
  if (!order) return res.status(404).end();   // do not distinguish "not found" from "forbidden"
  ```
- **Source**: OWASP API Security Top 10 2023 API1; CWE-639; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-idor-vulnerabilities

### WEB-03 Missing multi-tenant isolation · default P0
- **What to look for**: SaaS queries missing the `tenant_id`/`org_id` condition; `tenantId` taken from the request instead of the session; Supabase tables without RLS or the frontend using the `service_role` key; cache keys, search indexes, file storage paths without the tenant.
- **How to confirm**: Can a tenant A user get tenant B data through lists, search, export or cache hits?
- **False positives**: Single-tenant deployment; isolation enforced by database RLS with a policy covering all operations on that table.
- **Fix**: Enforce the tenant condition in a shared repository/middleware layer; enable RLS in Supabase and keep `service_role` server-side only.
  ```sql
  alter table invoices enable row level security;
  create policy tenant_iso on invoices using (org_id = (auth.jwt()->>'org_id')::uuid);
  ```
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 DATA-ISOLATION-AND-LIFECYCLE.md "Missing tenant or owner enforcement"; affaan-m/ECC@b38be6a7 skills/security-review "Row Level Security"; OWASP ASVS 5.0 V8

### WEB-04 Mass assignment: writing the whole request body into a model · default P1 (P0 when role/balance/tenant/verified status can be changed)
- **What to look for**: `User.update(req.body)`, `prisma.user.update({ data: req.body })`, `Model(**request.json)`, `$user->fill($request->all())`, Spring binding entities directly, Go `json.Decode` into a DB model.
- **How to confirm**: Add `"role":"admin"`, `"isVerified":true`, `"balance":99999`, `"orgId":"..."` on sign-up/profile update and see whether they are persisted.
- **False positives**: A DTO/schema already picks only allowlisted fields (zod `.strict()`, Pydantic models, `$fillable`, `@JsonIgnoreProperties`).
- **Fix**:
  ```ts
  const dto = z.object({ name: z.string().max(80), avatar: z.string().url() }).strict().parse(req.body);
  await db.user.update({ where: { id: req.user.id }, data: dto });
  ```
- **Source**: OWASP API Security Top 10 2023 API3; CWE-915; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-mass-assignment-in-rest-apis

### WEB-05 Missing function-level authorization / permissions only in the frontend · default P1 (P0 when anonymous users or any newly registered user can perform admin operations or escalate to admin; P2 when a delegated admin oversteps into destructive operations without privilege escalation)
- **What to look for**: `/admin/*`, `/internal/*` routes with only `authenticate` and no role check; permissions expressed only as hidden frontend buttons, route guards, `if (user.isAdmin)` rendering; new endpoints that forgot the global guard.
- **How to confirm**: curl admin endpoints directly with a regular user token; list all routes against their middleware (does "deny by default" hold?).
- **False positives**: Global middleware denies by default, and the route is explicitly marked public and really should be public.
- **Fix**: Server-side deny-by-default; routes declare the required permission explicitly.
  ```ts
  router.post('/admin/refund', requireAuth, requireRole('admin'), refundHandler);
  ```
- **Source**: OWASP API Security Top 10 2023 API5; CWE-862; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Authorization logic bypasses"

### WEB-06 Bulk, export and nested resolution bypass per-item authorization · default P1
- **What to look for**: `POST /bulk-delete {ids:[...]}` checks only the first item or none; export/report endpoints query the whole table by filter; GraphQL top-level queries are authorized but nested resolvers (`user.orders`, `node(id)`) are not; two paths to the same state change, one with weaker permissions.
- **How to confirm**: Mix other users' IDs into a bulk ID list; reach other users' objects through GraphQL relation fields.
- **False positives**: The bulk SQL already includes the owner condition (`WHERE id IN (...) AND owner_id = ?`).
- **Fix**: Enforce authorization in the data layer (query conditions) rather than at the entry point; in GraphQL authorize in every object resolver or at the DataLoader layer.
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Access control" "Feature abuse and data leakage"; OWASP API Security Top 10 2023 API1/API5

### WEB-07 Excessive data exposure: returning whole ORM rows · default P1
- **What to look for**: `res.json(user)` returns `passwordHash`, `resetToken`, `mfaSecret`, internal notes, other users' emails/phone numbers; list endpoints return full objects and rely on the frontend to show only a few columns.
  **Cross-user dedup/existence oracle**: "already exists" checks on create, import, favorite or upload (dedup by URL, file hash, email, phone number, name) without a user/tenant/visibility condition, which find another user's private record and then return an "already exists" message, return or merge that user's object (including id, content, metadata), or attach that object to the current user. Even leaking only "exists or not" is an existence oracle for other users' private data. The same dedup logic is often spread across several entry points (single create, bulk import, browser extension/bookmarklet, duplicate prompt); check each one and merge them into one root cause.
- **How to confirm**: Look at the actual response JSON, not the UI. For dedup: create a private object with account A, submit the same key value with account B, and see whether B's response message, status code or body changes with A's data.
- **Severity**: Cross-user dedup leaking only existence/names → P2; returning or merging another user's object content → P1.
- **False positives**: The fields are already excluded at the serialization layer (`select`, `@JsonIgnore`, `exclude`, Resource classes).
- **Fix**: Explicit `select` / response DTO allowlist.
  ```ts
  db.user.findUnique({ where: { id }, select: { id: true, name: true, avatar: true } });
  ```
- **Source**: OWASP API Security Top 10 2023 API3; CWE-213, CWE-203; bench web-2 GHSA-m2vw-5qrg-6x57; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-excessive-data-exposure-in-api

### WEB-60 Who may modify ownership/sharing/ACL fields, and "visible means writable" · default P1
- **What to look for**: Writable `owner`, `user_id`, `set_permissions`, `shared_with`, `members`, `visibility`, `is_public` and similar fields in serializers/forms/DTOs that only require the object's change/edit permission (changing ownership and sharing should be a separate, higher permission); Policy/Guard `update()`/`delete()` that directly `return $this->view(...)`, or reuse the "visible unless private" read check, so "can see" equals "can edit/delete".
- **How to confirm**: As a non-owner granted edit access, submit `owner=<self>` or modify `set_permissions`/`shared_with`, and see whether you take over the object or grant extra rights to yourself/others; with a regular account, send `PUT`/`PATCH`/`DELETE` to another user's object that is `internal`/`public` visible. A test that "asserts this behavior" does not mean the behavior is intended and safe; "by design" needs supporting docs, UI copy or a maintainer statement.
- **False positives**: Docs explicitly state the object is collaboratively writable, and ownership/sharing fields are still modifiable only by the owner or an admin.
- **Fix**: Before changing ownership/sharing, separately check `request.user == obj.owner or request.user.is_superuser`; otherwise drop those fields from `validated_data` (or return 403); update/delete policies require ownership or explicit write sharing and do not reuse view.
  ```python
  def update(self, instance, validated_data):
      if not (self.context["request"].user == instance.owner or self.context["request"].user.is_superuser):
          for f in ("owner", "set_permissions"): validated_data.pop(f, None)
      return super().update(instance, validated_data)
  ```
- **Source**: bench web-1 GHSA-w47q-3m69-84v8; bench web-2 GHSA-cj8f-h888-m57m; CWE-639, CWE-285; OWASP API Security Top 10 2023 API1/API5

### B. Authentication and sessions

### WEB-08 JWT decoded but not verified · default P0
- **What to look for**: `jwt.decode(token)` (Node `jsonwebtoken`), `jwt.decode(t, options={"verify_signature": False})`, `jose.decodeJwt`, Go `ParseUnverified`, hand-written `atob(token.split('.')[1])` whose `sub`/`role` are then used for authorization; decoding only in Next.js middleware.
- **How to confirm**: Change the payload without changing the signature (or use any signature) and see whether the request passes.
- **False positives**: Frontend decoding used only for display/routing, with separate signature verification on the backend.
- **Fix**:
  ```ts
  const p = jwt.verify(token, process.env.JWT_SECRET!, { algorithms: ['HS256'], issuer: ISS, audience: AUD });
  ```
- **Source**: OWASP ASVS 5.0 V9; CWE-347; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "JWT verification and claim binding"

### WEB-09 JWT algorithm not pinned: `none` / RS-HS confusion / trusting `jku`/`kid` · default P0
- **What to look for**: `verify` without `algorithms`; the same verify function accepts both RS256 and HS256 (public key used as HMAC secret); fetching public keys from the token header's `jku`/`x5u`; `kid` concatenated into a file path or SQL.
- **How to confirm**: Craft an `alg:none` token, or an HS256 token using the public key as the HMAC key.
- **False positives**: The library version rejects `none` by default and only one key type is configured (pinning explicitly is still recommended).
- **Fix**: Pin the algorithm and key source on the server; look up `kid` only in a local key set.
  ```python
  jwt.decode(tok, PUBLIC_KEY, algorithms=["RS256"], audience=AUD, issuer=ISS)
  ```
- **Source**: mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-jwt-algorithm-confusion-attack, performing-jwt-none-algorithm-attack; CWE-347; OWASP ASVS 5.0 V9

### WEB-10 Weak or default JWT/session secrets · default P0
- **What to look for**: `process.env.JWT_SECRET || 'secret'`, `'changeme'`, README example keys used in production; hardcoded Django `SECRET_KEY`, Laravel `APP_KEY`, Flask `secret_key`; HS256 secrets shorter than 32 random bytes.
- **How to confirm**: Test with `jwt_tool`/hashcat wordlists; search the code for fallback values.
- **False positives**: Only test config files, and production startup fails with an error when the variable is missing.
- **Fix**: Fail at startup when missing.
  ```ts
  const secret = process.env.JWT_SECRET; if (!secret || secret.length < 32) throw new Error('JWT_SECRET missing');
  ```
- **Source**: CWE-798, CWE-1391; OWASP Top 10 2025 A04; affaan-m/ECC@b38be6a7 skills/django-security "Secret key"

### WEB-11 Token claims and lifecycle: missing exp/aud/iss, no revocation · default P2 (P1 when replayable across services)
- **What to look for**: Tokens issued without `exp` or access tokens valid 30+ days; verification does not check `aud`/`iss` (service A's token works on service B); tokens still valid after logout/password change/ban; refresh tokens not rotated.
- **How to confirm**: Call with a valid token from another service/environment; check whether the old token still works after a password change.
- **False positives**: Short-lived tokens (≤15 minutes) + server-revocable refresh tokens.
- **Severity**: A suspended/deactivated user keeps using their own old credentials (no access to anyone else's permissions) → P3.
- **Fix**: Short-lived access tokens; refresh tokens stored in the DB, rotated on single use and revoked on password change; pin `aud`/`iss` in verification.
- **Source**: OWASP ASVS 5.0 V7, V9; CWE-613; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Session fixation and invalidation"

### WEB-12 Session fixation and invalidation · default P2
- **What to look for**: Session id not regenerated after login, privilege elevation or MFA completion; logout only deletes the frontend cookie, not the server session; password change does not kick other sessions.
- **How to confirm**: Record the session id before login and check whether it is the same after.
- **False positives**: Stateless JWT where login always issues a new token (but see WEB-11 for revocation).
- **Fix**: Express `req.session.regenerate()`; Django `login()` rotates by default; Spring `sessionFixation().migrateSession()`; Laravel `$request->session()->regenerate()`.
- **Source**: CWE-384; OWASP ASVS 5.0 V7; affaan-m/ECC@b38be6a7 skills/laravel-security "Session Management"

### WEB-13 Token storage and cookie attributes · default P2 (P1 when combined with XSS)
- **What to look for**: access/refresh tokens in `localStorage`; auth cookies missing `HttpOnly`/`Secure`, `SameSite=None` without reason; `Domain=.example.com` making the cookie readable by all subdomains.
- **How to confirm**: Inspect cookie attributes in DevTools; check whether any XSS could read the token.
- **False positives**: The cookie carries no authentication data; non-sensitive cookies JS must read (e.g. a CSRF double-submit token).
- **Fix**:
  ```ts
  res.cookie('sid', id, { httpOnly: true, secure: true, sameSite: 'lax', path: '/' });
  ```
- **Source**: CWE-1004, CWE-614; affaan-m/ECC@b38be6a7 skills/security-review "JWT Token Handling"; OWASP ASVS 5.0 V7

### WEB-14 Missing OAuth/OIDC/SSO binding · default P1 (P0 when accounts can be taken over)
- **What to look for**: Authorization requests without `state`, or callbacks that do not check it; public clients without PKCE; prefix/regex matching of `redirect_uri`; ID tokens without `aud`/`nonce` checks; automatically merging into an existing account by the email returned by a third party (IdPs that do not verify email); `client_secret` in the frontend.
- **How to confirm**: Complete authorization with an attacker account and send the callback link to the victim (login CSRF); log in as a same-email user via an IdP account with an unverified email.
- **False positives**: Mature libraries are used (NextAuth/Auth.js, Spring Security OAuth2 Client, authlib) and the default checks are not overridden.
- **Fix**: Bind `state` to the session, enable PKCE, match `redirect_uri` exactly; allow account linking only when `email_verified=true` and the user is already logged in.
- **Source**: OWASP ASVS 5.0 V10; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-oauth-misconfiguration; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Account linking and identity collision"

### WEB-15 Password reset / email verification flows · default P0
- **What to look for**: Reset tokens built from timestamps, sequential IDs, `Math.random`, MD5(email); no expiry; not invalidated after use; reset links built from the request's `Host` header (Host header injection sends the token to the attacker's domain); reset endpoints that accept an `email` array or an extra `email` parameter. Multi-code checks (recovery/backup codes, OTP lists) that dedupe before normalizing (`[...new Set(codes)].map(trim)`, comparing before `toLowerCase`/NFKC), so the same code with different whitespace/case counts as two; recovery codes not invalidated individually. Dedup/uniqueness/denylist checks must all come after normalization.
- **How to confirm**: Change `Host`/`X-Forwarded-Host` when triggering a reset and look at the domain in the email link; reuse the same token twice.
- **False positives**: The token is a ≥128-bit CSPRNG value, stored hashed, expires in 15–60 minutes, single-use, and the link domain comes from config.
- **Fix**:
  ```ts
  const token = crypto.randomBytes(32).toString('base64url');
  await db.reset.create({ data: { userId, hash: sha256(token), expiresAt: in30min } });
  const link = `${process.env.APP_URL}/reset?token=${token}`;   // never req.headers.host
  ```
  For multi-code checks, follow the order "normalize → dedupe → verify", require the matched stored hashes to be distinct, and invalidate each recovery code individually after use.
- **Source**: CWE-640; OWASP ASVS 5.0 V6; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Password reset and broader recovery"; bench ai-1 GHSA-vv8w-wg6r-hq56

### WEB-16 Login / OTP without brute-force protection, and user enumeration · default P2 (P1 when small-space codes can be brute-forced or enumeration forms part of a takeover chain)
- **What to look for**: Login, OTP/SMS code, invite code and coupon endpoints without attempt limits; 6-digit OTPs without an attempt cap; different messages for "user does not exist" and "wrong password"; sign-up/recovery endpoints revealing whether an account exists.
- **How to confirm**: Can you keep going after 100 consecutive wrong attempts on one account? Compare response bodies/status codes/timing.
- **Severity**: Generic "missing rate limiting" (login, invite codes, coupons, ordinary user enumeration) is P2, consistent with severity.md. Only two cases upgrade to P1: (1) OTP/2FA/password reset codes/recovery codes with a **small value space** (e.g. 6 digits) and no attempt cap or invalidation, so they can be exhausted within the validity window at the reachable request rate; (2) user enumeration is one link in an account takeover chain (e.g. enumerated accounts can be paired directly with the brute-forceable reset codes/OTPs above, or with a known weak password policy for bulk credential stuffing with no lockout at all). State the space size, validity window and reachable rate.
- **False positives**: The gateway/WAF has rate limiting configured for that path (requires config evidence).
- **Fix**: Rate limit and lock out per account + IP; invalidate the OTP after 5 failures; use uniform error messages.
- **Source**: CWE-307, CWE-204; OWASP API Security Top 10 2023 API2; OWASP ASVS 5.0 V6; bench web-1 (aligned with severity.md "missing rate limiting → P2")

### WEB-17 Open redirect · default P2 (P1 when used to steal codes via OAuth callbacks)
- **What to look for**: `res.redirect(req.query.next)`, `redirect(request.GET['url'])`, `return redirect()->to($request->input('return'))`; only checking `startsWith('/')` (bypassed by `//evil.com`, `/\evil.com`).
- **How to confirm**: `?next=//evil.com`, `?next=https:evil.com`.
- **False positives**: The target goes through an allowlist mapping.
- **Fix**:
  ```ts
  const u = new URL(next, APP_URL); if (u.origin !== new URL(APP_URL).origin) next = '/';
  ```
- **Source**: CWE-601; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### WEB-18 Trusting forgeable request headers · default P1
- **What to look for**: `X-Forwarded-For` used for IP allowlists/rate-limit keys; `Host`/`X-Forwarded-Host` used to build absolute links or select the tenant; services trust `X-User-Id`/`X-Role` (injected by the gateway) while the service port can be reached directly; Express `app.set('trust proxy', true)` trusting unconditionally.
- **How to confirm**: Send these headers from the client and see whether identity/rate-limit results change; check whether the service is exposed outside the gateway.
- **False positives**: The ingress proxy strips client-supplied headers of the same name, and the service is reachable only on a private network.
- **Fix**: Set `trust proxy` to the exact hop count or proxy subnet; build absolute URLs from config values; verify internal identity headers with mTLS or signatures.
- **Source**: CWE-290, CWE-348; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Host and forwarded-header trust"

### WEB-19 API keys stored in plaintext and non-constant-time comparison · default P2
- **What to look for**: API keys/personal access tokens stored in plaintext in the database; `if (key === stored)` comparing signatures/secrets; keys in URL query strings (logged, sent in Referer).
- **How to confirm**: Look at the storage column and the comparison function.
- **False positives**: The comparison is on hashed values of fixed length (timing differences are meaningless).
- **Fix**: Store `sha256(key)` + a prefix index; compare with `crypto.timingSafeEqual` / `hmac.compare_digest` / `MessageDigest.isEqual` / `subtle.ConstantTimeCompare` / `hash_equals`.
- **Source**: CWE-208, CWE-256; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "API-key scope and resource binding"

### C. Injection

### WEB-20 SQL injection: string concatenation in ORM raw APIs · default P0
- **What to look for**: `` prisma.$queryRawUnsafe(`...${x}`) ``, `sequelize.query('...'+x)`, `` knex.raw(`${x}`) ``, TypeORM `query()`/`` .where(`a = ${x}`) ``, SQLAlchemy `text(f"...")`, Django `raw()/extra()/cursor.execute(f"...")`, `JdbcTemplate` concatenation, JPA `createNativeQuery("..."+x)`, GORM `Where(fmt.Sprintf(...))`/`Raw`, Laravel `DB::raw`/`whereRaw("... $x")`.
- **How to confirm**: Trace whether the variable comes from the request (including second-order: stored in the DB first, then read back and concatenated).
- **False positives**: Prisma tagged templates `` $queryRaw`... ${x}` `` (parameterized automatically); values from code constants.
- **Fix**:
  ```ts
  await prisma.$queryRaw`SELECT * FROM users WHERE email = ${email}`;   // tagged template, not Unsafe
  ```
  ```python
  cursor.execute("SELECT * FROM users WHERE email = %s", [email])
  ```
- **Source**: CWE-89; OWASP Top 10 2025 A05; affaan-m/ECC@b38be6a7 skills/security-review "SQL Injection Prevention"; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-second-order-sql-injection

### WEB-21 Dynamic identifiers: controllable ORDER BY / column / table names · default P1
- **What to look for**: `ORDER BY ${req.query.sort}`, `.orderBy(sortField)`, dynamic table/column names, `LIMIT ${n}`; parameter placeholders cannot be used for identifiers, so AI often reverts to concatenation.
- **How to confirm**: `?sort=(CASE WHEN ...)`, `?sort=id;--`.
- **False positives**: Already mapped through an allowlist.
- **Fix**:
  ```ts
  const SORT = { created: 'created_at', name: 'name' } as const;
  const col = SORT[req.query.sort as keyof typeof SORT] ?? 'created_at';
  ```
- **Source**: CWE-89; OWASP ASVS 5.0 V1

### WEB-22 NoSQL injection: operator injection / `$where` · default P0
- **What to look for**: `User.findOne({ email: req.body.email, password: req.body.password })`, where a JSON body can pass `{"$ne": null}`; user input concatenated into `$where`/`$function`/`mapReduce`; Express `qs` parsing `?a[$gt]=` into an object.
- **How to confirm**: Can `{"email":"a@b.c","password":{"$ne":""}}` log in?
- **False positives**: Schema validation already forces the type to string; `mongo-sanitize`/Mongoose `sanitizeFilter` enabled.
- **Fix**:
  ```ts
  const { email, password } = z.object({ email: z.string(), password: z.string() }).parse(req.body);
  mongoose.set('sanitizeFilter', true);
  ```
- **Source**: CWE-943; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-nosql-injection-vulnerabilities; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "NoSQL injection"

### WEB-23 OS command injection · default P0
- **What to look for**: `` exec(`convert ${file}`) ``, `child_process.exec`, `subprocess.run(cmd, shell=True)`, `os.system`, `Runtime.exec(String)`, `exec.Command("sh","-c",x)`, PHP `shell_exec`/backticks; ffmpeg/ImageMagick/git/pdf tool wrappers.
- **How to confirm**: File names/arguments containing `;id`, `$(id)`, or argument injection starting with `-` (`--output=/etc/...`).
- **False positives**: Argument-array form with a fixed first argument and `--` before user values.
- **Fix**:
  ```ts
  execFile('convert', ['--', inPath, outPath]);          // no shell
  ```
  ```python
  subprocess.run(["convert", "--", in_path, out_path], check=True)
  ```
- **Source**: CWE-78; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Command injection"

### WEB-24 Server-side template injection (SSTI) · default P0
- **What to look for**: User input used as the **template source**: `render_template_string(user_input)`, `Template(user).render()`, `ejs.render(userStr)`, `Handlebars.compile(userStr)`, `pug.render`, Thymeleaf view names from the user (`return "redirect:"+x` / `__${x}__`), Twig/Blade string compilation; "user-defined email template" features.
- **How to confirm**: Enter `{{7*7}}`, `${7*7}`, `<%= 7*7 %>` and see whether the output is 49.
- **False positives**: User input is passed only as a template **variable**.
- **Fix**: Keep templates fixed and pass user values as context; when users need custom templates, use logic-less templates (Mustache) or a sandbox (Jinja2 `SandboxedEnvironment`).
- **Source**: CWE-1336; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-template-injection-vulnerabilities

### WEB-25 Dynamic code execution · default P0
- **What to look for**: `eval`, `new Function`, `vm.runInContext` (`vm` is not a sandbox), `setTimeout(string)`, `require(userPath)`/`import(userPath)`, Python `eval/exec`, `pickle` (see WEB-41), PHP `eval`/`preg_replace /e`/`assert(string)`, SpEL/OGNL/MVEL expression parsing of user input; "formula/rule engine" features.
- **How to confirm**: Trace whether the argument comes from the request or a database field users can write.
- **False positives**: The argument is a code constant.
- **Fix**: Use an allowlisted expression parser (e.g. `expr-eval` restricted mode, `ast.literal_eval`, SpEL `SimpleEvaluationContext`); or switch to a data-driven rule table.
- **Source**: CWE-94, CWE-917; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Eval injection"

### WEB-26 LDAP / XPath injection · default P1
- **What to look for**: `(&(uid=${user})(userPassword=${pw}))` concatenation; enterprise AD login integrations; XPath `//user[name='${x}']`.
- **How to confirm**: Does input `*)(uid=*))(|(uid=*` bypass the check?
- **False positives**: The library's escaping function is already used (`ldap.filter.escape_filter_chars`, Spring LDAP `LdapEncoder.filterEncode`).
- **Fix**: Apply RFC 4515 escaping to filter values; log in with a bind instead of comparing passwords in a filter.
- **Source**: CWE-90, CWE-643; OWASP ASVS 5.0 V1

### WEB-27 XXE: XML parser allows external entities · default P1
- **What to look for**: Default configuration of Java `DocumentBuilderFactory`/`SAXParserFactory`/`XMLInputFactory`; Python `lxml.etree.fromstring(..., resolve_entities=True)`; missing PHP `libxml_disable_entity_loader` (older versions); SAML, SVG, DOCX/XLSX upload parsing, SOAP.
- **How to confirm**: Submit XML containing `<!ENTITY x SYSTEM "file:///etc/passwd">`.
- **False positives**: Python `defusedxml`; Go `encoding/xml` (does not resolve external entities).
- **Fix**:
  ```java
  dbf.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
  ```
- **Source**: CWE-611; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "XXE injection"

### WEB-28 Prototype pollution (JS) · default P2 (P1 when a reachable gadget exists, such as template engine options/an `isAdmin` check)
- **What to look for**: Hand-written `deepMerge(target, req.body)`, old `lodash.merge/set/defaultsDeep`, recursive `Object.assign`, `obj[a][b] = v` with user-supplied paths.
- **How to confirm**: After `{"__proto__":{"isAdmin":true}}`, do new objects carry `isAdmin`?
- **False positives**: Fixed-field objects after schema validation; `Object.create(null)` containers.
- **Fix**: Reject `__proto__`/`constructor`/`prototype` keys; use `Map`; upgrade lodash to ≥ 4.17.21.
- **Source**: CWE-1321; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Prototype pollution and gadget chain"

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

### F. SSRF / files / deserialization

### WEB-37 SSRF: server requests user-supplied URLs · default P1 (P0 when cloud metadata/internal admin planes are reachable)
- **What to look for**: `fetch(req.body.url)`, `axios.get(imageUrl)`, `requests.get(url)`, `http.Get(u)`, `file_get_contents($url)`; webhook URLs, avatar/image proxies, link previews, PDF/screenshot rendering (Puppeteer opening user HTML), import-from-URL, OpenGraph fetching.
- **How to confirm**: `http://169.254.169.254/latest/meta-data/`, `http://localhost:6379`, `http://[::]`, decimal IPs, DNS rebinding, a 302 redirect into the internal network. Also try guard-bypass encodings: IPv4-mapped IPv6 (`[::ffff:127.0.0.1]`), NAT64 (`64:ff9b::/96`), a trailing-dot host (`localhost.`), carrier-grade NAT `100.64.0.0/10`, a redirect that replays the request body or credentials, and DNS pinning lost when the request goes through an environment proxy (`HTTP(S)_PROXY`).
- **False positives**: Only the path is controlled, not the host/scheme (e.g. `https://api.fixed.com/${id}`, but watch for `@`, `../` and encoding).
- **Fix**: Scheme allowlist + resolve DNS and reject private/loopback/link-local addresses + reuse the resolved result when connecting (prevents rebinding) + disable automatic redirects or revalidate after each redirect; enable IMDSv2 in the cloud; use a domain allowlist where feasible. In Node, `ssrf-req-filter`/`request-filtering-agent` can be used.
- **Source**: CWE-918; OWASP API Security Top 10 2023 API7; OWASP Top 10 2025 A01; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-blind-ssrf-exploitation

### WEB-38 Path traversal: user input concatenated into file paths · default P0 (arbitrary read/write)
- **What to look for**: `path.join(UPLOAD_DIR, req.query.file)`, `res.sendFile(name)`, `send_file(os.path.join(base, f))`, `new File(base, name)`, `filepath.Join`, `storage_path($name)`; S3 keys chosen by the user; `kid`/template names/language pack names concatenated into paths.
- **How to confirm**: `../../.env`, `..%2f`, absolute path `/etc/passwd`, Windows `..\`.
- **False positives**: File names are mapped from database IDs and the user passes only the ID.
- **Fix**:
  ```ts
  const p = path.resolve(BASE, name);
  if (!p.startsWith(path.resolve(BASE) + path.sep)) throw new Error('bad path');
  ```
  Go 1.24+ can use `os.OpenRoot`; in Python use `Path(base, f).resolve().is_relative_to(base)`.
- **Source**: CWE-22; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-directory-traversal-testing

### WEB-39 File upload · default P1 (P0 when executable scripts can be uploaded into the web directory)
- **What to look for**: Trusting only `Content-Type`/extension; saving the original file name; storing in `public/`, the webroot, or a bucket on the same domain as the site; serving `.svg`/`.html` directly from the same origin (stored XSS); no size limit; image libraries processing files directly (ImageMagick policy).
- **How to confirm**: Upload `shell.php`, `x.svg` containing `<script>`, `x.jpg.php`, an oversized file.
- **False positives**: Files are stored on a separate domain/bucket, served with `Content-Disposition: attachment`, with random file names.
- **Fix**: Extension + magic-bytes allowlist, random file names, storage outside the web root or on a separate domain, size limits, `Content-Type` and `nosniff` set on download, virus scanning where needed.
- **Source**: CWE-434; affaan-m/ECC@b38be6a7 skills/laravel-security "File Upload Security", skills/security-review "File Upload Validation"

### WEB-40 Extraction and archives: Zip Slip / decompression bombs · default P1
- **What to look for**: Iterating zip/tar entries and writing directly to `path.join(dest, entry.name)`; Python `tarfile.extractall()` without `filter`; no limit on total extracted size. High-level APIs that extract a whole archive in one call also belong here (not WEB-38): `AdmZip.extractAllTo`, `unzipper.Extract`, `tar.x`/`tar.extract`, `yauzl` loops writing to disk, `zipfile.extractall`, Go `archive/zip` loops; for these calls, assess entry names separately, and report that as a separate item from whether the archive path itself is controllable (WEB-38).
- **How to confirm**: Entry names containing `../../app/server.js`; files with high compression ratios.
- **False positives**: Dismiss only after reading the source of the extraction library at the **locked version** and confirming it resolves + prefix-checks every entry and rejects symlinks (e.g. Python 3.12+ `extractall(filter="data")`); state the version and the functions read in the conclusion. "The library should handle it" is not enough. Even when the imported content itself is low-trust (plugins, skill packages, themes), still report Zip Slip separately, because it writes outside the plugin directory.
- **Fix**: Apply WEB-38's resolve + prefix check to every entry, reject symlink entries, limit entry count and total size.
- **Source**: CWE-22, CWE-409; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Resource and file handling"; bench ai-1 GHSA-rh66-4w74-cf4m

### WEB-41 Insecure deserialization · default P0
- **What to look for**: Python `pickle.loads`/`yaml.load` (not `safe_load`)/`jsonpickle`/`torch.load` on external data; Java `ObjectInputStream.readObject`, Jackson `enableDefaultTyping`/`@JsonTypeInfo(use=CLASS)`, XStream; PHP `unserialize($_COOKIE[...])`; Node `node-serialize`, reverse eval of `serialize-javascript`; .NET `BinaryFormatter`. Serialized objects in sessions/cookies/caches/message queues.
- **How to confirm**: Can the data be controlled or tampered with by the user (cookies, uploaded files, unsigned queue messages)?
- **False positives**: The data comes from a source you sign yourself (HMAC) and the key has not leaked.
- **Fix**: Switch to JSON + schema; `yaml.safe_load`; Java `ObjectInputFilter` allowlist; PHP `json_decode` or `unserialize($s, ['allowed_classes' => false])`.
- **Source**: CWE-502; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-insecure-deserialization; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Pickle injection" "YAML deserialization"

### G. Secrets and configuration

### WEB-42 Hardcoded secrets / committed `.env` · default P0 (production secrets)
- **What to look for**: `sk_live_`, `AKIA`, `ghp_`, `xox`, `-----BEGIN`, database URLs with passwords in source, `docker-compose.yml`, `application.yml`, Terraform, test snapshots, comments; `.env` not in `.gitignore`; secrets deleted from git history.
- **How to confirm**: `gitleaks git -v .` (including history).
- **False positives**: Placeholders, fake values in `.env.example`, default passwords for local docker test databases (which still must not match production).
- **Fix**: Move to environment variables/a secrets manager; **treat committed secrets as leaked and rotate them**; deleting the commit is not enough.
- **Source**: CWE-798; OWASP Top 10 2025 A04; affaan-m/ECC@b38be6a7 skills/security-review "Secrets Management"; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### WEB-43 Debug mode, error details and exposed admin endpoints · default P1 (P0 when heapdump/env/console are exposed)
- **What to look for**: Django `DEBUG=True`, Flask `debug=True` (Werkzeug console = RCE), Laravel `APP_DEBUG=true`, Spring Actuator `management.endpoints.web.exposure.include=*`, Express default error page returning stacks; Swagger/GraphQL introspection/Playground, `/debug/pprof`, `/metrics`, phpMyAdmin, Adminer open in production; error responses containing SQL, paths, internal IDs.
- **How to confirm**: Trigger a 500 and visit the paths above.
- **False positives**: Enabled only in local/development config, with evidence that the production config disables it.
- **Fix**: Explicitly disable in production config; make errors a generic message + correlation ID, with details only in logs; admin endpoints internal-only + authenticated.
- **Source**: CWE-489, CWE-209, CWE-215; OWASP Top 10 2025 A02, A10; affaan-m/ECC@b38be6a7 skills/django-security "Production Settings"

### WEB-44 Default credentials, seeded admins and dev backdoors · default P0
- **What to look for**: Seed scripts that create `admin/admin123` and also run in production; `if (process.env.NODE_ENV !== 'production') skipAuth()` (a misconfigured env var opens everything); `?debug=1` or an `X-Debug-User` header switching identity; `// TODO: add auth`; a magic test OTP `000000`; temporary `@PermitAll`.
- **How to confirm**: grep `TODO.*auth|skipAuth|bypass|backdoor|magic|000000|admin123`.
- **False positives**: Only in test code and not referenced by the production build.
- **Fix**: Backdoor switches off by default and effective only with an explicit `ALLOW_INSECURE_DEV=1` + a non-production domain; force a password change on first production start.
- **Source**: CWE-1392, CWE-489; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### WEB-61 Config-file write injection (.env/ini/yaml) and unauthenticated install wizards · default P1 (P0 when the install/first-setup endpoint is reachable anonymously, including the window after deployment before installation completes, and can be chained into execution)
- **What to look for**: `preg_replace`/string concatenation/`str_replace` writing request values into `.env`, `config.ini`, `settings.yaml`, `.properties`, `config.php` without rejecting newlines (CR/LF), quotes, `#`, `${...}` interpolation; `/setup`, `/install` and first-setup endpoints reachable anonymously in the "not initialized" state, or an "already installed" check that passes when the database errors (fail-open).
- **How to confirm**: Submit a value containing a newline, testing LF and CR separately (e.g. `db_name=x%0AMAIL_SENDMAIL_PATH=...`, then `%0D`), and check whether the file gains a new key after it is read back. A format-aware writer such as `configparser` is not safe by assumption: run the write-then-read round trip on the runtime the project uses; then find where the injected key is read (executing commands such as sendmail paths and `*_BINARY`/`*_PATH`, loading classes/drivers, `include`-ing files, deserializing) and confirm it chains into RCE or an authentication bypass; write out the full chain in the conclusion.
  - **Reachability**: Between a fresh deployment and the admin completing installation/first setup, the install endpoint itself is anonymously reachable (no extra condition such as a database failure is needed). Rate this window as **anonymously reachable**; do not downgrade on the grounds of "not reachable after installation". "Still reachable after installation because of fail-open" is a different root cause and gets its own item.
  - **Common execution chains**: Any config key of the "executable path/command line" kind can be the end point. Laravel: inject `MAIL_MAILER=sendmail` + `MAIL_SENDMAIL_PATH=<cmd>`, then trigger any outgoing mail (password reset, invite, notification) to execute the command; similar keys include `*_BINARY`, `*_PATH`, image/PDF converter paths, backup commands, switching `DB_CONNECTION` drivers to load classes, etc. `APP_DEBUG=true` is only information disclosure and cannot be the end of the chain.
  - **Severity**: Config writable and an execution chain found → RCE: P0 when anonymously reachable (including the install window), P1 when admin login is required; no execution/bypass chain found and only harmless keys can be changed → P2.
- **False positives**: Written values go through a strict allowlist (e.g. `^[A-Za-z0-9_.-]+$`) or a format-aware serializer (automatic escaping/quoting); installation requires a one-time token generated at startup.
- **Fix**: Reject CR/LF/quotes/`#`/`$`, or use a format-aware writer (the dump function of a dotenv/ini/yaml library) instead of regex replacement; protect the install wizard with a one-time token generated at startup and printed to the console, write a lock file and disable the route after installation, and fail closed when the install state check fails.
- **Source**: bench web-2 GHSA-37m5-936h-w455; CWE-93, CWE-15; CWE-306

### H. Cryptography

### WEB-45 Weak password storage algorithms · default P1
- **What to look for**: Plaintext, `md5`/`sha1`/`sha256(password)` (salted or not), reversible encryption of passwords, hand-rolled iterations; bcrypt cost < 10; comparing hashes with `===`.
- **How to confirm**: Look at the hash functions used at sign-up and login.
- **False positives**: Framework defaults (Django PBKDF2/Argon2, Laravel `Hash::make`, Spring `DelegatingPasswordEncoder`).
- **Fix**: Argon2id or bcrypt (cost ≥ 12): `await argon2.hash(pw)` / `bcrypt.hash(pw, 12)`; beware bcrypt's 72-byte truncation.
- **Source**: CWE-916, CWE-328; OWASP ASVS 5.0 V11; affaan-m/ECC@b38be6a7 skills/springboot-security "Password Encoding"

### WEB-46 Non-cryptographic randomness in security contexts · default P1
- **What to look for**: `Math.random()`, Python `random`, Java `java.util.Random`, Go `math/rand`, PHP `rand/mt_rand/uniqid` generating tokens, OTPs, reset codes, invite codes, session ids, file names, order numbers (when used as access credentials).
- **How to confirm**: Trace what the generated value is used for.
- **False positives**: Used only for UI, sampling, non-security IDs.
- **Fix**: `crypto.randomBytes` / `crypto.randomInt`, `secrets.token_urlsafe`, `SecureRandom`, `crypto/rand`, `random_bytes`.
- **Source**: CWE-338; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Cryptographic randomness issues"

### WEB-47 Encryption misuse and disabled TLS verification · default P1
- **What to look for**: AES-ECB, fixed/zero IVs, reused GCM nonces, encryption without authentication (CBC without MAC), home-made encryption; `rejectUnauthorized: false`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `verify=False`, `InsecureSkipVerify: true`, a `TrustManager` that trusts all certificates, often added to "fix an error".
- **How to confirm**: grep for the keywords above; look at where keys/IVs come from.
- **False positives**: Only connects to a local test container and never reaches production config.
- **Fix**: Use AES-256-GCM with a random 12-byte nonce or libsodium `secretbox`; restore certificate verification, and for an internal CA use a custom CA bundle instead of disabling verification.
- **Source**: CWE-327, CWE-295; OWASP ASVS 5.0 V11, V12; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Cryptography and secrets"

### I. Business logic and funds

### WEB-48 Trusting client-supplied amounts, prices and quantities · default P0
- **What to look for**: Order endpoints accept `price`/`total`/`discount`/`currency` and use them directly for charging; quantities can be negative/zero/fractional/huge; stacked coupons not validated; shipping and tax computed in the frontend; Stripe `amount` taken from the request body.
- **How to confirm**: Change to `price: 0.01`, `quantity: -5`, or switch `currency` to a smaller currency.
- **False positives**: The server re-fetches prices by product ID and recomputes the total; client values are only used for display comparison.
- **Fix**:
  ```ts
  const qty = z.number().int().min(1).max(100).parse(body.qty);
  const product = await db.product.findUniqueOrThrow({ where: { id: body.productId } });
  const amount = product.priceCents * qty;                // computed on the server
  ```
- **Source**: OWASP API Security Top 10 2023 API6; CWE-602, CWE-20; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Business logic"

### WEB-49 Race conditions: non-atomic check-then-update · default P0 (for balances/inventory/coupons/withdrawals)
- **What to look for**: `if (user.balance >= amt) { user.balance -= amt; save() }`; coupons `if (!coupon.used) { apply; coupon.used = true }`; purchase limits, lotteries, referral rewards, withdrawals, point redemption; in-memory locks in a distributed deployment.
- **How to confirm**: Send 20 identical requests concurrently (Turbo Intruder single-packet attack / `Promise.all`) and see whether more than one succeeds.
- **False positives**: A database unique constraint, row lock or conditional update already exists.
- **Fix**:
  ```sql
  UPDATE accounts SET balance = balance - $1 WHERE id = $2 AND balance >= $1;  -- check the affected row count
  ```
  Or `SELECT ... FOR UPDATE` inside a transaction, a unique index (`coupon_id, user_id`), idempotency keys.
- **Source**: CWE-362, CWE-367; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-race-condition-vulnerabilities

### WEB-50 Payment callbacks / webhooks not verified or reconciled · default P0
- **What to look for**: Stripe/PayPal/Alipay/WeChat Pay/Coinbase webhooks without signature verification; verifying against re-serialized parsed JSON (the raw body must be used); no reconciliation of amount, currency, order number, merchant ID; replayable callbacks causing duplicate fulfillment; a frontend redirect with `?status=success` marking the order paid.
- **How to confirm**: Forge a callback request; send the same event twice.
- **False positives**: The callback only triggers an active order-status query to the payment platform, and the query result is authoritative.
- **Fix**:
  ```ts
  const evt = stripe.webhooks.constructEvent(rawBody, req.headers['stripe-signature'], WHSEC);
  // idempotent by evt.id; check amount/currency/metadata.orderId against the stored order
  ```
- **Source**: CWE-345, CWE-347; OWASP Top 10 2025 A08; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Business logic"

### WEB-51 Missing replay protection and idempotency · default P1
- **What to look for**: Signed APIs without a timestamp/nonce; transfer/order/reward endpoints without idempotency keys; SMS sending and referral rewards that can be claimed repeatedly.
- **How to confirm**: Replay the same request twice and see whether the results stack.
- **False positives**: A database unique constraint naturally prevents duplicates.
- **Fix**: Sign `timestamp + nonce + body` with a 5-minute window and dedupe nonces in Redis; write operations accept an `Idempotency-Key` and persist the result.
- **Source**: CWE-294; OWASP API Security Top 10 2023 API6

### WEB-52 Skipping state machine steps · default P1
- **What to look for**: Order status set directly by the client (`PATCH /orders/:id {status:"paid"}`); shipping/download callable before payment completes; KYC/email verification/MFA steps skippable by calling later endpoints directly; refunding twice after cancellation.
- **How to confirm**: Call endpoints from later in the flow directly.
- **False positives**: The server checks the prerequisite state at every transition.
- **Fix**: An explicit state transition table + conditional updates `UPDATE ... SET status='shipped' WHERE id=? AND status='paid'`.
- **Source**: CWE-841; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Business logic: State machine violations"

### WEB-53 Amount precision and numeric overflow · default P2 (P1 when reliably arbitrageable)
- **What to look for**: Money computed with JS `number`/Python `float`/Java `double`; inconsistent rounding directions letting each transaction skim 0.005; integer overflow (Java `int` multiplication); currency conversion precision.
- **How to confirm**: Does repeatedly exchanging tiny amounts or splitting orders make a profit?
- **False positives**: Integer cents or Decimal/BigDecimal already used.
- **Fix**: Store integers in the smallest unit (cents), or use `Decimal`/`BigDecimal` + an explicit rounding mode; validate upper and lower bounds.
- **Source**: CWE-1339, CWE-190; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Numeric/quantity manipulation"

### J. Resources and rate limiting

### WEB-54 No rate limiting and unbounded resource consumption · default P2 (P1 when paid endpoints such as SMS/email/LLM can be abused)
- **What to look for**: Expensive endpoints other than login (SMS, email, LLM, export, image processing) without rate limiting; pagination `limit` without a cap; no body/upload size limit; GraphQL without depth/complexity limits; user-controllable regexes (ReDoS).
- **How to confirm**: `?limit=1000000`; script repeated calls to the SMS endpoint.
- **False positives**: Configured at the gateway/WAF (check config evidence).
- **Fix**: Rate limit per user + IP (`express-rate-limit`, `django-ratelimit`, Bucket4j, Laravel `throttle`); `limit = Math.min(limit, 100)`; `express.json({ limit: '1mb' })`.
- **Source**: OWASP API Security Top 10 2023 API4; CWE-770; affaan-m/ECC@b38be6a7 skills/springboot-security "Rate Limiting"

### K. Dependencies and supply chain

### WEB-55 Vulnerable dependencies, hallucinated package names and unpinned versions · default P2 (P0 when a reachable known RCE/auth-bypass CVE exists)
- **What to look for**: No lockfile, or CI using `npm install` instead of `npm ci`; AI-recommended package names that do not exist or were just registered (slopsquatting); typosquatted packages; `postinstall` scripts; dependencies with known high-severity CVEs; `curl | bash` installs; Docker base images on `latest`.
- **How to confirm**: `osv-scanner scan source -r .`; for new dependencies, check npm/PyPI publish date, download count, repository.
- **False positives**: The vulnerable function is unreachable in the project (state the reason).
- **Fix**: Commit lockfiles, use `npm ci`/`pip install --require-hashes` in CI; review new dependencies by hand; upgrade or replace vulnerable versions.
- **Source**: OWASP Top 10 2025 A03; CWE-1395, CWE-1357; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### L. Logging and privacy

### WEB-56 Secrets/PII leaked via logs and third-party reporting · default P2 (P1 when passwords, tokens or full card numbers reach logs)
- **What to look for**: `console.log(req.body)`, `logger.info(user)`, logging the `Authorization` header, middleware logging full requests/responses, Sentry without scrubbing; national ID/phone/email written into analytics events; tokens carried in URLs.
- **How to confirm**: Check the logging middleware and error-reporting config.
- **False positives**: Logging non-sensitive fields, or the URL itself (without tokens).
- **Fix**: Allowlist log fields + redaction (pino `redact`, structlog processor, Logback mask); scrub in Sentry `beforeSend`.
- **Source**: CWE-532; OWASP Top 10 2025 A09; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "precedents: logging"

### M. Cloud and IaC basics

### WEB-57 Public storage buckets and overly broad presigned URLs · default P0 (when user data is included)
- **What to look for**: Terraform `acl = "public-read"`, `block_public_policy = false`, Bucket Policy `Principal: "*"`; GCS `allUsers`; public Azure Blob containers; presigned URLs valid for days, generated from a user-supplied key (other users' files), upload presigned URLs without Content-Type/size limits.
- **How to confirm**: Access object URLs anonymously; request a presigned URL for another user's key.
- **False positives**: A dedicated static-asset bucket whose content is public by design.
- **Fix**: Enable Block Public Access; private bucket + CloudFront OAC; presigned keys generated by the server based on ownership, valid for minutes.
- **Source**: affaan-m/ECC@b38be6a7 skills/security-review/cloud-infrastructure-security.md; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md "Object and signed-URL policy confusion"

### WEB-58 Overly broad IAM and network exposure · default P1
- **What to look for**: `"Action": "*", "Resource": "*"`; apps using long-lived AccessKeys instead of roles; database/Redis/Elasticsearch security groups open to `0.0.0.0/0`; SSH 22 open to the internet; Kubernetes `LoadBalancer` Services exposing internal services; Lambda function URLs with `AuthType: NONE`.
- **How to confirm**: `trivy config .` / `checkov -d .`; review security groups and IAM policies.
- **False positives**: Development sandbox accounts only (requires evidence).
- **Fix**: Least-privilege policies (scoped Actions and ARNs); workload identity (IRSA, Workload Identity); databases on private networks only.
- **Source**: affaan-m/ECC@b38be6a7 skills/security-review/cloud-infrastructure-security.md "IAM" "Network Security"; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md "Workload identity overreach"

### WEB-59 Secrets in containers and build artifacts · default P1
- **What to look for**: Secrets written via Dockerfile `ARG/ENV` (left in image layers); `COPY . .` putting `.env` and `.git` into the image (no `.dockerignore`); running as root; CI logs printing secrets; frontend source maps deployed to production.
- **How to confirm**: `docker history --no-trunc`; check `.dockerignore`.
- **False positives**: Multi-stage builds where the secret is only used in a discarded stage (BuildKit `--secret` is still recommended).
- **Fix**: BuildKit `RUN --mount=type=secret`; exclude `.env*` and `.git` in `.dockerignore`; `USER node`/non-root.
- **Source**: CWE-538; OWASP Top 10 2025 A02; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md "Secret exposure across workload boundaries"

---

## Self-check flow (after writing or changing web code, before committing)

Run these in order against **this diff**, looking at only the relevant changes at each step:

1. **List entry points**: List the routes, controllers, server actions, GraphQL resolvers, webhooks, scheduled jobs and message consumers the diff adds or changes. For each entry point, write down "who can call it (anonymous/user/admin/internal)".
2. **Authentication**: Does every entry point go through authentication middleware? Are public ones intentionally public? Does identity come from signature-verified credentials (WEB-01, 08, 09)?
3. **Authorization**: Does every query that accesses data by ID/tenant have the owner/tenant condition in its `WHERE` (WEB-02, 03, 06)? Do admin functions have role checks (WEB-05)? Do ownership/sharing field changes and update/delete have checks independent of view (WEB-60)? Are the guards on new actions consistent with the other actions on the same resource (including inherited destroy/partial_update)?
4. **Input → sink**: For every request field, trace where it finally ends up: SQL/ORM raw, shell, template, HTML, URL request, file path, deserialization, `eval`, redirect, logs. Any hit → check against the items in groups C/D/F.
5. **Writing models**: Are DB writes done through a DTO/schema allowlist (WEB-04)? Do responses return only the needed fields (WEB-07)?
6. **Money and state**: Anything involving amounts, inventory, points, coupons, withdrawals or state changes → server-side recomputation (WEB-48), atomic updates (WEB-49), idempotency (WEB-51), prerequisite state checks (WEB-52), callback signature verification (WEB-50).
7. **Config and secrets**: Does the diff introduce secrets, new `NEXT_PUBLIC_` variables, `DEBUG`, CORS, CSRF exempt, `verify=False`, new IaC resources, request values written into config files, or install wizards (WEB-33, 35, 42–47, 57–59, 61)?
8. **Dependencies**: Do new dependencies really exist, are they well maintained, and are versions locked (WEB-55)?
9. **Run tools**: `semgrep scan --config p/default` + language packs, `gitleaks git -v .`, `osv-scanner scan source -r .` (installation in README). Tool results need manual confirmation of reachability and cannot be used as conclusions directly.
10. **Conclusion**: P0/P1 must be fixed before delivery; for anything that cannot be fixed, record the location, exploit path and impact, and have a human sign off on accepting the risk.

### Noise reduction: usually do **not** report the following (unless there is a concrete exploit path)
- Only a missing security header/cookie attribute, missing audit logs or missing hardening, with no reachable privilege escalation or leak (file as a P3 recommendation).
- "XSS" in ordinary React/Vue/Angular interpolation; missing permission checks in frontend code (the frontend is untrusted; report the issue on the backend).
- "SSRF" where only the URL path is controlled, not the host/scheme.
- Attacks that depend on the attacker controlling environment variables/CLI arguments; issues only in test files or docs.
- UUID-guessing issues (UUIDs are treated as unguessable, but they cannot replace authorization checks; see WEB-02).
- Theoretical race conditions: report only races involving funds, quotas or uniqueness constraints.

(The noise-reduction rules are adapted from the false-positive filtering guidance in anthropics/claude-code-security-review@0c6a49f1; this pack is stricter than upstream on rate limiting, race conditions and dependency vulnerabilities, because outsourced delivery requires the coverage.)

---

## Audit perspectives

For a full audit, go through the four perspectives separately (they can be split across four sub-agents in parallel); each perspective reports "the list of entry points checked + findings", so you do not see only the most obvious issues. Every P0/P1 finding must include `file:line`, the exploit path and the impact (see severity.md).

### 1. Access control
- Build a route × role matrix: the identity each route requires, the middleware actually attached, and whether the owner/tenant condition is present.
- Build an **authorization matrix (entry point × action)** (put it in an appendix of the internal report): for every action of every route/ViewSet/Controller (including inherited list/retrieve/create/update/partial_update/destroy, custom `@action`, bulk/test/preview/upload), list the caller identity, the permission/policy actually in effect, and the object-level condition. **One row per action**: list/retrieve/create/update/partial_update/destroy, every `@action`/custom route and every bulk endpoint each get their own row; do not write merged rows such as "CRUD", "create/update" or "rest same as above". Each row also answers "should this action be exposed from a business point of view" (a share-link ViewSet that only needs create but inherits list/retrieve/destroy is a finding by itself). **Check both halves of compound permission checks**: for conditions like `owner == user or user.is_staff`, `has_perm(...) or obj.is_public`, "non-superusers cannot set is_superuser", ask for each branch "who controls this half, and can a regular user satisfy or bypass it". For example, a guard that blocks only `is_superuser` but lets the equally privileged `is_staff`/`role` through, or that compares only a boolean in `request.data` (the string `"true"` bypasses `is True`) instead of `validated_data`. Look especially for three asymmetries: (1) create/update are guarded but destroy/bulk/custom actions are not; (2) an endpoint overrides `permission_classes`, skips `authorize()` or only attaches `IsAuthenticated`; (3) write actions reuse the read check (WEB-60).
- Find "multiple paths to the same resource": REST + GraphQL + export + bulk + admin panel + webhook; the weakest one is the effective policy.
- Test every ID parameter (path, query, body, header, nested objects) with the mental model of two regular accounts + two tenants.
- Items: WEB-01–07, WEB-18, WEB-36, WEB-57, WEB-58, WEB-60.

### 2. Injection and input
- Trace source → sink from every entry point (HTTP, queue messages, uploaded file contents, third-party callbacks, user data in the database), including second-order (stored then used) and field-name/key-name injection.
- Search especially for: `$queryRawUnsafe|\.raw\(|whereRaw|text\(f|execute\(f|Sprintf.*SELECT|exec\(|shell=True|eval\(|new Function|render_template_string|innerHTML|dangerouslySetInnerHTML|v-html|\|safe|\{!!|pickle|yaml\.load|unserialize|readObject|fetch\(|requests\.get|sendFile|path\.join`.
- Items: WEB-20–30, WEB-37–41, WEB-61 (request values written into config files and then executed).

### 3. Authentication and sessions
- For each credential type (password, session, JWT, refresh token, API key, OAuth code, reset token, OTP), walk through: issue → store → transmit → verify → refresh → revoke.
- Enumerate every door into the same account (login, SSO, magic link, reset, email rebinding, admin impersonation); the effective strength is that of the weakest door.
- Items: WEB-08–19, WEB-34, WEB-35, WEB-42–47.

### 4. Business logic and funds
- Draw a state machine for every flow involving money, points, inventory, quotas or entitlements: which steps can be skipped, replayed, run concurrently or rolled back.
- Check whether the server recomputes all amounts, treats the payment platform's verified callback/active query as authoritative, and is idempotent.
- Try negative numbers, zero, huge values, decimals, currency units, 20 concurrent requests, duplicate callbacks.
- Items: WEB-48–54, plus the related WEB-02, WEB-04.

---

## Further reading
- OWASP Top 10 2025: https://owasp.org/Top10/
- OWASP API Security Top 10 2023: https://owasp.org/API-Security/editions/2023/en/0x11-t10/
- OWASP ASVS 5.0: https://github.com/OWASP/ASVS
- OWASP Cheat Sheet Series: https://cheatsheetseries.owasp.org/
- CWE Top 25: https://cwe.mitre.org/top25/
- PortSwigger Web Security Academy: https://portswigger.net/web-security
- trailofbits/skills (CC-BY-SA-4.0, link only): https://github.com/trailofbits/skills
