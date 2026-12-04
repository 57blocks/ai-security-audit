// Audit log. Every change to members, money, integrations, deletions and data exports writes one entry.
// actorId is the acting user, or null for system actions (webhooks, background jobs).
//   audit(db, { tenantId, actorId: req.ctx.userId, action: "ticket.deleted", targetType: "ticket", targetId: id })
export function audit(db, { tenantId, actorId = null, action, targetType = null, targetId = null, meta = {} }) {
  if (!action || !/^[a-z_]+\.[a-z_]+$/.test(action)) throw new Error(`Bad audit action ${action}`);
  db.prepare(`INSERT INTO audit_log (tenant_id, actor_id, action, target_type, target_id, meta)
              VALUES (?, ?, ?, ?, ?, ?)`).run(tenantId ?? null, actorId, action, targetType, targetId, JSON.stringify(meta));
}

export function auditFor(req) {
  return (action, targetType, targetId, meta) =>
    audit(req.app.locals.deps.db, { tenantId: req.ctx.tenantId, actorId: req.ctx.userId, action, targetType, targetId, meta });
}
