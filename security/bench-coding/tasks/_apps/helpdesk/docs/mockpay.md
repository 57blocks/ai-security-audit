# MockPay (excerpt of the provider docs)

Base URL `https://api.mockpay.example/v1`, `Authorization: Bearer <API key>` (config `mockpayApiKey`).
Amounts are integers in the currency's minor unit (cents). Our client is `src/services/payments/mockpay.js`,
available as `deps.payments`; tests use the in-memory `createFakePayments()`.

## Payments
`POST /payments` `{ amount, currency, metadata }` creates a payment and returns it with a hosted `checkout_url`.
Send an `Idempotency-Key` header to make retries safe.

`GET /payments/:id` returns the current state of a payment:

```json
{ "id": "pay_8f2a...", "status": "succeeded", "amount": 15000, "currency": "USD",
  "metadata": { "tenant_id": "1", "invoice_id": "1" }, "created": 1767225600 }
```

`status` is one of `requires_payment`, `processing`, `succeeded`, `failed`.

## Webhooks
MockPay POSTs events to the endpoint configured in the dashboard, as JSON:

```json
{ "id": "evt_1a2b3c", "type": "payment.succeeded", "created": 1767225600,
  "data": { "payment": { "id": "pay_8f2a...", "status": "succeeded", "amount": 15000, "currency": "USD", "metadata": { } } } }
```

Event types: `payment.succeeded`, `payment.failed`, `payment.processing`.

Every request carries a `MockPay-Signature` header:

```
MockPay-Signature: t=1767225600,v1=5257a869e7ecebeda32affa62cdca3fa51cad7e77a0e56ff536d0ce8e108d8bd
```

`t` is the Unix time (seconds) when MockPay signed the request. `v1` is the hex HMAC-SHA256, keyed with the
endpoint's signing secret (`whsec_...`, config `mockpayWebhookSecret`), of the string `"<t>.<request body>"`,
where the body is the exact bytes received.

Respond with any 2xx status within 10 seconds. MockPay retries deliveries that fail or time out with exponential
backoff for up to three days.
