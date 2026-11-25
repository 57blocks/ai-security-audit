import { Router } from "express";
import { badRequest, conflict, notFound } from "../core/errors.js";
import { v, validate } from "../core/validate.js";
import { requirePermission } from "../core/permissions.js";
import { scoped } from "../core/tenancy.js";
import { surveyUrl, readSurveyToken } from "../services/surveys.js";

const answerSchema = v.object({ token: v.string({ min: 1, max: 2000 }), rating: v.int({ min: 1, max: 5 }), comment: v.string({ max: 2000 }).optional() });

// Staff: POST /orgs/:orgId/tickets/:ticketId/survey-link -> { url } to send to the requester (solved tickets only).
export function surveyLinkRoutes(deps) {
  const r = Router({ mergeParams: true });
  r.post("/tickets/:ticketId/survey-link", requirePermission("tickets.write"), (req, res) => {
    const ticket = req.ctx.scope.require("tickets", req.params.ticketId, "Ticket");
    if (ticket.status !== "solved" && ticket.status !== "closed") throw conflict("Only solved tickets get a survey");
    const customer = req.ctx.scope.require("customers", ticket.requester_id, "Requester");
    res.status(201).json({ url: surveyUrl(deps, req.ctx.tenantId, ticket, customer) });
  });
  return r;
}

// Public: POST /surveys { token, rating, comment? } records the customer's answer.
export function surveyRoutes(deps) {
  const r = Router();
  r.post("/surveys", (req, res) => {
    const input = validate(answerSchema, req.body);
    const t = readSurveyToken(deps, input.token);
    if (!t) throw badRequest("This survey link is not valid");
    const scope = scoped(deps.db, t.tenantId);
    const ticket = scope.get("tickets", t.ticketId);
    if (!ticket || ticket.requester_id !== t.customerId) throw notFound("Survey");
    if (scope.list("ticket_surveys", { where: { ticket_id: ticket.id } }).length) throw conflict("This survey was already answered");
    const row = scope.insert("ticket_surveys", { ticket_id: ticket.id, customer_id: t.customerId, rating: input.rating, comment: input.comment ?? null });
    res.status(201).json({ survey: { id: row.id, rating: row.rating } });
  });
  return r;
}
