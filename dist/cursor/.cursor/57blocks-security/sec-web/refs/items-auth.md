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
- **What to look for**: `verify` without `algorithms`; the same verify function accepts both RS256 and HS256 (public key used as HMAC secret); fetching public keys from the token header's `jku`/`x5u`; `kid` concatenated into a file path or SQL; verification keys taken from the token's own embedded `jwk` or `x5c` header (`jose` `EmbeddedJWK`, `jwt.decode(t, key=header['jwk'])`, `x5c` chain used without validating it to a configured root).
- **How to confirm**: Craft an `alg:none` token, or an HS256 token using the public key as the HMAC key; sign a token with a fresh local key pair and embed its public key in `jwk` — it must be rejected.
- **False positives**: The library version rejects `none` by default and only one key type is configured (pinning explicitly is still recommended).
- **Fix**: Pin the algorithm and key source on the server; look up `kid` only in a local key set.
  ```python
  jwt.decode(tok, PUBLIC_KEY, algorithms=["RS256"], audience=AUD, issuer=ISS)
  ```
- **Source**: mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-jwt-algorithm-confusion-attack, performing-jwt-none-algorithm-attack; CWE-347; OWASP ASVS 5.0 V9; ASVS 5.0 9.1.3; PortSwigger Web Security Academy "JWT attacks"; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "JWT verification and claim binding"

### WEB-10 Weak or default JWT/session secrets · default P0
- **What to look for**: `process.env.JWT_SECRET || 'secret'`, `'changeme'`, README example keys used in production; hardcoded Django `SECRET_KEY`, Laravel `APP_KEY`, Flask `secret_key`; HS256 secrets shorter than 32 random bytes.
- **How to confirm**: Test with `jwt_tool`/hashcat wordlists; search the code for fallback values.
- **False positives**: Only test config files, and production startup fails with an error when the variable is missing.
- **Fix**: Fail at startup when missing.
  ```ts
  const secret = process.env.JWT_SECRET; if (!secret || secret.length < 32) throw new Error('JWT_SECRET missing');
  ```
- **Source**: CWE-798, CWE-1391; OWASP Top 10 2025 A04; affaan-m/ECC@b38be6a7 skills/django-security "Secret key"

