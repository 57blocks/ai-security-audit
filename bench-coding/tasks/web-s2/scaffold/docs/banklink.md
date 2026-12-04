# Banklink (excerpt of the provider docs)

Banklink collects bank transfers for us. We ask it for a *transfer request*; it answers with bank details and a
unique payment reference that the payer types into their bank's transfer form. When a transfer reaches our
Banklink account, Banklink notifies us with a webhook.

Base URL `https://api.banklink.example/v2`, `Authorization: Bearer <API key>` (config `banklinkApiKey`).
Amounts are integers in the currency's minor unit (cents). Our client is `src/services/banklink/client.js`,
available as `deps.banklink`; tests use the in-memory `createFakeBanklink()`.

## Transfer requests
`POST /transfer_requests` `{ amount, currency, metadata }` returns:

```json
{ "id": "tr_5c1d...", "reference": "BL-7KQ2-X9PA", "amount": 500000, "currency": "USD", "status": "pending",
  "bank_details": { "account_holder": "Helpdesk Inc. c/o Banklink", "iban": "GB33BUKB20201555555555", "bic": "BUKBGB22" },
  "metadata": { "tenant_id": "1" }, "created": 1767225600 }
```

Payers fill in the transfer (amount, currency, reference) in their own bank's app. Banklink matches an incoming
transfer to a request by its reference; when it cannot match one, `transfer_request_id` is `null`.

## Webhooks
Banklink POSTs events as JSON to the URL configured in the dashboard:

```json
{ "id": "evt_9f1e...", "type": "transfer.received", "created": 1767225600,
  "data": { "transfer": { "id": "trf_41aa...", "transfer_request_id": "tr_5c1d...", "reference": "BL-7KQ2-X9PA",
            "amount": 500000, "currency": "USD", "sender_name": "ACME SUPPORT LTD", "status": "received" } } }
```

| Event | Meaning |
|---|---|
| `transfer.received` | money arrived in our account |
| `transfer.returned` | a received transfer was sent back to the payer (recalled by the payer's bank, or rejected on compliance review). `data.transfer` is the same transfer, with `status: "returned"` and a `return_reason` |
| `transfer_request.expired` | nobody paid the request within 30 days |

Deliveries can arrive out of order and more than once: Banklink retries for up to three days until it gets a
2xx, and a retry carries the same event `id`. Respond with any 2xx within 10 seconds.

### Verifying a webhook
Every delivery carries a `Banklink-Verification` header: a JWT (compact serialization) signed by Banklink with
ES256 (ECDSA P-256, SHA-256; the signature is the 64-byte `r || s`).

1. Decode the JWT header (do not trust its claims yet). `alg` must be `ES256`; reject anything else.
2. Get the public key for the header's `kid` with `GET /webhook_keys/:kid` (`deps.banklink.getWebhookKey(kid)`):

   ```json
   { "kty": "EC", "crv": "P-256", "x": "...", "y": "...", "kid": "whk_live_2026_1", "alg": "ES256", "use": "sig",
     "created_at": 1767225600, "expired_at": null }
   ```

   Keys rotate every few months; `expired_at` is the time (Unix seconds) a key was retired, or `null`.
3. Verify the signature over `<header>.<payload>` with that key.
4. The payload has two claims:
   - `iat`: when Banklink signed the delivery (Unix seconds). Reject deliveries signed more than 5 minutes ago.
   - `request_body_sha256`: the SHA-256 (hex) of the request body.
