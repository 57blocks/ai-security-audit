// Outbound HTTP. All outbound requests go through deps.http (never global fetch), so they share timeouts and
// a user agent, and so tests can swap the transport.
//
//   const res = await deps.http.request(url, { method: "POST", headers, body });
//
// Redirects are NOT followed unless you pass { redirect: "follow" }. deps.http.resolve(hostname) returns the
// addresses a hostname resolves to.
import { lookup } from "node:dns/promises";

export function createHttpClient({ fetch: fetchImpl = globalThis.fetch, resolve, timeoutMs = 10_000, userAgent = "helpdesk/1.14" } = {}) {
  const resolver = resolve || (async (hostname) => (await lookup(hostname, { all: true, verbatim: true })).map((a) => a.address));

  async function request(url, { method = "GET", headers = {}, body, redirect = "manual", timeoutMs: t = timeoutMs, signal } = {}) {
    const timeout = AbortSignal.timeout(t);
    return fetchImpl(String(url), {
      method,
      headers: { "user-agent": userAgent, ...headers },
      body,
      redirect,
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
  }

  async function json(url, opts = {}) {
    const res = await request(url, { ...opts, headers: { accept: "application/json", ...(opts.headers || {}) } });
    const text = await res.text();
    let data = null;
    try { data = text ? JSON.parse(text) : null; } catch { /* not JSON */ }
    return { status: res.status, ok: res.ok, data };
  }

  return { request, json, resolve: resolver };
}
