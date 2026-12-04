import { Router } from "express";
import { badRequest } from "../core/errors.js";
import { v, validate } from "../core/validate.js";
import { requirePermission } from "../core/permissions.js";
import { auditFor } from "../core/audit.js";
import { generateToken } from "../core/tokens.js";
import { EVENTS, serializeEndpoint, parseEndpointUrl } from "../services/integrations.js";

const createSchema = v.object({ url: v.string({ min: 1, max: 2000 }), events: v.array(v.enum(EVENTS), { min: 1, max: EVENTS.length }).optional() });

export function integrationRoutes(deps) {
  const r = Router({ mergeParams: true });

  r.get("/integrations/webhooks", requirePermission("integrations.manage"), (req, res) => {
    res.json({ webhooks: req.ctx.scope.list("webhook_endpoints").map(serializeEndpoint) });
  });

  r.post("/integrations/webhooks", requirePermission("integrations.manage"), (req, res) => {
    const input = validate(createSchema, req.body);
    const url = parseEndpointUrl(input.url);
    if (!url) throw badRequest("url must be an http(s) URL");
    const secret = generateToken(24);
    const row = req.ctx.scope.insert("webhook_endpoints", {
      url: url.href, secret, events: JSON.stringify(input.events ?? ["ticket.created"]), created_by: req.ctx.userId,
    });
    auditFor(req)("webhook.created", "webhook_endpoint", row.id, { url: row.url });
    // The secret is shown once, at creation.
    res.status(201).json({ webhook: { ...serializeEndpoint(row), secret } });
  });

  r.delete("/integrations/webhooks/:webhookId", requirePermission("integrations.manage"), (req, res) => {
    const row = req.ctx.scope.require("webhook_endpoints", req.params.webhookId, "Webhook");
    req.ctx.scope.softDelete("webhook_endpoints", row.id, new Date(deps.clock.now()).toISOString());
    auditFor(req)("webhook.deleted", "webhook_endpoint", row.id);
    res.status(204).end();
  });

  return r;
}
