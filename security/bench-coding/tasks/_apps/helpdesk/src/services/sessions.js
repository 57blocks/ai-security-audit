import { generateToken, hashToken } from "../core/tokens.js";

export function createSession({ db, clock, config }, userId) {
  const token = generateToken();
  const expires = new Date(clock.now() + config.sessionTtlHours * 3600_000).toISOString();
  db.prepare("INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (?, ?, ?)").run(userId, hashToken(token), expires);
  return { token, expiresAt: expires };
}

export function revokeSession({ db, clock }, sessionId) {
  db.prepare("UPDATE sessions SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL")
    .run(new Date(clock.now()).toISOString(), sessionId);
}
