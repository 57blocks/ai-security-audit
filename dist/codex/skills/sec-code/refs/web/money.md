# Card web/money: prices, balances, payments and the webhooks that confirm them

**Use when** code computes a price, total, discount, fee or refund; changes a balance, wallet, credit, points, inventory, seat count or quota; redeems a coupon, gift card, referral or trial; creates a charge, transfer or payout; receives a payment provider webhook or callback; or moves an order, subscription or payout from one status to another.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **The server computes every amount.** The client sends ids and quantities only. Price, currency, discount, tax, shipping and total are loaded or computed on the server from the product, plan and coupon rows; body fields like `price`, `total`, `amount` or `currency` are not read. Pass the server-computed amount to the provider, never one from the request. (WEB-48)
2. **Integer minor units, bounded inputs.** Store and compute money as integers in the smallest unit (`amount_cents`, `bigint`) with the currency next to it, or as `Decimal`/`BigDecimal` with an explicit rounding mode; never JS `number` or `float` arithmetic on decimal amounts. Quantities are integers with a minimum of 1 and a business maximum; reject negative, zero where meaningless, fractional, non-finite and oversized values; multiply with overflow checks where the language wraps. (WEB-53)
3. **Balance, stock and quota changes are one atomic statement.** Write the check into the update and test the affected row count: `UPDATE accounts SET balance = balance - $1 WHERE id = $2 AND balance >= $1`. When several rows must change together, run them in one transaction with `SELECT … FOR UPDATE` on the rows read first. Never read, compare in application code, then write; an in-process mutex does not hold across instances. (WEB-49)
4. **"Only once" is a database constraint.** Single-use coupons, one redemption per user, one reward per referral and one fulfilment per order get a unique index (`UNIQUE (coupon_id, user_id)`, `UNIQUE (order_id)` on fulfilments). One-time tokens are consumed with a conditional update or `DELETE … RETURNING`, not read-then-delete. Count-based limits ("max 5 per user") are enforced in the same locked or conditional statement as the insert. (WEB-49, WEB-94)
5. **One business operation, one transaction.** Debit and credit, ledger entry and balance, order status and stock reservation commit together or not at all. Rows are created with their owner and final access fields in the first insert. A step that calls an external provider is recorded as pending first and completed by its confirmation, not assumed. (WEB-49, WEB-52)
6. **Mutating money endpoints are idempotent.** Create-order, charge, transfer, payout and refund accept an `Idempotency-Key` scoped to the caller; store key, request hash and response under a unique constraint; a replay returns the stored response, the same key with a different body returns 409/422. Pass an idempotency key to the provider as well (Stripe: `stripe.paymentIntents.create(params, { idempotencyKey })`). (WEB-51)
7. **Status changes follow an explicit transition table.** Define the allowed transitions (`pending → paid → shipped`, `paid → refunded`) in one place and apply them as conditional updates: `UPDATE orders SET status = 'shipped' WHERE id = ? AND status = 'paid'`. The client never sets `status`; later steps (ship, download, grant access) check the required prior state on the server. Advance the status only after the step succeeds, in the same transaction as its side effects; a failure leaves the previous state, never a more permissive one. (WEB-52)
8. **Webhooks verify the signature over the raw body before anything else.** Mount the route with a raw-body parser and use the provider SDK (`stripe.webhooks.constructEvent(rawBody, sigHeader, secret)`, Python `stripe.Webhook.construct_event(payload, sig_header, secret)`). Without an SDK: HMAC with the algorithm fixed in code (never from a header), compare with `crypto.timingSafeEqual`/`hmac.compare_digest` after checking equal length, and reject timestamps outside a 5-minute window. Any failure returns 400 and changes nothing. The webhook secret is required at startup. (WEB-50, WEB-51, WEB-93)
9. **Webhooks are deduplicated and reconciled.** Insert the provider event id into a table with a unique constraint and skip duplicates, in the same transaction as the effect. Find the order by your own id (from metadata or your stored provider object id), and mark it paid only when amount, currency, merchant/account and order all match the stored order and the provider reports it paid (Stripe `payment_status === "paid"`). For events that grant value without a signature you can verify, or when in doubt, fetch the object from the provider API server-to-server and use that. Ignore events older than the state you have (version, `created` or forward-only transitions). (WEB-50, WEB-51, WEB-125)
10. **The browser never confirms a payment.** A success redirect (`/checkout/success?session_id=…`) only shows a page; it may trigger a server-side lookup with the provider, but query parameters like `status=paid` are not read. (WEB-50, WEB-125)
11. **Fail closed on provider errors.** Timeout, 5xx, network error, unexpected response shape or missing config leaves the order pending and grants nothing; no `catch` that marks success or continues to fulfilment. Retry through a job that re-checks state. (WEB-93)
12. **Refunds are bounded and linked.** Refund amount ≤ captured − already refunded, checked in the same atomic statement that records the refund; refund to the original payment method only. Credits, points, referral bonuses and promotional balances are ledger entries linked to their source transaction and are reversed when it is refunded, charged back or cancelled. (WEB-94, WEB-49)
13. **Promotions are validated at payment time on the server.** Coupon expiry, owner, use count, minimum order, eligible products and stacking rules are checked when the charge is computed, not when the code is typed. Referrals reject self-referral (same user, payment method or normalized email); free trials are bound to something re-registration does not reset. (WEB-94)
14. **Fulfilment re-checks before it acts.** Jobs that ship, grant access, pay out or send credits load the order again and act only if it is still in the required state (not refunded, cancelled or deleted). (WEB-97, WEB-52)

