# sec-web items: business logic, funds and resources

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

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
