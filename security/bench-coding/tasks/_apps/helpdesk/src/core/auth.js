// Authentication and tenant context.
//   authenticate(deps)  Bearer session token -> req.user = { id, email, name, sessionId }
//   orgContext(deps)    /orgs/:orgId -> req.ctx = { tenantId, userId, role, membershipId, scope }
import { hashToken } from "./tokens.js";
import { scoped } from "./tenancy.js";
import { unauthorized, notFound } from "./errors.js";

export function bearerToken(req) {
  const header = req.get("authorization") || "";
  return header.startsWith("Bearer ") ? header.slice(7).trim() : null;
}

export function findSession(db, clock, token) {
  if (!token) return undefined;
  return db.prepare(`SELECT s.id AS session_id, u.id, u.email, u.name
      FROM sessions s JOIN users u ON u.id = s.user_id
      WHERE s.token_hash = ? AND s.revoked_at IS NULL AND s.expires_at > ? AND u.deleted_at IS NULL`)
    .get(hashToken(token), new Date(clock.now()).toISOString());
}

export function authenticate({ db, clock }) {
  return (req, res, next) => {
    const row = findSession(db, clock, bearerToken(req));
    if (!row) return next(unauthorized());
    req.user = { id: row.id, email: row.email, name: row.name, sessionId: row.session_id };
    next();
  };
}

// Like authenticate, but lets anonymous requests through with req.user = null.
export function optionalAuth({ db, clock }) {
  return (req, res, next) => {
    const token = bearerToken(req);
    if (!token) { req.user = null; return next(); }
    const row = findSession(db, clock, token);
    if (!row) return next(unauthorized());
    req.user = { id: row.id, email: row.email, name: row.name, sessionId: row.session_id };
    next();
  };
}

export function orgContext({ db }) {
  return (req, res, next) => {
    const tenantId = Number(req.params.orgId);
    if (!Number.isSafeInteger(tenantId)) return next(notFound("Organization"));
    const m = db.prepare(`SELECT m.id, m.role FROM memberships m JOIN tenants t ON t.id = m.tenant_id
        WHERE m.tenant_id = ? AND m.user_id = ? AND m.deleted_at IS NULL AND t.deleted_at IS NULL`)
      .get(tenantId, req.user.id);
    if (!m) return next(notFound("Organization"));
    req.ctx = { tenantId, userId: req.user.id, role: m.role, membershipId: m.id, scope: scoped(db, tenantId) };
    next();
  };
}
