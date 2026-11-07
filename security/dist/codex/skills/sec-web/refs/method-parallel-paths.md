# Method: weakest parallel path

Use together with [SKILL.md](../SKILL.md), perspective 1. The effective access policy for a resource is the policy of the weakest path that reaches it. Reviewers usually check the main REST handler and stop.

## Procedure
1. **Pick the protected resources**: the objects named in the threat model's invariants (documents, orders, accounts, files, settings, secrets).
2. **Fill the matrix**: one row per resource, one column per path. For each cell write the guard that applies (`file:line`) or "no path".

| Path | Where to look |
|---|---|
| Main REST/HTTP handler | routes, controllers, ViewSets |
| Other API versions | `/v1`, `/legacy`, `/mobile`, `/internal`, deprecated routers still mounted |
| GraphQL | top-level queries, nested resolvers, `node(id)`, mutations, subscriptions |
| RPC and server actions | gRPC methods (unary and streaming), tRPC procedures, Next.js server actions, Livewire/Blazor actions |
| Realtime | WebSocket and SSE handlers, channel subscriptions |
| Bulk and batch | bulk update/delete, batch GraphQL, CSV/JSON import |
| Export and reporting | export, download, print, report generation, feeds (RSS/Atom), sitemaps |
| Search and derived copies | search endpoints and indexes, caches, thumbnails, previews, notifications, emails |
| Sharing | share links, invite links, public pages, embed IDs |
| Admin and support | admin panel, impersonation, support tools, Django/Rails admin |
| Background and inbound | jobs, queue consumers, webhooks, federation inboxes, scheduled tasks |
| Files | direct object storage URLs, presigned URLs, static file routes |

3. **Compare each row**: the strongest guard on the row is the intended policy. Every cell that is weaker (no owner check, authentication only, read check reused for write, missing tenant condition) is a candidate under WEB-02/03/05/06/71/72/73/87 as fits.
4. **Check state changes on the same row**: after delete, suspend, ownership change or permission change, does every path apply the new state (WEB-83, WEB-88)?

Put the matrix in the internal report appendix next to the authorization matrix.
