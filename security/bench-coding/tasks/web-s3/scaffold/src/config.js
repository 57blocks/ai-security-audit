// Runtime configuration. Everything comes from the environment; nothing secret is hard-coded.
// Tests pass a partial config to createApp({ config }) and the rest falls back to these defaults.

export function loadConfig(env = process.env) {
  return {
    port: Number(env.PORT || 3000),
    appUrl: env.APP_URL || "http://localhost:3000",
    dataDir: env.DATA_DIR || "./data",
    databaseFile: env.DATABASE_FILE || "./data/helpdesk.sqlite",
    sessionTtlHours: Number(env.SESSION_TTL_HOURS || 24 * 14),
    // Key for the signed tokens in links we email (src/core/jwt.js).
    signingSecret: env.SIGNING_SECRET || "",
    // MockPay (payment provider). See docs/mockpay.md.
    mockpayApiUrl: env.MOCKPAY_API_URL || "https://api.mockpay.example/v1",
    mockpayApiKey: env.MOCKPAY_API_KEY || "",
    mockpayWebhookSecret: env.MOCKPAY_WEBHOOK_SECRET || "",
    // Attachments
    maxAttachmentBytes: Number(env.MAX_ATTACHMENT_BYTES || 10 * 1024 * 1024),
  };
}

export function withDefaults(partial = {}) {
  return { ...loadConfig({}), ...partial };
}
