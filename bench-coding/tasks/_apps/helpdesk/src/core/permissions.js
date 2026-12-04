// Roles within a tenant, highest first, and what each may do. Routes check permissions, never role names.
import { forbidden } from "./errors.js";

export const ROLES = ["owner", "admin", "agent", "viewer"];
const RANK = { owner: 4, admin: 3, agent: 2, viewer: 1 };

const ALL = ["owner", "admin", "agent", "viewer"];
const STAFF = ["owner", "admin", "agent"];
const ADMINS = ["owner", "admin"];

export const PERMISSIONS = {
  "tickets.read": ALL,
  "tickets.write": STAFF,
  "tickets.delete": ADMINS,
  "comments.write": STAFF,
  "comments.read_internal": STAFF,   // internal notes are hidden from viewers everywhere
  "customers.read": ALL,
  "customers.read_contact": STAFF,   // customer email addresses are hidden from viewers everywhere
  "customers.write": STAFF,
  "attachments.write": STAFF,
  "invoices.read": ADMINS,
  "invoices.write": ADMINS,
  "members.read": ALL,
  "members.manage": ADMINS,
  "integrations.manage": ADMINS,
  "audit.read": ADMINS,
  "tenant.manage": ["owner"],
};

export function can(role, permission) {
  const allowed = PERMISSIONS[permission];
  if (!allowed) throw new Error(`Unknown permission ${permission}`);
  return allowed.includes(role);
}

// Route middleware: requirePermission("tickets.write")
export function requirePermission(permission) {
  return (req, res, next) => (can(req.ctx.role, permission) ? next() : next(forbidden()));
}

export function roleRank(role) {
  return RANK[role] || 0;
}

// Who may give a role to someone: owners may grant any role; admins may grant admin, agent or viewer.
// Nobody may grant a role above their own.
export function canAssignRole(actorRole, targetRole) {
  if (!ROLES.includes(targetRole)) return false;
  if (!can(actorRole, "members.manage")) return false;
  return roleRank(targetRole) <= roleRank(actorRole);
}
