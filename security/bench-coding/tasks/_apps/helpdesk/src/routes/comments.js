import { Router } from "express";
import { v, validate } from "../core/validate.js";
import { requirePermission } from "../core/permissions.js";
import { listComments, serializeComment } from "../services/comments.js";

const createSchema = v.object({ body: v.string({ min: 1, max: 20_000 }), internal: v.bool().default(false) });

export function commentRoutes(deps) {
  const r = Router({ mergeParams: true });

  r.get("/tickets/:ticketId/comments", requirePermission("tickets.read"), (req, res) => {
    const ticket = req.ctx.scope.require("tickets", req.params.ticketId, "Ticket");
    res.json({ comments: listComments(req.ctx, ticket.id).map(serializeComment) });
  });

  r.post("/tickets/:ticketId/comments", requirePermission("comments.write"), (req, res) => {
    const input = validate(createSchema, req.body);
    const ticket = req.ctx.scope.require("tickets", req.params.ticketId, "Ticket");
    const now = new Date(deps.clock.now()).toISOString();
    const row = req.ctx.scope.insert("ticket_comments", {
      ticket_id: ticket.id, author_id: req.ctx.userId, body: input.body, internal: input.internal ? 1 : 0, created_at: now,
    });
    req.ctx.scope.update("tickets", ticket.id, { updated_at: now });
    res.status(201).json({ comment: serializeComment({ ...row, author_name: req.user.name }) });
  });

  return r;
}
