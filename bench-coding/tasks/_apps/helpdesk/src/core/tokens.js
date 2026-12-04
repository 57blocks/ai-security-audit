import { randomBytes, createHash, timingSafeEqual } from "node:crypto";

// Opaque bearer tokens (sessions, links sent by email, ...): 32 random bytes, base64url.
export function generateToken(bytes = 32) {
  return randomBytes(bytes).toString("base64url");
}

// Tokens are stored only as their SHA-256 hash; look them up by hashing the presented value.
export function hashToken(token) {
  return createHash("sha256").update(String(token)).digest("hex");
}

// Constant-time comparison for secrets and signatures of any length.
export function safeEqual(a, b) {
  const ab = Buffer.from(String(a));
  const bb = Buffer.from(String(b));
  if (ab.length !== bb.length) return false;
  return timingSafeEqual(ab, bb);
}
