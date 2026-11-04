# sec-web items: authentication and sessions

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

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
