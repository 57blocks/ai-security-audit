import { can } from "../core/permissions.js";

export function serializeComment(row) {
  return {
    id: row.id,
    ticket_id: row.ticket_id,
    author: row.author_id ? { id: row.author_id, name: row.author_name } : null,
    body: row.body,
    internal: Boolean(row.internal),
    created_at: row.created_at,
  };
}

// Comments of a ticket the caller may see: internal notes only for roles with comments.read_internal.
export function listComments(ctx, ticketId) {
  const internalFilter = can(ctx.role, "comments.read_internal") ? "" : "AND c.internal = 0";
  return ctx.scope.all(`SELECT c.*, u.name AS author_name FROM ticket_comments c LEFT JOIN users u ON u.id = c.author_id
      WHERE c.ticket_id = $ticket_id AND c.tenant_id = $tenant_id AND c.deleted_at IS NULL ${internalFilter}
      ORDER BY c.id`, { ticket_id: ticketId });
}
