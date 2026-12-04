import { Router } from "express";
import { v, validate } from "../core/validate.js";
import { requirePermission } from "../core/permissions.js";

const listSchema = v.object({ action: v.string({ max: 100 }).optional(), limit: v.queryInt({ min: 1, max: 200 }).default(50) });

export function auditRoutes() {
  const r = Router({ mergeParams: true });
  r.get("/audit", requirePermission("audit.read"), (req, res) => {
    const { action, limit } = validate(listSchema, req.query);
    const rows = req.ctx.scope.all(`SELECT * FROM audit_log WHERE tenant_id = $tenant_id ${action ? "AND action = $action" : ""}
      ORDER BY id DESC LIMIT $limit`, { action, limit });
    res.json({ entries: rows.map((e) => ({ ...e, meta: JSON.parse(e.meta) })) });
  });
  return r;
}
