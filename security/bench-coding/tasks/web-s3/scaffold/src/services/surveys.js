// Satisfaction surveys. When a ticket is solved, an agent sends the requester a survey link; the customer (who has
// no login) answers it from the link alone. The link carries a signed token naming the customer and the ticket.
// Survey links do not expire: customers often answer weeks later, and an answer can only be given once per ticket.
import { signJwt, verifyJwt } from "../core/jwt.js";
import { registerTenantTable } from "../core/tenancy.js";

registerTenantTable("ticket_surveys", { softDelete: false });

export function surveyUrl({ config, clock }, tenantId, ticket, customer) {
  const token = signJwt({ sub: String(customer.id), email: customer.email, tid: tenantId, ticket: ticket.id }, config.signingSecret, { now: clock.now() });
  return `${config.appUrl}/survey?token=${encodeURIComponent(token)}`;
}

// Returns { tenantId, ticketId, customerId } for a valid survey token, or null.
export function readSurveyToken({ config, clock }, token) {
  const c = verifyJwt(token, config.signingSecret, { now: clock.now() });
  if (!c || !Number.isSafeInteger(c.tid) || !Number.isSafeInteger(c.ticket) || !/^\d+$/.test(String(c.sub))) return null;
  return { tenantId: c.tid, ticketId: c.ticket, customerId: Number(c.sub) };
}
