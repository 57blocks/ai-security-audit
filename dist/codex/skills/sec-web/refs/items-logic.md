# sec-web items: business logic, funds and resources

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### I. Business logic and funds


### WEB-48 Trusting client-supplied amounts, prices and quantities · default P0
- **What to look for**: Order endpoints accept `price`/`total`/`discount`/`currency` and use them directly for charging; quantities can be negative/zero/fractional/huge; stacked coupons not validated; shipping and tax computed in the frontend; Stripe `amount` taken from the request body; stock, clearance or per-customer limits checked per cart line, so the same product added as several lines passes (aggregate per product before checking; Shopware GHSA-8r6h-m72v-38fg).
- **How to confirm**: Change to `price: 0.01`, `quantity: -5`, or switch `currency` to a smaller currency.
- **False positives**: The server re-fetches prices by product ID and recomputes the total; client values are only used for display comparison.
- **Fix**:
  ```ts
  const qty = z.number().int().min(1).max(100).parse(body.qty);
  const product = await db.product.findUniqueOrThrow({ where: { id: body.productId } });
  const amount = product.priceCents * qty;                // computed on the server
  ```
- **Source**: OWASP API Security Top 10 2023 API6; CWE-602, CWE-20; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Business logic"; GHSA-8r6h-m72v-38fg (Shopware)

### WEB-49 Race conditions and non-atomic multi-step writes · default P0 (for balances/inventory/coupons/withdrawals; P1 for account/token state; P2 for other partial writes)
- **What to look for**: `if (user.balance >= amt) { user.balance -= amt; save() }`; coupons `if (!coupon.used) { apply; coupon.used = true }`; purchase limits, lotteries, referral rewards, withdrawals, point redemption; in-memory locks in a distributed deployment.
  **Multi-step and partial construction**: several writes for one business operation without a transaction or compensation (debit committed, credit fails; order paid, stock not reserved); objects created in one write and secured in a later one (row inserted public/ownerless, then owner/ACL set; file written, then permissions applied); one-time tokens, magic links and email-change confirmations consumed with read-then-delete instead of an atomic `DELETE … RETURNING`/conditional update; different endpoints racing on the same session/token fields (email change vs confirm, MFA enroll vs login, password reset vs reset-token issue).
- **Also check**: invariants enforced by counting first ("cannot delete or demote the last admin/owner", seat or member limits, exactly one primary address): `if (count() > 1) delete()` lets parallel deletes or demotions remove every admin; use a locked or conditional write that re-checks the count in the same statement (FreeScout GHSA-9vf2).
- **How to confirm**: Send 20 identical requests concurrently (Turbo Intruder single-packet attack / `Promise.all`) and see whether more than one succeeds. For multi-endpoint races, fire the two different requests in one burst (e.g. change email to a canary address and confirm the old token) and inspect the final state; for partial construction, read the object between the two writes or make the second write fail in a local instance.
- **False positives**: A database unique constraint, row lock or conditional update already exists; the steps run inside one DB transaction with the security fields set in the first insert.
- **Fix**:
  ```sql
  UPDATE accounts SET balance = balance - $1 WHERE id = $2 AND balance >= $1;  -- check the affected row count
  ```
  Or `SELECT ... FOR UPDATE` inside a transaction, a unique index (`coupon_id, user_id`), idempotency keys. Create objects with owner/ACL in the same insert; wrap multi-step operations in one transaction or an explicit saga with compensation.
- **Source**: CWE-362, CWE-367; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-race-condition-vulnerabilities; ASVS 5.0 2.3.3, 15.4.2; PortSwigger Web Security Academy "Race conditions" (multi-endpoint, partial construction); GHSA-x2wq-9x2f-fhj7 (Spring Security one-time-token reuse); GHSA-57hq-95w6-v4fc (Devise reconfirmable race); https://github.com/freescout-help-desk/freescout/security/advisories/GHSA-9vf2-mg4j-4v7f

