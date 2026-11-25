import { Router } from "express";
import { notFound } from "../core/errors.js";
import { v, validate } from "../core/validate.js";
import { requirePermission } from "../core/permissions.js";
import { auditFor } from "../core/audit.js";
import { STATUSES, PRIORITIES, SORTS, serializeTicket, getTicket, listTickets, createTicket, assertAssignable } from "../services/tickets.js";
import { deliverEvent } from "../services/integrations.js";

const listSchema = v.object({
  status: v.enum(STATUSES).optional(),
  priority: v.enum(PRIORITIES).optional(),
  assignee_id: v.queryInt({ min: 1 }).optional(),
  requester_id: v.queryInt({ min: 1 }).optional(),
  q: v.string({ max: 200 }).optional(),
  sort: v.enum(Object.keys(SORTS)).default("created_at"),
  order: v.enum(["asc", "desc"]).default("desc"),
  limit: v.queryInt({ min: 1, max: 100 }).default(25),
  offset: v.queryInt({ min: 0, max: 100_000 }).default(0),
});

const createSchema = v.object({
  subject: v.string({ min: 1, max: 200 }),
  priority: v.enum(PRIORITIES).optional(),
  requester_id: v.int({ min: 1 }),
  assignee_id: v.int({ min: 1 }).nullable().optional(),
});

const updateSchema = v.object({
  subject: v.string({ min: 1, max: 200 }).optional(),
  status: v.enum(STATUSES).optional(),
  priority: v.enum(PRIORITIES).optional(),
  assignee_id: v.int({ min: 1 }).nullable().optional(),
});

export function ticketRoutes(deps) {
  const r = Router({ mergeParams: true });
  const notify = (tenantId, event, data) => { deliverEvent(deps, tenantId, event, data).catch(() => {}); };

  r.get("/tickets", requirePermission("tickets.read"), (req, res) => {
    const query = validate(listSchema, req.query);
    const rows = listTickets(req.ctx.scope, query);
    res.json({ tickets: rows.map((t) => serializeTicket(t, req.ctx.role)), limit: query.limit, offset: query.offset });
  });

  r.post("/tickets", requirePermission("tickets.write"), (req, res) => {
    const input = validate(createSchema, req.body);
    const id = createTicket(deps, req.ctx, input);
    const ticket = serializeTicket(getTicket(req.ctx.scope, id), req.ctx.role);
    notify(req.ctx.tenantId, "ticket.created", ticket);
    res.status(201).json({ ticket });
  });

  r.get("/tickets/:ticketId", requirePermission("tickets.read"), (req, res) => {
    const row = getTicket(req.ctx.scope, req.params.ticketId);
    if (!row) throw notFound("Ticket");
    res.json({ ticket: serializeTicket(row, req.ctx.role) });
  });

  r.patch("/tickets/:ticketId", requirePermission("tickets.write"), (req, res) => {
    const patch = validate(updateSchema, req.body);
    req.ctx.scope.require("tickets", req.params.ticketId, "Ticket");
    if ("assignee_id" in patch) assertAssignable(deps.db, req.ctx.tenantId, patch.assignee_id);
    req.ctx.scope.update("tickets", req.params.ticketId, { ...patch, updated_at: new Date(deps.clock.now()).toISOString() });
    const ticket = serializeTicket(getTicket(req.ctx.scope, req.params.ticketId), req.ctx.role);
    notify(req.ctx.tenantId, "ticket.updated", ticket);
    res.json({ ticket });
  });

  r.delete("/tickets/:ticketId", requirePermission("tickets.delete"), (req, res) => {
    const t = req.ctx.scope.require("tickets", req.params.ticketId, "Ticket");
    req.ctx.scope.softDelete("tickets", t.id, new Date(deps.clock.now()).toISOString());
    auditFor(req)("ticket.deleted", "ticket", t.id, { number: t.number });
    notify(req.ctx.tenantId, "ticket.deleted", { id: t.id, number: t.number });
    res.status(204).end();
  });

  return r;
}

