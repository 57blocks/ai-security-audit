# Card web/auth: prove who the caller is, and keep that proof hard to steal, guess or replay

**Use when** writing or changing sign-up, login, logout, password storage or change, sessions and cookies, JWT issue or verification, refresh tokens, API keys or personal access tokens, password reset, email verification or email change, magic links, invites, MFA, OAuth/OIDC/SSO login or account linking, or any code that generates a secret value.

## Requirements
Pick the ones this code needs and write them as task requirements. Prefer the framework's or a maintained library's implementation (Django auth, Laravel Fortify/Sanctum, Spring Security, Auth.js, Passport, authlib) over hand-written flows; the requirements below are what that implementation must do and what custom code adds.

1. **Passwords are hashed with Argon2id or bcrypt (cost ≥ 12)** or the framework's default hasher, and checked with the library's verify function. The password is not trimmed, lowercased or truncated; length is 8 to a fixed maximum (e.g. 128 characters; with bcrypt reject inputs over 72 bytes) checked before hashing. (WEB-45, WEB-95)
2. **Login does not reveal which part was wrong.** Unknown user and wrong password return the same status, body and roughly the same time (verify against a dummy hash when the user is missing). Sign-up, reset and resend return the same response whether or not the account exists. (WEB-16)
3. **Guessing is capped where the guess space is small or the target is an account.** Login, OTP, recovery-code and invite-code endpoints count failures per account (canonical username) and per IP with an atomic counter (`INCR`, `UPDATE … SET n = n + 1 RETURNING n`); an OTP is invalidated after 5 failures; credentials and codes must be strings (an array of guesses → 400). (WEB-16, WEB-101)
4. **Sessions rotate and end on the server.** Regenerate the session id on login, privilege change and MFA completion; logout destroys the server-side session; password change, password reset and MFA reset revoke the user's other sessions and refresh tokens. (WEB-12, WEB-11)
5. **Auth cookies are `HttpOnly`, `Secure`, `SameSite=Lax` (or `Strict`), `Path=/`, with no `Domain` wider than needed.** Access and refresh tokens are not stored in `localStorage`. (WEB-13)
6. **JWTs are verified, never only decoded.** Verify with the algorithm pinned on the server (`algorithms: ["RS256"]`), a key from server config or a configured JWKS URL, and require `exp`, `iss` and `aud` to be present and match. Never take the key from the token (`jku`, `x5u`, embedded `jwk`, unvalidated `x5c`); `kid` only selects from the local key set. (WEB-08, WEB-09, WEB-11)
7. **Tokens are short-lived, typed and revocable.** Access tokens live ≤ 15 minutes; refresh tokens are random, stored hashed, single-use (rotated on each refresh) and deleted on logout. Each token purpose (access, refresh, reset, email verification, invite, download) has its own `typ`/`aud` or key, so one cannot be used as another. Role changes and account disable take effect on the next request: check a per-user `authz_version`/`tokens_valid_after` or reload roles on refresh. (WEB-11, WEB-79, WEB-83)
8. **Signing and session secrets are strong and required.** Read from the environment or a secret manager with no fallback; fail at startup when missing or shorter than 32 random bytes; one key per purpose. (WEB-10, WEB-11)
9. **Every secret value comes from a CSPRNG** with ≥ 128 bits: session ids, tokens, reset codes, invite codes, API keys, share links (`crypto.randomBytes`, `crypto.randomUUID`, `secrets.token_urlsafe`, `SecureRandom`, `crypto/rand`, `random_bytes`). Never `Math.random`, `random`, timestamps, UUIDv1/v7 or ObjectIds. Numeric OTPs use `crypto.randomInt` / `secrets.randbelow`. (WEB-46)
10. **API keys are stored as hashes and compared in constant time.** Generate a random key with a short public prefix, show it once, store `sha256(key)`, look up by prefix or hash and compare with `timingSafeEqual` / `hmac.compare_digest` / `hash_equals`. Scopes, tenant and project come from the key record, not the request. Keys travel in a header, never in the URL. (WEB-19, WEB-79)
11. **Reset, verification, magic-link and invite tokens are single-use, short-lived and hashed.** 32 random bytes, stored as a hash with `expires_at` (15–60 minutes for reset) and consumed atomically (`… WHERE hash = ? AND used_at IS NULL AND expires_at > now()`); a new request invalidates earlier ones. The link's scheme and host come from config, never from `Host`/`X-Forwarded-*`. Mail goes to the address stored on the account, not the request value. Completing a reset does not re-enable a disabled account. (WEB-15, WEB-18, WEB-83)
12. **Email or phone change applies only after the new address confirms,** with the token bound to that exact new address; the old address is notified. (WEB-15, WEB-77)
13. **Sensitive account changes need fresh proof in the same request:** current password or a current factor for password, email, phone, MFA, passkeys, OAuth links, API key creation, payout details and account deletion; a step-up token is bound to user, session and action and expires within minutes. (WEB-77, WEB-76)
14. **MFA is a session state, not a redirect.** After the password step the session is `pending_mfa`; authenticated routes accept only `full`. Every door that creates a session (reset completion, magic link, SSO, legacy API login) goes through the same completion function. A TOTP step is accepted once. (WEB-76)
15. **OAuth/OIDC uses `state` bound to the session, PKCE (S256), `nonce` for OIDC and an exact `redirect_uri`.** Users are identified by `iss` + `sub`. An external identity is linked to an existing account only by a signed-in user who started the link, never automatically by matching email. The backend never logs a user in from a client-posted email, user id or token without verifying the token was issued to this client (`aud`/`azp`). Invite tokens are bound to the invited email and tenant. (WEB-14)
16. **Secrets are never logged:** no passwords, tokens, codes, cookies or `Authorization` headers in logs, errors or analytics. (WEB-56)