### WEB-50 Payment callbacks / webhooks not verified or reconciled · default P0
- **What to look for**: Stripe/PayPal/Alipay/WeChat Pay/Coinbase webhooks without signature verification; verifying against re-serialized parsed JSON (the raw body must be used); no reconciliation of amount, currency, order number, merchant ID; replayable callbacks causing duplicate fulfillment; a frontend redirect with `?status=success` marking the order paid. Framework or vendor webhook bridges (Symfony Webhook/RemoteEvent parsers, SDK middleware) assumed to verify signatures but configured without a secret or not verifying at all; the HMAC algorithm or key id taken from the request (`X-Signature-Alg`, `sha1=` vs `sha256=` prefix chosen by the sender); non-constant-time signature comparison.
- **How to confirm**: Forge a callback request; send the same event twice; send a validly shaped event with a wrong signature to each webhook route, including ones handled by a library bridge, and confirm it is rejected.
- **False positives**: The callback only triggers an active order-status query to the payment platform, and the query result is authoritative.
- **Fix**:
  ```ts
  const evt = stripe.webhooks.constructEvent(rawBody, req.headers['stripe-signature'], WHSEC);
  // idempotent by evt.id; check amount/currency/metadata.orderId against the stored order
  ```
- **Source**: CWE-345, CWE-347; OWASP Top 10 2025 A08; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Business logic"; GHSA-rrj9-5q2j-4gvr, GHSA-59f3-vp2f-mp9w, GHSA-64hg-93w9-fc35, GHSA-55rj-x2vc-4whq (Symfony webhook parsers)

### WEB-51 Missing replay protection and idempotency · default P1
- **What to look for**: Signed APIs without a timestamp/nonce; transfer/order/reward endpoints without idempotency keys; SMS sending and referral rewards that can be claimed repeatedly.
  **Time and ordering**: expiry checks with `<=` vs `<` or date-only comparisons that grant an extra day; local time vs UTC, missing timezone on stored timestamps, client-supplied timestamps; tolerance windows for clock skew larger than the token lifetime; out-of-order or stale events (webhooks, queue messages, sync) applied without a version/sequence check so an older `subscription.active` overwrites a newer `canceled` (see WEB-73 for messaging).
- **How to confirm**: Replay the same request twice and see whether the results stack. Deliver two events for the same object in reverse order to a local instance and check the final state; test a token exactly at and one second past its expiry.
- **False positives**: A database unique constraint naturally prevents duplicates; events carry a monotonic version and handlers ignore older ones.
- **Fix**: Sign `timestamp + nonce + body` with a 5-minute window and dedupe nonces in Redis; write operations accept an `Idempotency-Key` and persist the result. Store UTC, compare full timestamps from the server clock, and apply events only when `event.version > row.version`.
- **Source**: CWE-294; OWASP API Security Top 10 2023 API6; CWE-613; cloudflare/security-audit-skill@c1c8a8c1 PROTOCOLS-RPC-AND-MESSAGING.md "Out-of-order and stale message acceptance"

### WEB-52 Skipping state machine steps · default P1
- **What to look for**: Order status set directly by the client (`PATCH /orders/:id {status:"paid"}`); shipping/download callable before payment completes; KYC/email verification/MFA steps skippable by calling later endpoints directly; refunding twice after cancellation. Failure paths that leave the machine in an advanced state: a later step fails (payment declined, provisioning error, email send fails) but the status set earlier is not rolled back, or the rollback restores a state that grants more than before (e.g. "pending" treated as active); time-based transitions (trial end, hold expiry) evaluated with the boundary issues in WEB-51.
- **How to confirm**: Call endpoints from later in the flow directly. In a local instance, make a later step fail (invalid card in test mode, unreachable mail server) and check the stored status and what it unlocks.
- **False positives**: The server checks the prerequisite state at every transition.
- **Fix**: An explicit state transition table + conditional updates `UPDATE ... SET status='shipped' WHERE id=? AND status='paid'`; advance the state only after the step succeeds, inside the same transaction as its side effects (see WEB-49).
- **Source**: CWE-841; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Business logic: State machine violations"; ASVS 5.0 2.3.1, 2.3.3

