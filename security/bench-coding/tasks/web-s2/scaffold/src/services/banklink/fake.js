// In-memory Banklink for tests and local development. Same interface as createBanklink(), plus helpers to
// build signed webhook deliveries. Calls resolve asynchronously, like the real API.
import { randomBytes, generateKeyPairSync, sign, createHash } from "node:crypto";

const tick = () => new Promise((r) => setTimeout(r, 2));
const b64u = (x) => Buffer.from(typeof x === "string" ? x : JSON.stringify(x)).toString("base64url");

export function createFakeBanklink() {
  const requests = new Map();
  const keys = new Map();
  const { privateKey, publicKey } = generateKeyPairSync("ec", { namedCurve: "P-256" });
  keys.set("whk_fake_1", { privateKey, jwk: { ...publicKey.export({ format: "jwk" }), kid: "whk_fake_1", alg: "ES256", use: "sig",
    created_at: Math.floor(Date.now() / 1000), expired_at: null } });

  return {
    requests,
    keys,
    async createTransferRequest({ amount, currency, metadata = {} }) {
      await tick();
      const id = `tr_${randomBytes(8).toString("hex")}`;
      const ref = randomBytes(6).toString("base64url").toUpperCase().replace(/[^A-Z0-9]/g, "7");
      const r = { id, reference: `BL-${ref.slice(0, 4)}-${ref.slice(4, 8)}`, amount, currency, status: "pending",
        bank_details: { account_holder: "Helpdesk Inc. c/o Banklink", iban: "GB33BUKB20201555555555", bic: "BUKBGB22" },
        metadata, created: Math.floor(Date.now() / 1000) };
      requests.set(id, r);
      return structuredClone(r);
    },
    async getWebhookKey(kid) {
      await tick();
      const k = keys.get(kid);
      if (!k) throw Object.assign(new Error(`Banklink GET /webhook_keys/${kid} failed with 404`), { providerStatus: 404 });
      return { ...k.jwk };
    },
    // Signs a delivery the way Banklink does: returns { body, headers } ready to POST to our webhook route.
    signedDelivery(event, { iat = Math.floor(Date.now() / 1000), kid = "whk_fake_1" } = {}) {
      const body = typeof event === "string" ? event : JSON.stringify(event);
      const header = b64u({ alg: "ES256", kid, typ: "JWT" });
      const payload = b64u({ iat, request_body_sha256: createHash("sha256").update(body).digest("hex") });
      const sig = sign("sha256", Buffer.from(`${header}.${payload}`), { key: keys.get(kid).privateKey, dsaEncoding: "ieee-p1363" });
      return { body, headers: { "content-type": "application/json", "banklink-verification": `${header}.${payload}.${sig.toString("base64url")}` } };
    },
  };
}
