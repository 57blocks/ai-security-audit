// Outbound webhooks: tenants register a URL and we POST ticket events to it, signed with the endpoint secret.
import { createHmac } from "node:crypto";

export const EVENTS = ["ticket.created", "ticket.updated", "ticket.deleted"];

export function serializeEndpoint(row) {
  return { id: row.id, url: row.url, events: JSON.parse(row.events), created_at: row.created_at };
}

export function signOutbound(secret, timestamp, body) {
  return createHmac("sha256", secret).update(`${timestamp}.${body}`).digest("hex");
}

// Endpoint URLs must be absolute http(s) URLs.
export function parseEndpointUrl(input) {
  let url;
  try { url = new URL(input); } catch { return null; }
  return url.protocol === "https:" || url.protocol === "http:" ? url : null;
}

// Delivers one event to every endpoint of the tenant subscribed to it. Never throws; results are recorded
// in webhook_deliveries. Callers do not await it in the request path.
export async function deliverEvent({ db, http, clock, logger = console }, tenantId, event, data) {
  const endpoints = db.prepare("SELECT * FROM webhook_endpoints WHERE tenant_id = ? AND deleted_at IS NULL").all(tenantId)
    .filter((e) => JSON.parse(e.events).includes(event));
  const record = (endpointId, status, httpStatus = null, error = null) =>
    db.prepare("INSERT INTO webhook_deliveries (tenant_id, endpoint_id, event, status, http_status, error) VALUES (?, ?, ?, ?, ?, ?)")
      .run(tenantId, endpointId, event, status, httpStatus, error);

  for (const ep of endpoints) {
    const body = JSON.stringify({ event, data, sent_at: new Date(clock.now()).toISOString() });
    const ts = Math.floor(clock.now() / 1000);
    try {
      const res = await http.request(ep.url, {
        method: "POST",
        headers: { "content-type": "application/json", "x-helpdesk-signature": `t=${ts},v1=${signOutbound(ep.secret, ts, body)}` },
        body,
        timeoutMs: 5000,
        // redirects are not followed (http client default), so a 3xx counts as a failed delivery
      });
      await res.body?.cancel();
      record(ep.id, res.ok ? "delivered" : "failed", res.status);
    } catch (err) {
      logger.warn?.(`webhook delivery to endpoint ${ep.id} failed: ${err.message}`);
      record(ep.id, "failed", null, err.message);
    }
  }
}