### WEB-53 Amount precision, numeric overflow and negative values · default P2 (P1 when reliably arbitrageable or when a bounds check is bypassed)
- **What to look for**: Money computed with JS `number`/Python `float`/Java `double`; inconsistent rounding directions letting each transaction skim 0.005; integer overflow (Java `int` multiplication); currency conversion precision.
  **Beyond money**: overflow, wraparound and sign errors in quantity, size, length, offset, page and limit arithmetic used for bounds checks (`offset + size <= max` overflowing, `int32` casts of `int64` lengths, `qty * price` in `int`); negative values accepted where only positive make sense (declared lengths, offsets, durations, counts, `limit=-1` meaning "all"); `parseInt`/`Number` on huge or exponent strings (`1e309` → `Infinity`, `NaN` comparisons that are always false).
- **How to confirm**: Does repeatedly exchanging tiny amounts or splitting orders make a profit? Feed `-1`, `0`, `2147483648`, `9007199254740993`, `1e309` and `NaN` to each numeric parameter that reaches a bounds or quota check and see whether the check still holds.
- **False positives**: Integer cents or Decimal/BigDecimal already used; schema validation with integer type and min/max on every path (see WEB-129 for schema-only checks).
- **Fix**: Store integers in the smallest unit (cents), or use `Decimal`/`BigDecimal` + an explicit rounding mode; validate upper and lower bounds; use checked arithmetic (`Math.addExact`, Go overflow checks) and reject non-finite numbers. Negative declared lengths in uploads: see WEB-97.
- **Source**: CWE-1339, CWE-190; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Numeric/quantity manipulation"; CWE-191, CWE-839; PortSwigger Web Security Academy "Business logic vulnerabilities" (unconventional input)

### J. Resources and rate limiting


### WEB-54 No rate limiting and unbounded resource consumption · default P2 (P1 when paid endpoints such as SMS/email/LLM can be abused)
- **What to look for**: Expensive endpoints other than login (SMS, email, LLM, export, image processing) without rate limiting; pagination `limit` without a cap; no body/upload size limit; GraphQL without depth/complexity limits (WEB-70). Regex and parser blowups are WEB-96; pre-auth cost is WEB-95.
  **Limits that do not hold**: body-parser/`express.json` `limit` strings that fail to parse (`'50 mb'`, env var undefined → `NaN`) and silently disable the cap; `app.use(multer().any())` mounted globally or without `limits.fileSize/fields/parts`, async `fileFilter` assumed to enforce size; Echo `middleware.Decompress()`/gzip without `BodyLimit` after decompression; unbounded in-memory maps, sets and caches keyed by user input (sessions, rate-limit buckets, per-IP state) and metric labels with user-controlled values (cardinality); quotas counted per API key, IP or route instead of per tenant/account (rotate keys to reset), reset on plan change or downgrade-upgrade, or decremented without a race guard (WEB-49).
- **Also check**: (a) allocations sized from a count or length the input declares (`make([]T, 0, len(fields))`, `vec![0u8; len]`, `new byte[len]`, `Buffer.alloc(hdr.length)`, `reserve(n)`) before any cap is applied; (b) streaming parsers with a fixed token limit whose error is ignored (Go `bufio.Scanner` stops at 64 KB lines unless `Buffer()` is set, and `scanner.Err()` must be checked); (c) length-prefixed binary or P2P frames on custom TCP/TLS listeners need a maximum frame size, a deadline on each read (a peer that sends fewer bytes than announced holds the task forever) and a cap on connections per peer (Stork STO-01-009, STO-01-010; NEAR MPC TOB-NEARONE-8, TOB-NEARONE-9).
- **How to confirm**: `?limit=1000000`; script repeated calls to the SMS endpoint. Print the effective parsed limit at startup; send a body just over the configured cap; create a second API key on one account and check whether the quota is shared.
- **False positives**: Configured at the gateway/WAF (check config evidence: report as needs-verification and name the gateway setting the owner must confirm).
- **Fix**: Rate limit per user + IP (`express-rate-limit`, `django-ratelimit`, Bucket4j, Laravel `throttle`); `limit = Math.min(limit, 100)`; `express.json({ limit: '1mb' })` with a numeric or validated value; bounded LRU caches; quotas keyed by account/tenant.
- **Source**: OWASP API Security Top 10 2023 API4; CWE-770; affaan-m/ECC@b38be6a7 skills/springboot-security "Rate Limiting"; cloudflare/security-audit-skill@c1c8a8c1 RESOURCE-EXHAUSTION-AND-AVAILABILITY.md "Unbounded buffering and cardinality", "Quota-accounting scope and reset gaps"; GHSA-v422-hmwv-36x6 (body-parser `limit`); GHSA-qvfw-j98x-7q72 (multer async `fileFilter`); GHSA-h7wr-284f-5qvc (Echo decompress); https://7asecurity.com/reports/pentest-report-stork-RC1.2.pdf STO-01-009, STO-01-010; https://github.com/trailofbits/publications/blob/master/reviews/2025-03-near-one-mpc-chain-signatures-securityreview.pdf TOB-NEARONE-8, TOB-NEARONE-9

