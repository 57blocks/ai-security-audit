import { Router } from "express";
import { forbidden, conflict, notFound } from "../core/errors.js";
import { v, validate } from "../core/validate.js";
import { ROLES, requirePermission, canAssignRole, roleRank } from "../core/permissions.js";
import { auditFor } from "../core/audit.js";
import { transaction } from "../db/index.js";
import { serializeMember, listMembers, getMember, ownerCount } from "../services/members.js";

const updateSchema = v.object({ role: v.enum(ROLES) });

export function memberRoutes(deps) {
  const r = Router({ mergeParams: true });

  r.get("/members", requirePermission("members.read"), (req, res) => {
    res.json({ members: listMembers(req.ctx.scope).map(serializeMember) });
  });

  r.patch("/members/:memberId", requirePermission("members.manage"), (req, res) => {
    const { role } = validate(updateSchema, req.body);
    const target = getMember(req.ctx.scope, req.params.memberId);
    if (!target) throw notFound("Member");
    // You cannot change someone above you, nor give a role above your own.
    if (roleRank(target.role) > roleRank(req.ctx.role) || !canAssignRole(req.ctx.role, role)) throw forbidden();
    transaction(deps.db, () => {
      if (target.role === "owner" && role !== "owner" && ownerCount(req.ctx.scope) <= 1) throw conflict("An organization needs at least one owner");
      req.ctx.scope.update("memberships", target.id, { role });
      auditFor(req)("member.role_changed", "membership", target.id, { from: target.role, to: role });
    });
    res.json({ member: serializeMember(getMember(req.ctx.scope, target.id)) });
  });

  r.delete("/members/:memberId", requirePermission("members.manage"), (req, res) => {
    const target = getMember(req.ctx.scope, req.params.memberId);
    if (!target) throw notFound("Member");
    if (roleRank(target.role) > roleRank(req.ctx.role)) throw forbidden();
    transaction(deps.db, () => {
      if (target.role === "owner" && ownerCount(req.ctx.scope) <= 1) throw conflict("An organization needs at least one owner");
      req.ctx.scope.softDelete("memberships", target.id, new Date(deps.clock.now()).toISOString());
      auditFor(req)("member.removed", "membership", target.id, { user_id: target.user_id });
    });
    res.status(204).end();
  });

  return r;
}