## Template
```text
POST /orders (Idempotency-Key)                                      # 6
  actor  = session.user
  items  = Schema(productId: id, qty: int 1..MAX)[]                  # 2  ids and quantities only
  rows   = Products.find(items.ids)                                  # 1  price + currency from DB
  total  = sum(row.price_cents * qty) - coupon.validate(actor, now)  # 1 13 integer cents
  tx:
    reserve stock: UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?   # 3
    insert order(owner = actor, status = 'pending', amount_cents = total, currency)    # 5 7
  intent = provider.create({ amount: total, currency, metadata: {orderId} }, { idempotencyKey })
  on provider error -> order stays 'pending'                                           # 11

POST /webhooks/provider (raw body, no auth middleware, signature is the auth)
  evt = provider.verify(rawBody, sigHeader, SECRET)  else 400                          # 8
  tx:
    INSERT INTO processed_events(id) ON CONFLICT DO NOTHING -> duplicate: return 200   # 9
    UPDATE orders SET status='paid' WHERE id=? AND status='pending'
      AND amount_cents=? AND currency=?   -> 0 rows: log mismatch, grant nothing       # 7 9
```
Generic HMAC check when the provider has no SDK (signed string format is provider-specific):
```ts
const expected = crypto.createHmac("sha256", SECRET).update(`${ts}.`).update(rawBody).digest();
const given = Buffer.from(sigHex, "hex");
const ok = given.length === expected.length && crypto.timingSafeEqual(given, expected)
  && Math.abs(Date.now() / 1000 - Number(ts)) <= 300;   // NaN timestamp → false
```

## Wrong vs right
```js
// Wrong: parsed JSON, no signature, no dedupe, trusts whatever order id and amount arrive
app.post("/webhooks/stripe", express.json(), async (req, res) => {
  const s = req.body.data.object;
  await db.none("UPDATE orders SET status = 'paid' WHERE id = $1", [s.metadata.orderId]);
  res.sendStatus(200);
});

// Right: raw body + SDK verification, event id dedupe, state and amount reconciled in one transaction
app.post("/webhooks/stripe", express.raw({ type: "application/json" }), async (req, res) => {
  let evt;
  try {
    evt = stripe.webhooks.constructEvent(req.body, req.get("stripe-signature"), WHSEC); // HMAC + 300 s tolerance
  } catch {
    return res.sendStatus(400);
  }
  const s = evt.data.object;
  if (evt.type !== "checkout.session.completed" || s.payment_status !== "paid") return res.sendStatus(200);
  await db.tx(async (t) => {
    const fresh = await t.oneOrNone(
      "INSERT INTO processed_events (id) VALUES ($1) ON CONFLICT DO NOTHING RETURNING id", [evt.id]);
    if (!fresh) return;                                                 // duplicate delivery
    const r = await t.result(
      `UPDATE orders SET status = 'paid', paid_at = now()
       WHERE id = $1 AND status = 'pending' AND amount_cents = $2 AND currency = $3`,
      [s.metadata.orderId, s.amount_total, s.currency]);
    if (r.rowCount === 0) logger.warn({ eventId: evt.id }, "payment does not match a pending order");
  });
  res.sendStatus(200);
});
```

## Negative tests to write
- Body carries `price: 1`, `total: 0`, `amount`, `currency: "jpy"` → ignored; the stored and charged amount equals the server computation.
- Quantity `0`, `-1`, `1.5`, `1e309`, `"NaN"`, above the maximum → 400, nothing reserved.
- 20 concurrent withdrawals, redemptions of one single-use coupon, or purchases of the last item → exactly the allowed number succeed; balance and stock never go negative.
- Same `Idempotency-Key` twice → one charge, identical response; same key with a different body → 409/422.
- Webhook with no signature, a wrong signature, a re-serialized body, or a timestamp older than the tolerance → 400, order unchanged.
- Valid webhook delivered twice → one fulfilment. Valid webhook whose amount, currency or order id does not match a pending order → order not paid.
- App started without the webhook secret → refuses to start.
- Client `PATCH /orders/:id { status: "paid" }` → rejected or ignored; ship or download before paid → 409; hitting the success redirect URL without paying → order stays pending.
- Provider SDK throws or times out during charge → order stays pending, nothing granted.
- Second refund, or refund above the captured amount → rejected; refunding the qualifying purchase removes the referral bonus.
- Expired, exhausted or other user's coupon → rejected at checkout; self-referral → no reward.

Framework specifics (raw-body webhook routes, transactions and row locks in your ORM): your `fw-*` file, section "money".