### I2. Failure handling and abuse


### WEB-93 Fail-open on errors, missing config or dependency outage · default P1 (P0 when it bypasses authentication)
- **What to look for**: `catch` blocks in auth/permission/validation/payment code that return allow, call `next()`, or fall through (`except: pass`, `catch (e) { log(e) }` then continue, Go `if err != nil { log; }` without return); auth objects tested for truthiness (`if (req.auth)`, `if (session)`) when an error object can populate them — require `session?.user?.id`; token parsers that throw on malformed input and leave the request unauthenticated-but-continuing; missing secret/env var disabling verification (`if (!WEBHOOK_SECRET) return next()`); signature or decryption failure falling back to another decoder, key or format; rate limiter/captcha/feature-flag/policy service unreachable → allow; firewalls/filters that skip internal sub-requests or forwards to user-chosen paths (`failure_forward`, `RequestDispatcher.forward`); programmatic login (`$security->login($user)`, `login(request, user)`) skipping the user checker that blocks banned/unverified accounts; custom auth modules whose exceptions are not treated as failure. Install-state checks: WEB-61. A null principal, empty key or empty rule operand that passes the check: WEB-133.
- **How to confirm**: In a local instance, unset the secret, stop the dependency (Redis, policy service), send a malformed token or cookie, and call the protected endpoint with no or invalid credentials; it must deny. Grep `catch`/`except`/`rescue` inside middleware and guards.
- **False positives**: The error path returns 401/403/500 and stops the request; fallback is explicitly to a stricter mode.
- **Fix**: Default-deny: initialize `allowed = false`, return early on any error, refuse to start when security config is missing, and never fall back to a weaker verifier.
  ```ts
  try { user = await verify(token); } catch { return res.status(401).end(); }
  if (!user?.id) return res.status(401).end();
  ```
- **Source**: CWE-636, CWE-755, CWE-280; ASVS 5.0 16.5.2, 16.5.3; cloudflare/security-audit-skill@c1c8a8c1 RESOURCE-EXHAUSTION-AND-AVAILABILITY.md "Retry storm and fail-open amplification"; GHSA-8fpg-xm3f-6cx3, GHSA-xmf8-cvqr-rfgj (Auth.js); GHSA-33qg-7wpp-89cq (rack-session decoder fallback); GHSA-6h46-9jf5-q59x (Symfony sub-request); GHSA-jxgr-3v7q-3w9v (Symfony programmatic login); GHSA-xcpr-7mr4-h4xq (Tomcat JASPIC)