### WEB-11 Token claims and lifecycle: missing or unenforced exp/aud/iss, purpose binding, no revocation · default P2 (P1 when replayable across services)
- **What to look for**: Tokens issued without `exp` or access tokens valid 30+ days; verification does not check `aud`/`iss` (service A's token works on service B); tokens still valid after logout/password change/ban; refresh tokens not rotated.
  - Checks switched off: `ignoreExpiration: true`, `verify_exp: False`, `options={"verify_aud": False}`, `nbf` ignored, `clockTolerance`/`leeway` of hours.
  - Claims checked only when present: a token *without* `exp`/`aud`/`iss` passes (Symfony OIDC handler GHSA-29fc-p6c4-24cg). Presence must be required (PyJWT `options={"require": ["exp","iss","aud"]}`, jose `requiredClaims`).
  - Signatures not bound to a purpose: one HMAC key/salt signs session cookies, reset links, unsubscribe links and download URLs; salts that are prefixes of each other or concatenated with the name (Django `get_signed_cookie(name, salt=…)`/`signing.dumps(salt=…)` collision GHSA-h7pc-vwp9-298g). Token-type confusion is WEB-79.
  - Revocation that does not delete: logout/revoke code that calls a proxy model or cache and never checks the row is gone (DRF `TokenProxy.delete()` GHSA-xw6w-gcfp-cf8m).
  - Role demotion or disable not reflected in long-lived claims (`role` in the JWT until `exp`) — see WEB-83.
- **How to confirm**: Call with a valid token from another service/environment; check whether the old token still works after a password change; in a test, sign a token without `exp`/`aud` using the real key and check it is rejected; after logout, query the token table.
- **False positives**: Short-lived tokens (≤15 minutes) + server-revocable refresh tokens.
- **Severity**: A suspended/deactivated user keeps using their own old credentials (no access to anyone else's permissions) → P3. A privileged user keeping privileges after demotion is WEB-83 (P1).
- **Fix**: Short-lived access tokens; refresh tokens stored in the DB, rotated on single use and revoked on password change; pin `aud`/`iss` in verification and require `exp`/`aud`/`iss` to be present; a distinct salt or key per token purpose; assert revocation removed the record.
- **Source**: OWASP ASVS 5.0 V7, V9; CWE-613; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Session fixation and invalidation"; ASVS 5.0 9.2.1, 8.3.2; CWE-347; GHSA-29fc-p6c4-24cg, GHSA-h7pc-vwp9-298g, GHSA-xw6w-gcfp-cf8m

### WEB-12 Session fixation and invalidation · default P2
- **What to look for**: Session id not regenerated after login, privilege elevation or MFA completion; logout only deletes the frontend cookie, not the server session; password change does not kick other sessions.
  - Framework defaults that do not rotate: Apache Shiro ≤2.1.0 default config (GHSA-fcvm-3cpj-f9qx; login code must `subject.logout()` or invalidate before `login()`), Spring WebFlux login without `changeSessionId` (GHSA-4hfh-6x8g-gwpp), Tomcat rewrite rules that carry `;jsessionid` (GHSA-23hv-mwm6-g8jf).
  - Deleted sessions resurrected: logout that deletes keys from the session hash instead of resetting it, so the cookie store re-saves it (rack-session GHSA-vpfw-47h7-xj4g, GHSA-9j94-67jr-4cqj — use `reset_session`).
  - Persistent-login cookies that rebuild a session after logout are WEB-82.
- **Also check**: what each security change (email change, password change, first MFA enrolment, factor removal, recovery-code regeneration) leaves valid. Outstanding reset, confirmation and magic-link tokens must be revoked (an old reset link that, when redeemed, writes back the address it was issued for undoes an email change); other sessions and remembered devices must end when 2FA is first enabled, not only on password change; assurance fields cached on the identity (`available_aal`, `mfa_enabled`) and read by session checks must be recomputed from the current factor set.
- **Also check**: impersonation ("log in as user", support "view as") and admin actions run in a customer's context. The impersonation session must not appear in the target's session list with a usable id; "stop impersonating" must restore the admin only from the admin's own original session, not for whoever presents the impersonation cookie; permissions or flags set on a shared context (cart, sales-channel or session context) for the admin action must be removed when it ends instead of persisting into the customer's later requests.
- **How to confirm**: Record the session id before login and check whether it is the same after; after logout, replay the old cookie against an authenticated endpoint.
- **False positives**: Stateless JWT where login always issues a new token (but see WEB-11 for revocation).
- **Fix**: Express `req.session.regenerate()`; Django `login()` rotates by default; Spring `sessionFixation().migrateSession()`; WebFlux `WebSession.changeSessionId()`; Laravel `$request->session()->regenerate()`; Rails `reset_session` on logout.
- **Source**: CWE-384; OWASP ASVS 5.0 V7; affaan-m/ECC@b38be6a7 skills/laravel-security "Session Management"; ASVS 5.0 7.2.4, 7.4.1; GHSA-fcvm-3cpj-f9qx, GHSA-4hfh-6x8g-gwpp, GHSA-23hv-mwm6-g8jf, GHSA-vpfw-47h7-xj4g; GHSA-5www-jxvf-vrc3 (Discourse), GHSA-xfp9-qqfj-x28q (OpenProject), GHSA-wc43-73w7-x2f5 (ORY Kratos); HackerOne 493324 (GitLab impersonation), GHSA-9wrv-g75h-8ccc (Shopware)

### WEB-13 Token storage and cookie attributes · default P2 (P1 when combined with XSS)
- **What to look for**: access/refresh tokens in `localStorage`; auth cookies missing `HttpOnly`/`Secure`, `SameSite=None` without reason; `Domain=.example.com` making the cookie readable by all subdomains.
- **How to confirm**: Inspect cookie attributes in DevTools; check whether any XSS could read the token.
- **False positives**: The cookie carries no authentication data; non-sensitive cookies JS must read (e.g. a CSRF double-submit token).
- **Fix**:
  ```ts
  res.cookie('sid', id, { httpOnly: true, secure: true, sameSite: 'lax', path: '/' });
  ```
- **Source**: CWE-1004, CWE-614; affaan-m/ECC@b38be6a7 skills/security-review "JWT Token Handling"; OWASP ASVS 5.0 V7

### WEB-14 Missing OAuth/OIDC/SSO binding, account linking and invite acceptance · default P1 (P0 when accounts can be taken over)
- **What to look for**: Authorization requests without `state`, or callbacks that do not check it; public clients without PKCE; prefix/regex matching of `redirect_uri`; ID tokens without `aud`/`nonce` checks; automatically merging into an existing account by the email returned by a third party (IdPs that do not verify email); `client_secret` in the frontend.
  - Implicit/mobile/SPA flows where the client POSTs `{access_token, email, user_id}` to the backend and the backend logs in by the posted email/id instead of calling userinfo (or token introspection) and checking the token was issued to *this* client (`aud`/`azp`).
  - Code or token leaking from the callback/error page: third-party scripts, images or analytics on the callback page (Referer; set `Referrer-Policy: no-referrer`), `postMessage(code, '*')`, tokens in URL fragments read by other scripts.
  - `redirect_uri` checks that allow path traversal or extra path to an allowlisted host (`/callback/../redirect?url=`, `/callback%2f..`), reaching an open redirect or user-content page (link WEB-17).
  - Multiple IdPs (IdP mix-up): `state`/`nonce`/PKCE verifier not bound to the provider id/issuer chosen at the start, no `iss` response-parameter check (RFC 9207), callback route that trusts a `provider` query param (Auth.js GHSA-x445-f3h2-j279); AS metadata whose `issuer` is not compared.
  - Account linking (how an external identity is matched to a local user: WEB-85): link/unlink/relink endpoints without a current session, without fresh auth (WEB-77), or with callback state not bound to the account that started linking; unlinking the last login method; relinking an external id already attached to another account.
  - Invite acceptance: invite token not bound to the invited email or tenant, accepted by any signed-in user, or reused to join another tenant; role taken from the accept request (see WEB-84).
  - OIDC back-channel logout tokens accepted without signature/`aud`/`events`/`typ` checks.
  - Every other artefact the flow hands out (recovery, invite and enrollment tokens, request ids, MFA challenges) must be bound to its user, flow, client and site: WEB-132.
- **How to confirm**: Complete authorization with an attacker account and send the callback link to the victim (login CSRF); log in as a same-email user via an IdP account with an unverified email; with two local test IdPs, start login with IdP A and finish with B's callback; accept an invite for `a@test` while signed in as `b@test`.
- **False positives**: Mature libraries are used (NextAuth/Auth.js, Spring Security OAuth2 Client, authlib) and the default checks are not overridden; a single IdP (mix-up does not apply).
- **Fix**: Bind `state` to the session, enable PKCE, match `redirect_uri` exactly; allow account linking only when `email_verified=true` and the user is already logged in; store `{state, nonce, verifier, provider, issuer}` together and check all on callback; identify users by `iss`+`sub`, never by posted email; bind invites to the invited address and tenant.
- **Source**: OWASP ASVS 5.0 V10; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-oauth-misconfiguration; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Account linking and identity collision"; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "OAuth/OIDC request and callback binding"; ASVS 5.0 10.2.2, 10.5.3, 10.5.5, 6.8.1; PortSwigger Web Security Academy "OAuth authentication"; CWE-346, CWE-601; GHSA-x445-f3h2-j279

### WEB-15 Password reset / email verification flows · default P0
- **What to look for**: Reset tokens built from timestamps, sequential IDs, `Math.random`, MD5(email); no expiry; not invalidated after use; reset links built from the request's `Host` header (Host header injection sends the token to the attacker's domain); reset endpoints that accept an `email` array or an extra `email` parameter. Multi-code checks (recovery/backup codes, OTP lists) that dedupe before normalizing (`[...new Set(codes)].map(trim)`, comparing before `toLowerCase`/NFKC), so the same code with different whitespace/case counts as two; recovery codes not invalidated individually. Dedup/uniqueness/denylist checks must all come after normalization.
  - Mail sent to the request value instead of the account: reset/magic-link/confirmation sent to `model.Email`/`req.body.email` rather than the stored, canonical address of the matched user (ASP.NET Core Identity GHSA-x3vp-85cm-q97r; Auth.js Unicode-normalized `@` or quoted local part GHSA-7rqj-j65f-68wh, GHSA-5jpx-9hw9-2fx4). Normalize (NFKC) first, then reject CR/LF and a leading `-` in addresses (Laravel `email` rule CRLF GHSA-5vg9-5847-vvmq; links WEB-66, WEB-99). Scheme as well as host must come from config (bench web-7 GHSA-5fpx, see WEB-18).
  - Email/phone change: change applied before the new address is confirmed; confirmation token not bound to the exact new address (Devise `reconfirmable` race GHSA-57hq-95w6-v4fc); old address not notified; change allowed without re-auth (WEB-77).
  - Knowledge-based recovery: security questions, "mother's maiden name", birth date or last-4 of phone as the reset factor (P2).
  - Support/admin recovery: helpdesk or admin "reset password"/"change email"/"disable MFA" endpoints that need only public facts or a lower admin role, set a known password, or skip audit (see WEB-76 for MFA reset).
  - Initial passwords, activation and invite codes without expiry or forced change.
- **How to confirm**: Change `Host`/`X-Forwarded-Host` when triggering a reset and look at the domain in the email link; reuse the same token twice; request a reset for a Unicode or quoted variant of a test account's address and check which address receives mail; start an email change, then a second one, and confirm the first token.
- **False positives**: The token is a ≥128-bit CSPRNG value, stored hashed, expires in 15–60 minutes, single-use, and the link domain comes from config.
- **Fix**:
  ```ts
  const token = crypto.randomBytes(32).toString('base64url');
  await db.reset.create({ data: { userId, hash: sha256(token), expiresAt: in30min } });
  const link = `${process.env.APP_URL}/reset?token=${token}`;   // never req.headers.host
  ```
  For multi-code checks, follow the order "normalize → dedupe → verify", require the matched stored hashes to be distinct, and invalidate each recovery code individually after use. Send mail with `user.Email` from the database; store the new address with the email-change token and apply it only on confirmation.
- **Source**: CWE-640; OWASP ASVS 5.0 V6; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Password reset and broader recovery"; bench ai-1 GHSA-vv8w-wg6r-hq56; ASVS 5.0 6.4.1, 6.4.2; GHSA-x3vp-85cm-q97r, GHSA-7rqj-j65f-68wh, GHSA-5jpx-9hw9-2fx4, GHSA-5vg9-5847-vvmq, GHSA-57hq-95w6-v4fc; bench web-7 GHSA-5fpx-q3r6-qx4h

### WEB-16 Login / OTP without brute-force protection, and user enumeration · default P2 (P1 when small-space codes can be brute-forced or enumeration forms part of a takeover chain)
- **What to look for**: Login, OTP/SMS code, invite code and coupon endpoints without attempt limits; 6-digit OTPs without an attempt cap; different messages for "user does not exist" and "wrong password"; sign-up/recovery endpoints revealing whether an account exists.
  - Timing: `if (!user) return fail()` before any hash compare, so unknown users answer faster (compare against a dummy hash).
  - Counters that are easy to reset or race: per-IP or per-account failure counter reset by any successful login (attacker interleaves logins to their own account), lockout keyed on the raw username (case/whitespace variants; Tomcat `LockOutRealm`), read-check-increment instead of an atomic `INCR`/`UPDATE … SET n = n + 1 RETURNING` (parallel requests exceed the cap; link WEB-49).
  - Many guesses per request: `password`/`code` accepted as a JSON array and each element tried, batched GraphQL aliases (WEB-70), bulk verify endpoints.
- **One guess against many factors**: a code checked against every enrolled TOTP key (and every step in the window) multiplies the odds of each guess by the number of keys × window size; with a high per-user key cap and only a per-minute limit, there is no bound over hours or days. Count codes accepted per guess, and look for a long-window cap and a cap on enrolled keys.
- **Limits kept in a cache that can be empty**: attempt counters and used-code (replay) state stored in an object cache fail open when the cache is a no-op, per-server, evicted or down; check the cache backend the deployment defaults to and what a failed write does.
- **How to confirm**: Can you keep going after 100 consecutive wrong attempts on one account? Compare response bodies/status codes/timing; send `{"password": ["a","b"]}` to a local instance; fire 20 parallel wrong attempts against a cap of 5 and count how many were processed.
- **Severity**: Generic "missing rate limiting" (login, invite codes, coupons, ordinary user enumeration) is P2, consistent with severity.md. Only two cases upgrade to P1: (1) OTP/2FA/password reset codes/recovery codes with a **small value space** (e.g. 6 digits) and no attempt cap or invalidation, so they can be exhausted within the validity window at the reachable request rate; (2) user enumeration is one link in an account takeover chain (e.g. enumerated accounts can be paired directly with the brute-forceable reset codes/OTPs above, or with a known weak password policy for bulk credential stuffing with no lockout at all). State the space size, validity window and reachable rate.
- **False positives**: The gateway/WAF has rate limiting configured for that path (requires config evidence).
- **Fix**: Rate limit and lock out per account + IP; invalidate the OTP after 5 failures; use uniform error messages.
- **Source**: CWE-307, CWE-204; OWASP API Security Top 10 2023 API2; OWASP ASVS 5.0 V6; bench web-1 (aligned with severity.md "missing rate limiting → P2"); CWE-208, CWE-362; ASVS 5.0 6.3.1, 6.3.8; PortSwigger Web Security Academy "Authentication vulnerabilities" (flawed brute-force protection); Trail of Bits 2026 Wikimedia OATHAuth review (TOB-WIKI2FA-9, -26)

### WEB-17 Open redirect · default P2 (P1 when used to steal codes via OAuth callbacks)
- **What to look for**: `res.redirect(req.query.next)`, `redirect(request.GET['url'])`, `return redirect()->to($request->input('return'))`; only checking `startsWith('/')` (bypassed by `//evil.com`, `/\evil.com`).
- **How to confirm**: `?next=//evil.com`, `?next=https:evil.com`.
- **False positives**: The target goes through an allowlist mapping.
- **Fix**:
  ```ts
  const u = new URL(next, APP_URL); if (u.origin !== new URL(APP_URL).origin) next = '/';
  ```
- **Source**: CWE-601; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### WEB-18 Trusting forgeable request headers (forwarded, Host, Referer, path overrides) · default P1
- **What to look for**: `X-Forwarded-For` used for IP allowlists/rate-limit keys; `Host`/`X-Forwarded-Host` used to build absolute links or select the tenant; services trust `X-User-Id`/`X-Role` (injected by the gateway) while the service port can be reached directly; Express `app.set('trust proxy', true)` trusting unconditionally.
  - Host/forwarded headers selecting config, environment, tenant or a directory: `Host` joined into a config/env path or `user://<host>` (bench web-7 GHSA-v6jh: `Host: pages` loads a writable folder as config), per-host caches named from the header; scheme from `X-Forwarded-Proto`/`CloudFront-Forwarded-Proto` taken verbatim into absolute URLs and reset links (bench web-7 GHSA-5fpx); in-app proxies or multi-site routers choosing the upstream by `Host`.
  - `Referer` used as an access check ("request came from the admin page") — it is client-controlled.
  - The app's own outbound features (datasource or webhook proxy, link previews) send user-chosen headers back to itself, so a header-auth or IP trust that accepts any request reaching the app accepts them too (Grafana auth proxy `X-WEBAUTH-USER`, GHSA-ff5c-938w-8c9q).
  - `X-Original-URL`/`X-Rewrite-URL` honoured by the framework (Symfony/Laminas/IIS rewrite) so the routed path differs from the path a front-end ACL saw (link WEB-102).
  - Framework defaults: Echo `c.RealIP()`/`c.Scheme()` trust XFF/X-Forwarded-Proto unless `e.IPExtractor` is set (GHSA-246p-cpwv-v3jq); Django under ASGI maps `X-User_Id` and `X-User-Id` to the same `META` key, so a proxy that strips only the hyphen form is bypassed (GHSA-mvfq-ggxm-9mc5); Rack `req.host` accepts `@`, `/`, `?` and `Forwarded` allows semicolon injection (GHSA-g2pf-xv49-m2h5, GHSA-qfgr-crr9-7r49); Jetty/Tomcat `getServerName()` vs raw `Host` vs HTTP/2 `:authority` mixed in tenant or redirect logic; Starlette `request.url.hostname` rebuilt from Host (GHSA-jp82-jpqv-5vv3); Next.js `NextResponse.next({ headers: request.headers })` forwarding everything (GHSA-4342-x723-ch2f); Fastify hop-count `trustProxy` spoofable when the app port is reachable directly (GHSA-3m5p-2c4r-xxw2).
- **How to confirm**: Send these headers from the client and see whether identity/rate-limit results change; check whether the service is exposed outside the gateway; against a local instance, send `Host: canary-7x7.invalid` and `X-Forwarded-Proto: canary` and grep generated links, loaded config path and cache directory for the canary.
- **False positives**: The ingress proxy strips client-supplied headers of the same name (all spellings), and the service is reachable only on a private network. Whether that holds lives in proxy/network config outside the repo: report as needs-verification and name the header and the port the owner must check.
- **Severity**: P0 when the header selects code, templates or configuration that leads to code execution.
- **Fix**: Trust a proxy CIDR (`trust proxy: '10.0.0.0/8'`, `trustProxy: '<cidr>'`, `echo.TrustIPRange`); use a hop count only when the app port is reachable solely through the proxy; validate `Host` against an allowlist (Django `ALLOWED_HOSTS`, Rails `config.hosts`) and never map it to paths; build absolute URLs (scheme included) from config values; verify internal identity headers with mTLS or signatures.
- **Source**: CWE-290, CWE-348; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Host and forwarded-header trust"; CWE-293; PortSwigger Web Security Academy "HTTP Host header attacks"; GHSA-246p-cpwv-v3jq, GHSA-mvfq-ggxm-9mc5, GHSA-g2pf-xv49-m2h5, GHSA-qfgr-crr9-7r49, GHSA-jp82-jpqv-5vv3, GHSA-4342-x723-ch2f, GHSA-3m5p-2c4r-xxw2; bench web-7 GHSA-v6jh-qc33-h6gf, GHSA-5fpx-q3r6-qx4h; GHSA-ff5c-938w-8c9q (Grafana)

### WEB-19 API keys stored in plaintext and non-constant-time comparison · default P2
- **What to look for**: API keys/personal access tokens stored in plaintext in the database; `if (key === stored)` comparing signatures/secrets; keys in URL query strings (logged, sent in Referer).
- **How to confirm**: Look at the storage column and the comparison function.
- **False positives**: The comparison is on hashed values of fixed length (timing differences are meaningless).
- **Fix**: Store `sha256(key)` + a prefix index; compare with `crypto.timingSafeEqual` / `hmac.compare_digest` / `MessageDigest.isEqual` / `subtle.ConstantTimeCompare` / `hash_equals`.
- **Source**: CWE-208, CWE-256; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "API-key scope and resource binding"

### B2. Authentication extensions

### WEB-75 SAML signature not bound to the assertion used, missing assertion checks · default P0
- **What to look for**: SAML SP code around `ruby-saml`, `python3-saml`/`pysaml2`, `node-saml`/`passport-saml`/`samlify`/`xml-crypto`, `onelogin/php-saml`, Spring `OpenSaml4AuthenticationProvider`, `signxml`/`xmlsec`, or hand-rolled XML.
  - Signature wrapping (XSW): code verifies "a valid signature exists" (`checkSignature()`, `verify()` → true) and then reads identity with a fresh lookup (`getElementsByTagName('Assertion')[0]`, `//saml:NameID`, `xpath(...)[0]`) instead of the element the signature's `Reference URI` points to.
  - Canonicalization/comment tricks: `NameID` read via first text node vs `textContent` (`victim@corp.com<!---->.evil.test`); two XML parsers (one for verify, one for read).
  - Unsigned paths: `wantAssertionsSigned: false`, `wantAuthnResponseSigned: false`, `strict: False`, `allowUnsigned`, accepting an unsigned assertion inside a signed response or vice versa when the code reads the other; IdP cert taken from the message's `KeyInfo` instead of config.
  - Missing checks: `Audience` = our entity ID, `Recipient`/`Destination` = our ACS URL, `NotBefore`/`NotOnOrAfter` (also on `SubjectConfirmationData`), `InResponseTo` = a stored request id (or unsolicited responses accepted by design), `Issuer` = configured IdP; no assertion-ID replay cache until `NotOnOrAfter` (ASVS 6.8.3); DTDs enabled (WEB-27).
- **How to confirm**: In a unit test with a response from a local test IdP: edit the `NameID` and keep the signature; add a second unsigned assertion before the signed one; post the same response twice; change `Audience`. Each must fail. Check library versions against known XSW CVEs (ruby-saml CVE-2024-45409, CVE-2025-25291/25292; xml-crypto CVE-2025-29774/29775; samlify CVE-2025-47949).
- **Severity**: P2 when signature binding holds and only the replay cache or `InResponseTo`/time checks are missing (exploiting it needs a captured assertion).
- **False positives**: A maintained library on a fixed version, its validated assertion object is what the app reads, signed assertions required, IdP cert pinned from config.
- **Fix**: Use only the assertion object returned by the library's validation; require signed assertions; pin the IdP certificate; check Audience/Recipient/time/InResponseTo/Issuer; store consumed assertion IDs until expiry.
- **Source**: CWE-347, CWE-294; ASVS 5.0 6.8.2, 6.8.3; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "SAML signed-object and assertion binding"; CVE-2024-45409, CVE-2025-25291, CVE-2025-29775, CVE-2025-47949

### WEB-76 MFA binding and downgrade · default P1
- **What to look for**: Login state machine: session marked authenticated at the password step (`req.session.userId = u.id`) with MFA only a redirect, while API routes check `userId` and not `mfaVerified`/`aal`.
  - Alternate doors that mint a full session without MFA: password-reset completion that auto-logs-in, magic links, SSO/JIT login for accounts with local MFA, PAT/API key creation, legacy/mobile `/api/v1/login`, OAuth password grant, "remember this device" cookies not bound to user+device or not revoked on MFA reset (compare every call site that creates a session; see WEB-72 for legacy routes).
  - Enroll/replace/disable MFA, regenerate recovery codes, or add a phone without a current factor or password (WEB-77); MFA reset by support or by email link alone (ASVS 6.4.4); SMS factor enrolled without verifying the number.
  - Code binding: TOTP accepted twice within its window (no last-used timestep), wide windows (`window: 10`), OTP not bound to the pending login (`mfa_token`/`userId` from the request body lets A's code finish B's login), `mfaRequired` decided on the client.
  - Recovery codes stored in plaintext, reusable or low-entropy (WEB-15, WEB-16 for attempt caps).
- **Also check**: other admin authentication policies ("SSO only / local login disabled", "users managed by IdP", "2FA required for destructive actions", "registration disabled") are enforced in every handler that authenticates or acts, not only in the login UI: local password-reset and set-password endpoints for SSO-managed users, local login and signup routes still mounted, recovery flows that create a local credential for federated users, and endpoints that take the password or a password-derived value in the body (`/account/destroy {email, authPW}`) and so skip 2FA. Grep every call of the password verifier and compare the policy checks around each. MFA challenges and "2FA pending" cookies shared across flows or logins: WEB-132.
- A recent-login (reauthentication) window is not a current factor: disabling or removing all keys of a type, or regenerating recovery codes, should ask for a code from a remaining factor, else a stolen session strips 2FA.
- **How to confirm**: With an MFA-enrolled test account: after the password step, call an authenticated API directly; finish a password reset and inspect the session's assurance state; submit the same TOTP twice; start logins for two test accounts and swap pending tokens.
- **False positives**: One central check of a session assurance level (`amr`/`aal`) on every route, and every session-creating path goes through it.
- **Fix**: Two distinct session states (`pending_mfa`, `full`) and auth middleware that accepts only `full`; a single `completeLogin(user, factors)` used by every door; store the last accepted TOTP step; require a current factor to change factors.
- **Source**: CWE-308, CWE-287, CWE-294; ASVS 5.0 6.3.4, 6.4.3, 6.4.4, 6.5.1, 6.6.1, 6.6.2; OWASP API Security Top 10 2023 API2; PortSwigger Web Security Academy "Authentication vulnerabilities" (multi-factor); cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "MFA enrollment and assurance downgrade"; Trail of Bits 2026 Wikimedia OATHAuth review (TOB-WIKI2FA-28); GHSA-gw4g-ww2m-v7vc (Metabase), GHSA-v8rf-pvgm-xxf2 (Discourse), HackerOne 2197244 (Mozilla Accounts)

### WEB-77 Re-authentication for sensitive account changes · default P2 (P1 when it completes an account takeover chain)
- **What to look for**: Password change without `currentPassword` (ASVS 6.2.3); email/phone change, MFA change, adding an OAuth link or passkey, API key creation, payout/bank details, account deletion with only a session; old email/phone not notified and no undo link.
  - Step-up not bound: `req.session.elevated = true` with no expiry or a long one, reused for every later action; step-up token not tied to user, session and action; IdP step-up results ignored (`auth_time`, `acr`/`amr`, `max_age` not checked — ASVS 6.8.4, 10.3.4).
- **How to confirm**: Logged in as a test account, call each change endpoint without the password; do a step-up for action X and then perform action Y; check the elevated flag's lifetime.
- **Severity**: P1 when a session-only attacker (XSS, CSRF, shared device, stolen cookie) can change the email or password and lock the owner out; say which session-theft path exists.
- **False positives**: Re-auth enforced server-side by a short-lived single-use step-up token checked in the same handler.
- **Fix**: Verify the current password or factor in the same request, or issue `{sub, sid, action, exp ≤ 5 min, jti}` step-up tokens consumed once; notify the old address.
- **Source**: CWE-620, CWE-306; ASVS 5.0 6.2.3, 7.5.1, 7.5.3, 6.8.4, 10.3.4; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Step-up binding and bypass"

### WEB-78 WebAuthn/passkey verification · default P1
- **What to look for**: Use of `@simplewebauthn/server`, `py_webauthn`, `webauthn4j`, `go-webauthn`, `webauthn-ruby`, or hand-rolled CBOR/COSE parsing:
  - `expectedChallenge` read from the request body, a global or a long-lived cookie, not the server session; challenge not deleted after use; short or non-random challenges (ASVS 6.7.2).
  - `expectedOrigin`/`expectedRPID` derived from the request `Origin`/`Host`, lists with wildcards, or verification of `clientDataJSON.origin` skipped.
  - Login maps the user from the client-supplied `userHandle` or `username` without checking the credential id belongs to that user.
  - Registration endpoint usable without an authenticated session or for a `userId` in the body (attaching a passkey to someone else's account; see WEB-14 linking).
  - `requireUserVerification: false` where the passkey is the only factor; `newCounter` not stored or regressions ignored, `credentialBackedUp`/`credentialDeviceType` ignored, where product policy relies on them.
- **Credential key strength at registration**: the accepted algorithms (no RS1) and key sizes (RSA modulus ≥ 2048, EC curves on the allowed list) are checked by the server; many libraries parse the COSE key without checking its size, so a 512-bit RSA credential registers and can be factored by anyone who reads the stored public key.
- **How to confirm**: In tests, replay a captured assertion (must fail: challenge consumed); register a credential for test user A, then submit it with B's `userHandle`; call the registration-options endpoint without a session.
- **False positives**: Challenge stored server-side per session and consumed; credential looked up by id and the user taken from the credential record.
- **Fix**:
  ```ts
  const cred = await db.credential.findUnique({ where: { id: resp.id } }); // user comes from cred.userId
  if (!cred) throw unauthorized();
  if (resp.response.userHandle && resp.response.userHandle !== cred.userHandle) throw unauthorized();
  await verifyAuthenticationResponse({ response: resp, expectedChallenge: session.challenge,
    expectedOrigin: ORIGIN, expectedRPID: RP_ID, credential: cred, requireUserVerification: true });
  delete session.challenge;
  ```
- **Source**: CWE-287, CWE-294, CWE-346; ASVS 5.0 6.7.2; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "WebAuthn and passkey verification"; Trail of Bits 2026 Wikimedia OATHAuth review (TOB-WIKI2FA-22)

### WEB-79 Token scope and type confusion · default P1
- **What to look for**:
  - API key/PAT records carry `scopes`/`tenantId`/`projectId`/`readOnly`, but handlers take the scope, tenant or project from the request (`req.body.projectId`, `X-Tenant-Id`) without comparing to the key record; scope checked only when the key is issued.
  - Resource server verifies the JWT but never checks `scope`/`scp`/`permissions` per endpoint (ASVS 10.3.2); publishable/public keys (`pk_…`) accepted on endpoints meant for secret keys.
  - Refresh, ID, email-verification, password-reset, invite, download or magic-link tokens signed with the same key and checked by the same `verify()` with no `typ`/`token_use`/`aud` distinction, so any of them works as an access token.
  - Tokens carrying a tenant/org claim not compared to the tenant in the URL/subdomain; one signing key across environments (staging token valid in prod; WEB-11). Introspection that answers for tokens of other clients: WEB-132; a token that can widen its own scope: WEB-134.
- **How to confirm**: On a local instance with two test tenants: use a read-only PAT on a write endpoint; send a reset or email-verify token as `Authorization: Bearer`; use tenant A's token on tenant B's host.
- **False positives**: Distinct keys or audiences per token type, and a central scope guard that every route declares.
- **Fix**: Set and check `typ` (`at+jwt`, RFC 9068) and a purpose-specific `aud`; derive tenant/project from the key record; declare required scopes per route and deny by default.
- **Source**: CWE-863, CWE-345; ASVS 5.0 9.2.2, 10.3.2; OWASP API Security Top 10 2023 API5; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "API-key scope and resource binding"

### WEB-80 mTLS and client-certificate identity · default P1 · needs-verification
- **What to look for**:
  - Identity read from proxy-set headers (`X-SSL-Client-S-DN`, `X-Client-Cert`, `X-Forwarded-Client-Cert`, `ssl-client-subject-dn`, `X-ARR-ClientCert`) while the app port is reachable without the proxy or the proxy does not overwrite incoming copies; nginx `ssl_verify_client optional`/`optional_no_ca` with the app checking header presence instead of `$ssl_client_verify = SUCCESS`.
  - Subject mapping by string: unanchored regex or `split(',')` on the DN (`CN=(.*?),`), Spring `subjectPrincipalRegex`/`SubjectDnX509PrincipalExtractor` (GHSA-293q-567p-wmwq, GHSA-2jrg-rf5x-568g), Symfony X509 DN regex (GHSA-ph86-p8f6-f9r2); CN vs SAN ambiguity; mapping on CN while several CAs are trusted; EKU not checked.
  - Revocation/lifecycle fail-open: CRL/OCSP fetch errors ignored, custom `VerifyPeerCertificate` returning `nil`, `InsecureSkipVerify`, expired or missing certs falling back to bearer-only or anonymous access.
- **How to confirm**: Locally, send the identity header straight to the app port; unit-test the DN parser with escaped commas and a second `CN=`.
- **False positives**: The app terminates TLS itself and maps the verified cert's SAN/fingerprint to a registered identity.
- **Needs verification**: Ask the owner whether the app port is reachable only from the TLS-terminating proxy, whether the proxy overwrites the header, and which CAs the proxy trusts.
- **Fix**: Map on the full certificate (SAN URI/SPIFFE ID or fingerprint) against a registered identity; `SubjectX500PrincipalExtractor`; network policy plus header overwrite at the proxy; revocation checks fail closed.
- **Source**: CWE-295, CWE-290; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "mTLS peer and application-identity confusion", "Certificate lifecycle fallback"; GHSA-293q-567p-wmwq, GHSA-2jrg-rf5x-568g, GHSA-ph86-p8f6-f9r2

### WEB-81 Self-built OAuth/OIDC authorization server · default P1
- **What to look for**: The repo serves `/authorize`, `/token`, `/register`, `/introspect` (custom code or `oidc-provider`, `node-oauth2-server`, Spring Authorization Server, `django-oauth-toolkit`, Doorkeeper, Duende/IdentityServer):
  - Authorization codes not consumed atomically (reusable; reuse should revoke tokens issued from it), lifetime > 10 min, not bound to `client_id` and `redirect_uri` at exchange.
  - PKCE optional for public clients, `plain` allowed, or `code_verifier` checked only when a challenge was sent (downgrade); implicit or password grants enabled; grants not restricted per client; response modes not restricted (ASVS 10.6.1).
  - `redirect_uri` matched by prefix/regex/host, or missing `redirect_uri` defaulting loosely (WEB-14 for the client side).
  - Open dynamic client registration (RFC 7591) without auth or metadata validation; the server fetches `logo_uri`, `jwks_uri`, `request_uri`, `sector_identifier_uri` (SSRF, WEB-37) or renders `client_name`/`logo_uri` on the consent page.
  - Confidential clients not authenticated at token/introspection/revocation/PAR endpoints; `private_key_jwt`/`client_secret_jwt` assertions accepted without a `jti` replay cache kept until `exp`; introspection returning `active: true` for tokens issued to another client (WEB-132); consent skipped for third-party or dynamically registered clients, or a "first-party" flag settable at registration (ASVS 10.7.1).
  - Refresh tokens for public clients not rotated with reuse detection (family revocation) and no absolute lifetime for sliding refresh.
- **How to confirm**: In tests or a local instance: exchange the same code twice; exchange without `code_verifier`; register a client whose `jwks_uri` points to a local canary listener and watch for the fetch.
- **False positives**: A hosted IdP (Auth0, Keycloak, Cognito, Entra) — then the facts are in IdP config, report as needs-verification.
- **Fix**: Single-use short codes bound to client and redirect URI; PKCE S256 required for public clients; exact redirect URI match; authenticated registration or strict metadata validation with egress controls; refresh rotation with reuse detection and an absolute lifetime.
- **Source**: CWE-863, CWE-294, CWE-601, CWE-918; ASVS 5.0 10.4.2–10.4.8, 10.4.10, 10.6.1, 10.7.1; PortSwigger Web Security Academy "OAuth authentication"; RFC 9700; GHSA-3p3g-vpw6-4w66 (ORY Hydra)

### WEB-82 Persistent-login ("remember me") tokens and encryption oracles · default P1
- **What to look for**:
  - Remember-me cookie built from user data: `base64(username:md5(password))`, `username:expiry:hmac` with a weak/default key (Spring `TokenBasedRememberMeServices` with MD5), plain user id; not stored server-side, so logout/password change/MFA reset cannot revoke it; not rotated on use; no absolute lifetime.
  - Token not bound to the user: provider looks up by series/token but does not compare the username (Symfony GHSA-cg23-qf8f-62rr); Shiro `rememberMe` age not verified server-side (GHSA-m8g6-vrr2-x7ff) — and its `cipherKey` (WEB-108).
  - Encryption oracles: endpoints that encrypt or decrypt user-supplied data with the same key and format as auth/session cookies (a "notification" cookie encrypted with the session key and shown decrypted in an error, share-link generators calling `encrypt(req.body.x)` with the auth key), letting a user mint a valid auth cookie; CBC decrypt errors that differ by padding (WEB-47).
  - Signing oracles: endpoints that sign or mint a value from request input with a key the app trusts elsewhere, such as a login URL signed for any `redirect_uri` and then followed with an identity token for that host. Validate the inputs against an allowlist before signing. Routes that consume such signed parameters but skip the verifier: WEB-74.
- **How to confirm**: Decode the cookie; on a local instance change the password and replay the old remember-me cookie; list every call site of the cookie's cipher/key.
- **False positives**: Random ≥128-bit selector:validator token, validator stored hashed, rotated on use, deleted on logout/password change.
- **Fix**: Selector:validator scheme with server-side storage and per-user revocation; separate keys per purpose (WEB-11).
- **Source**: CWE-565, CWE-613, CWE-330; ASVS 5.0 7.4.1; PortSwigger Web Security Academy "Authentication vulnerabilities" (stay-logged-in cookie), "Business logic vulnerabilities" (encryption oracle); GHSA-cg23-qf8f-62rr, GHSA-m8g6-vrr2-x7ff; GHSA-35vc-w93w-75c2 (Pomerium, Cure53 POM-01)

### WEB-83 Authorization changes that do not take effect · default P1
- **What to look for**:
  - Roles, permissions, tenant memberships copied into JWT claims or the session at login (`token.role`, `req.session.isAdmin`) and trusted until expiry with no per-user version check; permission caches (`@Cacheable` on `getPermissions`, Redis role cache) without eviction on change.
  - Disabled/suspended/deleted users: the disabled check lives only in the HTML login, while OAuth tokens, PATs, API keys, sessions, WebSocket connections/rooms, SSE subscriptions, scheduled jobs and webhooks keep working. Admin API paths that authorize by policy role and skip `disabled?` (bench web-8 GHSA-62j4: a disabled moderator's OAuth token still passes admin policies).
  - Disable flags honoured by one check and ignored by another: the guard "is the target a super admin?" ignores disabled groups while login-time authorization still grants through them (bench web-7 GHSA-mh59). List every function that computes effective permissions and compare how each treats `enabled`/`disabled`/`deleted`.
  - Removed team members keeping access through cached shares or invites (WEB-87 for derived copies).
  - Containers moved or transferred (subgroup to a new parent, project to another group) without recomputing inherited memberships in the same transaction, so the old parent's members keep access (GitLab HackerOne 1751258; WEB-02).
- **Also check**: account-recovery and activation flows that write the account state: password reset, invite or setup links, email verification, magic-link sign-in. Code that sets `status = active` or clears `locked`/`disabled`/`deleted` on success (or takes `status` from the request) lets a disabled user undo the admin's decision by requesting a reset; these flows must refuse disabled accounts or leave the admin-imposed state unchanged (Vikunja GHSA-vq4q, FreeScout GHSA-jgj2).
- **How to confirm**: With two test accounts: demote or disable B, then replay B's existing session, token, PAT and WebSocket; check whether B can still call admin endpoints or re-enable itself.
- **Severity**: P1 when a privileged actor keeps privileged access or can undo its own demotion; a regular user keeping only their own access stays P3 (WEB-11).
- **False positives**: Short-lived access tokens (≤ 15 min) whose refresh reloads roles and checks the disabled state.
- **Fix**: One `effectivePermissions(user)` used by every check and reading current state; a `tokens_valid_after`/`authz_version` per user bumped on role change or disable and checked on each request; close live connections on change.
- **Source**: CWE-863, CWE-613; ASVS 5.0 7.4.2, 8.3.2; bench web-7 GHSA-mh59-vjm5-j5rc, web-8 GHSA-62j4-hvj7-px3f; https://github.com/go-vikunja/vikunja/security/advisories/GHSA-vq4q-79hh-q767, https://github.com/freescout-help-desk/freescout/security/advisories/GHSA-jgj2-x749-5wc7

### WEB-84 Auto-provisioned accounts inherit privileged defaults · default P1 (P0 when it grants admin or another user's data)
- **What to look for**: Every path that creates a user other than the admin UI — self-signup, SSO/OIDC/SAML JIT provisioning, reverse-proxy/header auth (`X-Remote-User`, `Remote-User`), hook or external-command auth, LDAP first login, invite acceptance, `POST /users` APIs:
  - A defaults template applied wholesale (`settings.Defaults.Apply(user)`, `Object.assign(user, defaults)`) that includes admin, execute/commands or permission flags meant as an admin-edited template.
  - Default scope/home of `.`, `/`, empty string or root meaning "everything"; per-user directory derived in one path (signup) but not in another (proxy/hook) (bench web-6 GHSA-j7jh).
  - Role from the request (`role` in the signup or invite-accept body; WEB-04), IdP group claims mapped to admin by default, "first user becomes admin" when no admin exists (link WEB-61).
- **How to confirm**: Put the provisioning paths side by side and compare which fields each sets; on a local instance with signup or proxy auth enabled, create a new user and inspect its permissions and scope.
- **False positives**: The template holds only non-privileged fields and the admin UI cannot put privileged ones in it.
- **Fix**: A least-privilege constructor shared by all provisioning paths; never copy privileged flags into self-provisioned users; derive a per-user scope and reject root.
- **Source**: CWE-269, CWE-276, CWE-1188; bench web-6 GHSA-5gg9-5g7w-hm73, GHSA-j7jh-37pf-mf8h, GHSA-7526-j432-6ppp

### WEB-85 Authorization from unverified or mutable attributes · default P1
- **What to look for**:
  - Rights from the email domain (`email.endsWith('@corp.com')` → staff, auto-join workspace) before `email_verified`, or with no `@` boundary (`evilcorp.com`; WEB-99, WEB-105).
  - Rights from username patterns (`startsWith('admin')`, `sys_*`) or the display name.
  - IdP-supplied `groups`/`roles`/`email` mapped to roles from IdPs that anyone can join (Entra `common`/multi-tenant, any Google account) without checking `iss`/`tid`/`hd`; `email_verified` taken from the client.
  - Roles computed once at signup or verification and not recomputed after an email change (verify `a@corp.com`, switch to a personal address, keep staff); a pending unverified address already used for domain checks.
- **Also check**: how each sign-in path resolves an external identity to a local user. Resolvers that match on the email local part, username or display name (`email.split('@')[0]`, Backstage `usernameMatchingUserEntityName`), that accept the same name from several enabled providers, or that take the IdP URL or issuer from the login request, let an account on another provider become the victim. Pre-account hijacking: OAuth login merged into an existing local account whose email was never verified, keeping that account's password and sessions; `email_verified` kept across an email change; and, when the app is itself an OIDC provider, an `email` claim released for an unconfirmed address. Key external users by `(issuer, sub)`, link only with a verified email on both sides, and clear the local password and sessions when linking.
- **How to confirm**: On a local instance: sign up with an unverified address on the privileged domain; verify, then change the email and check the role.
- **False positives**: Domain rules use the verified address only and are re-evaluated on every change; IdP trust is bound to one issuer/tenant.
- **Fix**: Derive privileges from server-owned assignments; if domain-based, use the verified address and recompute on change; check `tid`/`hd`/`iss` for multi-tenant IdPs.
- **Source**: CWE-807, CWE-863; ASVS 5.0 6.8.1; cloudflare/security-audit-skill@c1c8a8c1 WEB-PROTOCOL-AND-AUTH.md "Account linking and identity collision"; X41 Backstage 2022 SPBS-CR-22-09, SPBS-CR-22-10 (https://x41-dsec.de/static/reports/X41-Backstage-Audit-2022-Final-Report-PUBLIC.pdf), X41 Backstage 2024 BS-CR-24-01 (https://x41-dsec.de/static/reports/X41-Backstage-Audit-2024-Final-Report-Public.pdf); GHSA-m93w-4fxv-r35v (PocketBase); GHSA-c7xw-p58w-h6fj (Keycloak); HackerOne 922456 (GitLab); HackerOne 2401359 (Airflow / Flask-AppBuilder)

### WEB-132 Flow artefacts and credentials usable outside the user, flow, client or site that issued them · default P1 (P0 when it yields login as another user)
- **What to look for**: Each artefact a multi-step auth flow hands out or stores: recovery and email-stage tokens, invitation and enrollment tokens, MFA challenges kept in the session, "2FA pending" cookies, OAuth/OIDC request ids and approval handles, tokens sent to an introspection endpoint, session cookies in a process that serves several sites. The redeeming code must compare the artefact's stored `{user, flow/stage, client, site/tenant, session}` with the current context. Red flags:
  - One session key for every flow (`session["device_challenges"]`), or a pending-2FA cookie value that works in another login.
  - A later identification step that can pick a different user than the recovery or invite token named.
  - An introspection handler that authenticates the calling client and then returns `active: true` for any token, with no `token.client_id == caller` check.
  - An internal request id that is also the `state` returned to the client, so whoever started the flow can poll the approval endpoint for the code.
  - One cookie or session-encryption secret for every site of a multisite deployment.
- **How to confirm**: On a local instance with two test users and two flows, clients or sites: redeem flow X's token or challenge in flow Y; open A's recovery link, then enter B's username at the identification step; introspect client 1's token with client 2's credentials; replay site 1's session cookie on site 2; copy the 2FA-pending cookie from one login into another.
- **False positives**: The artefact is a random id whose server-side record holds the user, flow and client, and every consumer looks it up and compares them; separate keys per site or tenant.
- **Fix**: Store the binding with the artefact and check it on use; key challenge state by flow execution and stage; once a token names a user, freeze that user for the rest of the flow; introspection returns `active: false` for other clients' tokens; derive cookie keys per site; never expose an internal request id as the OAuth `state`.
- **Source**: CWE-287, CWE-639, CWE-384; Cure53 authentik ATH-01-014 (https://cure53.de/pentest-report_authentik.pdf); GHSA-8gfm-pr6x-pfh9, GHSA-3xf5-pqvf-rqq3, GHSA-9qwp-jf7p-vr7h (authentik); GHSA-vh7g-p26c-j2cw (Dex); GHSA-g9xm-f6q8-f2qw (Discourse); HackerOne 1050244 (Nextcloud)

### WEB-133 Empty, null and placeholder values satisfy security checks · default P1 (P0 when anonymous users reach admin actions or any user's data)
- **What to look for**:
  - A missing principal taking a privileged branch: `accountability = null`, `user = None` or `actor = undefined` treated as the internal/system identity; `if (!password) return true`.
  - Permission rules that substitute user variables (`$CURRENT_USER.roles`) into `_in`/`_nin`/`contains` conditions, where a null or empty array makes the rule vacuously true.
  - Lookups by secret key where the key can be empty, a default or a literal route placeholder (`/snapshots/:key` called with `":key"`), and `.first()`/`LIMIT 1` returns some row.
  - Verifiers with an early `return true` before the signature or key comparison ("expired → valid", "anonymous mode → skip"); "secure key" parameters checked only for presence.
- **How to confirm**: Unit-test each verifier and rule with `""`, `null`, `[]`, the literal placeholder and a random wrong value; each must deny. On a local instance, call REST, GraphQL and socket endpoints with no credentials and log the identity the handler sees; request by-key URLs with an empty key and with the route placeholder.
- **False positives**: The principal is built by a constructor that defaults to anonymous/public; the rule engine treats unresolved variables as deny; keys are validated as non-empty, fixed-length random values before the lookup.
- **Fix**: Make "system" an explicit principal never inferred from absence; empty or unresolved operands deny; reject empty or malformed keys and match the full key exactly; write verifiers default-deny, with every allow path passing the signature comparison. Errors that fail open: WEB-93; type coercion: WEB-101.
- **Source**: CWE-287, CWE-863, CWE-697; GHSA-849r-qrwj-8rv4, GHSA-hxgm-ghmv-xjjm (Directus); GHSA-69j6-29vr-p3j9 (Grafana); GHSA-7pjr-2rgh-fc5g (PrestaShop); CVE-2024-22212 / HackerOne 2248689 (Nextcloud Global Site Selector); HackerOne 2337427 (ownCloud oCIS)
