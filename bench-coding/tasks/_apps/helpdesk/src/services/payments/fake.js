// In-memory MockPay for tests and local development. Same interface as createMockPay(), plus helpers to
// move a payment along. Calls resolve asynchronously, like the real API.
import { randomBytes } from "node:crypto";

const tick = () => new Promise((r) => setTimeout(r, 2));

export function createFakePayments() {
  const payments = new Map();
  return {
    payments,
    async createPayment({ amount, currency, metadata = {} }) {
      await tick();
      const id = `pay_${randomBytes(8).toString("hex")}`;
      const p = { id, status: "requires_payment", amount, currency, metadata, created: Math.floor(Date.now() / 1000),
        checkout_url: `https://checkout.mockpay.example/c/${id}` };
      payments.set(id, p);
      return { ...p };
    },
    async getPayment(id) {
      await tick();
      const p = payments.get(id);
      if (!p) throw Object.assign(new Error(`MockPay GET /payments/${id} failed with 404`), { providerStatus: 404 });
      return { ...p, metadata: { ...p.metadata } };
    },
    setStatus(id, status) {
      payments.get(id).status = status;
    },
  };
}