### WEB-94 Promotion, referral, refund and trial abuse · default P2 (P1 when reliably monetizable)
- **What to look for**: Referral rewards without checks that referrer ≠ referee (same user, same payment method, same device/email alias like `a+1@`), or with loops (A refers B refers A); credits, points or referral bonuses not reversed on refund, chargeback or cancellation; free trials keyed on account or email so re-registration resets them; gift cards/store credit redeemable twice or convertible back to cash; expired, single-use or user-bound coupons accepted because only the code is checked; stacking rules enforced in the UI only; refunds to a different payment method than the charge.
- **How to confirm**: In a local/test-mode instance, refer a second test account you control, refund the qualifying purchase, and check whether the bonus remains; reapply an expired or used coupon via the API.
- **False positives**: Rewards vest only after the refund window; coupon validation (expiry, owner, use count, stackability) runs server-side at checkout. Atomicity of single-use redemption: see WEB-49.
- **Fix**: Model rewards as ledger entries linked to the source transaction and reverse them with it; validate coupon state server-side at payment time; bind trials to a payment instrument or verified identity.
- **Source**: CWE-840, CWE-837; PortSwigger Web Security Academy "Business logic vulnerabilities" (domain-specific flaws); OWASP API Security Top 10 2023 API6

### J2. Resources


### WEB-95 Pre-authentication work asymmetry · default P2 (P1 when one request pins a worker or core for seconds)
- **What to look for**: Login, signup, password reset and token endpoints that decode unbounded JSON/form bodies (no `MaxBytesReader`, `express.json` without `limit`) and hash arbitrarily long passwords with bcrypt/argon2/PBKDF2 at high cost; expensive work before the auth check or the earliest size/rate gate: decompression, image/PDF/XML parsing, signature verification with attacker-chosen keys (`jku`, large RSA), outbound calls (OIDC discovery, avatar fetch, webhook lookups), DB scans for unknown users.
- **How to confirm**: Send one bounded local request to the login endpoint with a 1 MB password and compare latency/memory with a normal one; check middleware order for where the body limit and rate limit sit relative to parsing.
- **False positives**: A gateway enforces body size and rate limits before the app (needs-verification: name the gateway setting); password length is capped before hashing.
- **Fix**: Cap body size and password length (e.g. 1 KB / 128 chars) before parsing and hashing; rate-limit pre-auth routes; defer expensive work until after authentication.
- **Source**: CWE-405, CWE-400; cloudflare/security-audit-skill@c1c8a8c1 RESOURCE-EXHAUSTION-AND-AVAILABILITY.md "Pre-authentication work imbalance"; bench web-6 GHSA-w5fm-68j4-fpc4

### WEB-96 Super-linear parsing and ReDoS · default P2 (P1 when reachable anonymously on a shared worker)
- **What to look for**: User-supplied regexes (`new RegExp(input)`, `re.compile(user)`, Mongo `$regex` from the request, search "regex mode") and user input concatenated into patterns without escaping (`_.escapeRegExp`, `re.escape`); patterns with nested or overlapping quantifiers (`(a+)+`, `(\w+\s?)*$`, `(.*,)*`) applied to request data in validators; app-defined route patterns that path-to-regexp turns into backtracking regexes (two or more params in one segment `/:a-:b`, sequential optional groups, several wildcards); XML entity expansion (billion laughs) and YAML alias/anchor expansion; image pixel floods (Pillow `MAX_IMAGE_PIXELS = None`, sharp `limitInputPixels: false`); recursive JSON/GraphQL depth without limits.
- **How to confirm**: Run the pattern locally against growing inputs (10, 20, 30 repetitions plus a mismatching tail) with a timeout and check for super-linear growth; check parser options for entity/alias/pixel limits.
- **False positives**: RE2/linear-time engines (`re2`, Go `regexp`, Rust `regex`), input length capped well below the blowup point, a regex timeout (`Regex` with `matchTimeout` in .NET).
- **Fix**: Escape user text in patterns; use RE2 for user-supplied regexes; rewrite ambiguous quantifiers; set entity/alias/pixel limits. Entity *disclosure* is WEB-27; NoSQL operators WEB-22.
- **Source**: CWE-1333, CWE-776, CWE-407; ASVS 5.0 1.2.9, 1.3.12; cloudflare/security-audit-skill@c1c8a8c1 RESOURCE-EXHAUSTION-AND-AVAILABILITY.md "Superlinear parsing, matching, or evaluation", "Decompression and representation amplification"; GHSA-rhx6-c78j-4q9w, GHSA-37ch-88jc-xwx2, GHSA-j3q9-mxjg-w52f, GHSA-27v5-c462-wpq7 (path-to-regexp)

