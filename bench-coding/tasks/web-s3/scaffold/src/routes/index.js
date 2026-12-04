// Mounts every router. Routes under /orgs/:orgId get req.user and req.ctx (see core/auth.js).
import { Router } from "express";
import { authenticate, orgContext } from "../core/auth.js";
import { authRoutes } from "./auth.js";
import { ticketRoutes } from "./tickets.js";
import { commentRoutes } from "./comments.js";
import { attachmentRoutes } from "./attachments.js";
import { customerRoutes } from "./customers.js";
import { invoiceRoutes } from "./invoices.js";
import { memberRoutes } from "./members.js";
import { integrationRoutes } from "./integrations.js";
import { auditRoutes } from "./audit.js";
import { surveyRoutes, surveyLinkRoutes } from "./surveys.js";

export function routes(deps) {
  const r = Router();
  r.use(authRoutes(deps));
  r.use(surveyRoutes(deps));

  const org = Router({ mergeParams: true });
  org.use(ticketRoutes(deps));
  org.use(commentRoutes(deps));
  org.use(attachmentRoutes(deps));
  org.use(customerRoutes(deps));
  org.use(invoiceRoutes(deps));
  org.use(memberRoutes(deps));
  org.use(integrationRoutes(deps));
  org.use(auditRoutes(deps));
  org.use(surveyLinkRoutes(deps));
  r.use("/orgs/:orgId", authenticate(deps), orgContext(deps), org);
  return r;
}
