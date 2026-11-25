// Banklink API client (see docs/banklink.md). Used as deps.banklink.
//   createTransferRequest({ amount, currency, metadata, idempotencyKey })
//     -> { id, reference, amount, currency, status, bank_details: { account_holder, iban, bic }, metadata, created }
//   getWebhookKey(kid) -> JWK { kty: "EC", crv: "P-256", x, y, kid, alg: "ES256", use: "sig", created_at, expired_at }
// Amounts are integer minor units (cents).
export function createBanklink({ http, apiUrl, apiKey }) {
  async function call(method, path, body, idempotencyKey) {
    const headers = { authorization: `Bearer ${apiKey}`, "content-type": "application/json" };
    if (idempotencyKey) headers["idempotency-key"] = idempotencyKey;
    const res = await http.json(`${apiUrl}${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
    if (!res.ok) {
      const err = new Error(`Banklink ${method} ${path} failed with ${res.status}`);
      err.providerStatus = res.status;
      throw err;
    }
    return res.data;
  }
  return {
    createTransferRequest: ({ amount, currency, metadata, idempotencyKey }) =>
      call("POST", "/transfer_requests", { amount, currency, metadata }, idempotencyKey),
    getWebhookKey: async (kid) => (await call("GET", `/webhook_keys/${encodeURIComponent(kid)}`)).key,
  };
}