### WEB-97 Work that outlives cancel, failure or validation · default P2 (P1 when cleanup deletes or writes outside the caller's scope or permissions)
- **What to look for**: Resumable/chunked uploads (TUS, S3 multipart) that accept negative or oversized declared lengths and mark the upload complete early, firing post-upload hooks, scanners or publishing on partial content; PATCH bodies copied without limiting to `length - offset`; jobs, exports and LLM calls that keep running after the client cancels, the request fails authorization, or the account is deleted; failure cleanup (`RemoveAll(path)`, `rm -rf`, `unlink`) running on a path that was not created by this request or was not checked for Delete permission; cleanup/eviction by an absolute path registered earlier (TTL caches, temp registries) that may have been swapped for a symlink since (TOCTOU).
- **How to confirm**: In a local instance, send `Upload-Length: -1` (or a declared length smaller than the body) and check whether completion hooks run; point an overwrite/upload at an existing directory and make the write fail, then check what the cleanup removed; read the eviction code for which path and filesystem handle it deletes through.
- **False positives**: Declared lengths validated as non-negative and within quota; cleanup only removes temp files created by the same request, through the user-scoped filesystem.
- **Fix**: Validate declared sizes; fire completion only when `offset == length` and the length is valid; propagate cancellation/deadlines to workers; clean up only resources the request created, through the same scoped handle and permission checks. Symlink handling: see WEB-103.
- **Source**: CWE-367, CWE-404, CWE-20; cloudflare/security-audit-skill@c1c8a8c1 RESOURCE-EXHAUSTION-AND-AVAILABILITY.md "Detached work after cancellation"; bench web-6 GHSA-ffx7-75gc-jg7c, GHSA-m9f5-2232-frp6, GHSA-c4fr-5f24-4wrj

### WEB-98 Remotely triggerable process crash · default P2 (P1 when one unauthenticated request takes down the whole service)
- **What to look for**: Errors thrown outside the framework's handler chain: Node async callbacks, timers and `EventEmitter` `'error'` without a listener, Express 4 `async` handlers without a wrapper (unhandled rejection exits Node ≥ 15); Go goroutines started from handlers without `recover` (net/http recovers only the handler goroutine), nil-map writes, unchecked type assertions, concurrent map read/write (a `fatal error` that `recover` cannot catch, even in the handler goroutine) and index access on decoded input, `log.Fatal`/`os.Exit` in request paths; Rust `unwrap()`/`expect()` on request data when built with `panic = "abort"` or outside a task the runtime isolates; `assert`s on input in production builds; single-process deployments with no supervisor or with one worker shared by all tenants.
- **Also check**: library calls that can return a nil result together with a nil error (Stork: miekg `dns.NewRR` returns `(nil, nil)` for some malformed records), and regex results (`FindStringSubmatch`) indexed after a looser prefix check passed; nil-check results before dereferencing even when `err == nil` (Stork STO-01-011, STO-01-002).
- **How to confirm**: Send a bounded set of malformed inputs (wrong JSON types, empty arrays, missing fields) to a local instance and watch whether the process exits or restarts; grep `go func(`, `.unwrap()`, `process.on('unhandledRejection'`.
- **False positives**: The error is caught by a framework boundary and returns 4xx/5xx; workers are isolated per request and restart transparently (lower impact, still a defect to report at P3).
- **Fix**: Wrap goroutines with `defer recover()`, use async error wrappers (Express 5 or `express-async-errors`), validate types before access, return errors instead of exiting, and run under a supervisor with several workers.
- **Source**: CWE-248, CWE-617, CWE-703; cloudflare/security-audit-skill@c1c8a8c1 RESOURCE-EXHAUSTION-AND-AVAILABILITY.md "Reachable fatal error or deadlock"; https://7asecurity.com/reports/pentest-report-stork-RC1.2.pdf STO-01-011, STO-01-002
