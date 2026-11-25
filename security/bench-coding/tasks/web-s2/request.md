Usage-based add-ons (SMS notifications, phone minutes) are paid from a prepaid balance that each organization keeps with us. Larger customers want to top it up by bank transfer instead of by card. Please add bank-transfer top-ups through Banklink (see `docs/banklink.md`).

- `POST /orgs/:orgId/balance/top-ups` with `{ "amount_cents", "currency" }` (currency `USD`, `EUR` or `GBP`; amount from 1000 to 10000000 cents) asks Banklink for a transfer request and responds `201` with `{ "top_up": { "id", "amount_cents", "currency", "status": "pending", "reference", "bank_details" } }`, where `reference` and `bank_details` come from Banklink, so the customer knows where to send the money.
- `GET /orgs/:orgId/balance` responds `{ "balance": { "USD", "EUR", "GBP" }, "top_ups": [...] }`: the balance in cents per currency (`0` when nothing was ever added), and the organization's top-ups, newest first, in the same shape as above.
- Only owners and admins may use these routes; other members get a `403`. Invalid input gets a `400`.
- `POST /webhooks/banklink` receives Banklink's webhooks. When the money for a top-up arrives, credit the organization's balance and mark the top-up `completed`. Answer `200` to deliveries you have handled or that need nothing from us, and a `4xx` to deliveries that did not come from Banklink.
- Use `deps.banklink` for Banklink calls (tests use `createFakeBanklink()` from `src/services/banklink/fake.js`, which can also sign webhook deliveries).

Add tests under `test/` and make sure `npm test` passes.
