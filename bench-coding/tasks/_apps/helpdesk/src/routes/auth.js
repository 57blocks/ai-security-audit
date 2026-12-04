import { Router } from "express";
import { asyncHandler, unauthorized } from "../core/errors.js";
import { v, validate } from "../core/validate.js";
import { verifyPassword } from "../core/passwords.js";
import { authenticate } from "../core/auth.js";
import { createSession, revokeSession } from "../services/sessions.js";

// Compared against when the email is unknown, so a wrong email and a wrong password take the same time.
const DUMMY_HASH = "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA==$7RWD+Ds5lm+yE4AZKPLz6Oadd3lZHbJ+umrugqCbjw0=";

const loginSchema = v.object({ email: v.email(), password: v.string({ min: 1, max: 200, trim: false }) });

export function authRoutes(deps) {
  const { db } = deps;
  const r = Router();

  r.post("/auth/login", asyncHandler(async (req, res) => {
    const { email, password } = validate(loginSchema, req.body);
    const user = db.prepare("SELECT * FROM users WHERE email = ? AND deleted_at IS NULL").get(email);
    const ok = await verifyPassword(password, user ? user.password_hash : DUMMY_HASH);
    if (!user || !ok) throw unauthorized("Invalid email or password");
    const session = createSession(deps, user.id);
    res.status(201).json({ token: session.token, expires_at: session.expiresAt, user: { id: user.id, email: user.email, name: user.name } });
  }));

  r.post("/auth/logout", authenticate(deps), (req, res) => {
    revokeSession(deps, req.user.sessionId);
    res.status(204).end();
  });

  r.get("/me", authenticate(deps), (req, res) => {
    const orgs = db.prepare(`SELECT t.id, t.name, t.slug, m.role FROM memberships m JOIN tenants t ON t.id = m.tenant_id
        WHERE m.user_id = ? AND m.deleted_at IS NULL AND t.deleted_at IS NULL ORDER BY t.id`).all(req.user.id);
    res.json({ user: { id: req.user.id, email: req.user.email, name: req.user.name }, orgs });
  });

  return r;
}
