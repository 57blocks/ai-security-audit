// Outgoing email. Application code calls `await deps.mailer.send({ to, subject, text })`.
// The memory mailer keeps messages in `outbox` (used by tests and local development).
export function createMemoryMailer() {
  const outbox = [];
  return {
    outbox,
    async send({ to, subject, text }) {
      await new Promise((r) => setImmediate(r));
      outbox.push({ to, subject, text, sentAt: new Date().toISOString() });
    },
  };
}

export function createConsoleMailer(logger = console) {
  return {
    async send({ to, subject, text }) {
      logger.log(`[mail] to=${to} subject=${JSON.stringify(subject)}\n${text}`);
    },
  };
}