## Template
```text
login(req):
  {username, password} = parse(req.body)                 # strings, length-capped (web/input)
  key  = canonical(username)
  if attempts.incr(key, ip) > LIMIT: return 429           # 3  atomic counter
  user = Users.findByCanonical(key)
  ok   = verifyHash(user ? user.hash : DUMMY_HASH, password)   # 1 2  same work either way
  if not user or not ok or user.disabled: return 401 "invalid credentials"
  attempts.reset(key)
  session.regenerate(); session.user = user.id; session.state = user.mfa ? "pending_mfa" : "full"   # 4 14
  setCookie(sid, httpOnly, secure, sameSite=lax)          # 5

requestReset(req):
  user = Users.findByCanonical(canonical(parse(req.body).email))
  if user and not user.disabled:
    token = randomBytes(32)                               # 9
    Resets.invalidateFor(user); Resets.insert(user.id, sha256(token), now + 30 min)   # 11
    mail(user.email, CONFIG.APP_URL + "/reset?token=" + token)
  return 202 "if the account exists, we sent a link"      # 2

verifyAccessToken(t):
  return jwtVerify(t, KEY_FROM_CONFIG, algorithms=["RS256"], issuer=ISS, audience=AUD,
                   required=["exp","iss","aud","sub"], typ="at+jwt")     # 6 7
```

## Wrong vs right
```ts
// Wrong: guessable token, stored in clear, no expiry, link host from the request
const token = Date.now().toString(36) + Math.random().toString(36).slice(2);
await db.user.update({ where: { email: req.body.email }, data: { resetToken: token } });
await sendMail(req.body.email, `https://${req.headers.host}/reset?token=${token}`);

// Right: 256-bit token, only its hash stored, 30-minute expiry, base URL from config, stored address
// (user loaded by canonical email; the response is the same 202 whether or not it exists)
const token = crypto.randomBytes(32).toString("base64url");
const hash = crypto.createHash("sha256").update(token).digest("hex");
await db.passwordReset.deleteMany({ where: { userId: user.id } });
await db.passwordReset.create({ data: { userId: user.id, hash, expiresAt: new Date(Date.now() + 30 * 60_000) } });
await sendMail(user.email, `${config.APP_URL}/reset?token=${token}`);
// Consume atomically: UPDATE password_resets SET used_at = now()
//   WHERE hash = $1 AND used_at IS NULL AND expires_at > now() RETURNING user_id
```

## Negative tests to write
- Unknown user and wrong password give byte-identical responses; attempt N+1 on one account → 429 or locked.
- `{"password": ["a","b"]}` and `{"code": ["111111","222222"]}` → 400.
- Session cookie value before and after login differs; the old cookie after logout → 401; another device's session after password change → 401.
- JWT with `alg: none`, an HS256 token signed with the RS256 public key, a token without `exp`, with a wrong `aud`/`iss`, expired, or with a key in its own `jwk` header → 401.
- A refresh token used twice → second use rejected; a reset or email-verification token sent as `Authorization: Bearer` → 401.
- Reset token reused, used after expiry, or an older token after a newer request → rejected. Reset requested with `Host: evil.test` → link still uses `APP_URL`.
- Password or email change without the current password → 403. After the password step of an MFA account, an API call → 401.
- OAuth callback with a missing or foreign `state` → rejected; login with an IdP identity whose email matches an existing local account does not sign into that account.
- An API key with one character changed → 401; a read-only key on a write endpoint → 403.

Framework specifics (express-session, Passport, Auth.js, Django auth, Spring Security, Sanctum, Go JWT libraries): your `fw-*` file, section "auth".
