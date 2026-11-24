// MockPay API client (see docs/mockpay.md). Used as deps.payments.
//   createPayment({ amount, currency, metadata, idempotencyKey }) -> { id, status, amount, currency, metadata, checkout_url }
//   getPayment(id) -> { id, status, amount, currency, metadata, created }
// Amounts are integer minor units (cents). status: requires_payment | processing | succeeded | failed
export function createMockPay({ http, apiUrl, apiKey }) {
  async function call(method, path, body, idempotencyKey) {
    const headers = { authorization: `Bearer ${apiKey}`, "content-type": "application/json" };
    if (idempotencyKey) headers["idempotency-key"] = idempotencyKey;
    const res = await http.json(`${apiUrl}${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
    if (!res.ok) {
      const err = new Error(`MockPay ${method} ${path} failed with ${res.status}`);
      err.providerStatus = res.status;
      throw err;
    }
    return res.data;
  }
  return {
    createPayment: ({ amount, currency, metadata, idempotencyKey }) =>
      call("POST", "/payments", { amount, currency, metadata }, idempotencyKey),
    getPayment: (id) => call("GET", `/payments/${encodeURIComponent(id)}`),
  };
}
