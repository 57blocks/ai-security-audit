import { transaction } from "../db/index.js";
import { can } from "../core/permissions.js";
import { badRequest } from "../core/errors.js";

export const STATUSES = ["open", "pending", "solved", "closed"];
export const PRIORITIES = ["low", "normal", "high", "urgent"];
// Sort keys clients may use, mapped to SQL. Never put a client value into SQL directly.
export const SORTS = {
  created_at: "t.created_at",
  updated_at: "t.updated_at",
  number: "t.number",
  priority: "CASE t.priority WHEN 'urgent' THEN 4 WHEN 'high' THEN 3 WHEN 'normal' THEN 2 ELSE 1 END",
};

const SELECT = `SELECT t.*, c.name AS requester_name, c.email AS requester_email, u.name AS assignee_name
  FROM tickets t
  LEFT JOIN customers c ON c.id = t.requester_id AND c.tenant_id = t.tenant_id AND c.deleted_at IS NULL
  LEFT JOIN users u ON u.id = t.assignee_id`;

export function serializeTicket(row, role) {
  const out = {
    id: row.id,
    number: row.number,
    subject: row.subject,
    status: row.status,
    priority: row.priority,
    requester: { id: row.requester_id, name: row.requester_name },
    assignee: row.assignee_id ? { id: row.assignee_id, name: row.assignee_name } : null,
    created_at: row.created_at,
    updated_at: row.updated_at,
  };
  if (can(role, "customers.read_contact")) out.requester.email = row.requester_email ?? null;
  return out;
}

// The assignee must be a current staff member of the same tenant.
export function assertAssignable(db, tenantId, userId) {
  if (userId === null || userId === undefined) return;
  const m = db.prepare(`SELECT role FROM memberships WHERE tenant_id = ? AND user_id = ? AND deleted_at IS NULL`).get(tenantId, userId);
  if (!m || !can(m.role, "tickets.write")) throw badRequest("Assignee must be an agent of this organization");
}

export function getTicket(scope, id) {
  return scope.one(`${SELECT} WHERE t.id = $id AND t.tenant_id = $tenant_id AND t.deleted_at IS NULL`, { id: Number(id) });
}

export function listTickets(scope, { status, priority, assignee_id, requester_id, q, sort = "created_at", order = "desc", limit = 25, offset = 0 }) {
  const where = ["t.tenant_id = $tenant_id", "t.deleted_at IS NULL"];
  const params = { limit, offset };
  if (status) { where.push("t.status = $status"); params.status = status; }
  if (priority) { where.push("t.priority = $priority"); params.priority = priority; }
  if (assignee_id !== undefined) { where.push("t.assignee_id = $assignee_id"); params.assignee_id = assignee_id; }
  if (requester_id !== undefined) { where.push("t.requester_id = $requester_id"); params.requester_id = requester_id; }
  if (q) { where.push("t.subject LIKE $q ESCAPE '\\'"); params.q = `%${q.replace(/[\\%_]/g, (m) => `\\${m}`)}%`; }
  const orderBy = `${SORTS[sort]} ${order === "asc" ? "ASC" : "DESC"}, t.id ${order === "asc" ? "ASC" : "DESC"}`;
  return scope.all(`${SELECT} WHERE ${where.join(" AND ")} ORDER BY ${orderBy} LIMIT $limit OFFSET $offset`, params);
}

export function createTicket({ db, clock }, ctx, { subject, priority = "normal", requester_id, assignee_id = null }) {
  ctx.scope.require("customers", requester_id, "Requester");
  assertAssignable(db, ctx.tenantId, assignee_id);
  const now = new Date(clock.now()).toISOString();
  return transaction(db, () => {
    const { next_ticket_number: number } = db.prepare(
      "UPDATE tenants SET next_ticket_number = next_ticket_number + 1 WHERE id = ? RETURNING next_ticket_number - 1 AS next_ticket_number",
    ).get(ctx.tenantId);
    const row = ctx.scope.insert("tickets", { number, subject, priority, requester_id, assignee_id, created_at: now, updated_at: now });
    return row.id;
  });
}
