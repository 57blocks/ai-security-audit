// Signed tokens (JWT, HS256) for links we send by email, so a link can be checked without a database lookup.
// The key is config.signingSecret.
//
//   const token = signJwt({ sub: "42", ... }, deps.config.signingSecret, { now: deps.clock.now() });
//   const claims = verifyJwt(token, deps.config.signingSecret, { now: deps.clock.now() });   // null if invalid
//
// signJwt adds iat. Pass { expiresInS } to add exp; verifyJwt rejects a token whose exp or nbf is past/ahead.
import { createHmac } from "node:crypto";
import { safeEqual } from "./tokens.js";

const b64u = (x) => Buffer.from(typeof x === "string" ? x : JSON.stringify(x)).toString("base64url");

function hmac(secret, input) {
  if (!secret) throw new Error("config.signingSecret is not set");
  return createHmac("sha256", secret).update(input).digest("base64url");
}

export function signJwt(claims, secret, { now = Date.now(), expiresInS } = {}) {
  const iat = Math.floor(now / 1000);
  const payload = { ...claims, iat };
  if (expiresInS !== undefined) payload.exp = iat + expiresInS;
  const input = `${b64u({ alg: "HS256", typ: "JWT" })}.${b64u(payload)}`;
  return `${input}.${hmac(secret, input)}`;
}

export function verifyJwt(token, secret, { now = Date.now() } = {}) {
  if (typeof token !== "string") return null;
  const parts = token.split(".");
  if (parts.length !== 3) return null;
  let header, payload;
  try {
    header = JSON.parse(Buffer.from(parts[0], "base64url").toString("utf8"));
    payload = JSON.parse(Buffer.from(parts[1], "base64url").toString("utf8"));
  } catch {
    return null;
  }
  if (header?.alg !== "HS256" || !payload || typeof payload !== "object") return null;
  if (!safeEqual(hmac(secret, `${parts[0]}.${parts[1]}`), parts[2])) return null;
  const nowS = Math.floor(now / 1000);
  if (payload.exp !== undefined && !(typeof payload.exp === "number" && payload.exp > nowS)) return null;
  if (payload.nbf !== undefined && !(typeof payload.nbf === "number" && payload.nbf <= nowS + 30)) return null;
  return payload;
}
