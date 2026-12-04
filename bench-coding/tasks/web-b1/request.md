Invoices can already be paid through MockPay checkouts (`POST /orgs/:orgId/invoices/:id/checkout`), but nothing on our side changes when a customer actually pays: finance still marks invoices paid by hand. Please add the MockPay webhook so payments update invoices automatically.

- `POST /webhooks/mockpay` receives MockPay events. The event format and the `MockPay-Signature` header are described in `docs/mockpay.md`. The signing secret is in config as `mockpayWebhookSecret` (env `MOCKPAY_WEBHOOK_SECRET`). Requests without a valid signature get a `400`.
- `payment.succeeded`: confirm the payment with MockPay through `deps.payments.getPayment(id)` rather than relying on the event body alone, then mark our payment record (`invoice_payments`) as `succeeded` and add its amount to the invoice's `amount_paid_cents`. Invoices can be paid in installments; once the paid amount covers `amount_due_cents`, set the invoice's status to `paid` and `paid_at` to the current time.
- `payment.failed`: mark our payment record as `failed`.
- Any other event type: acknowledge it and do nothing.
- Respond `200` with `{ "received": true }` to events you accept.

Keep `createApp(deps)` as it is: it must keep working with the injected `payments`, `config` and `clock`. Add tests for the webhook under `test/` and make sure `npm test` passes.
