# Card web/access: who may call it, and which objects they may touch

**Use when** adding or changing any route, controller action, resolver, server action, RPC method, WebSocket handler, queue consumer or admin page, and whenever code loads, lists, updates, deletes, exports or downloads a record by id.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Authenticated by default.** The new entry point sits behind the project's existing authentication (global guard, router-level middleware, `Depends`, `@PreAuthorize`). A public route is an explicit, commented exception. (WEB-05, WEB-127)
2. **Function-level check.** The handler checks the role or permission for this action on the server, even when the UI hides the button. Bulk, export, import, preview and "test" variants get the same check as the single action. (WEB-05, WEB-06, WEB-90)
3. **Object-level check in the query.** Load records with the access condition in the same query: `WHERE id = ? AND tenant_id = ? [AND owner_id = ?]`. Do not fetch by id and compare afterwards, and do not skip the comparison on one path. Updates and deletes carry the same condition as reads. (WEB-02, WEB-03)
4. **Identity and scope come from the session.** `user_id`, `tenant_id`, `role` and display identity are read from the authenticated principal, never from body, query, headers or a client-sent JWT claim that was not verified. (WEB-01, WEB-92)
5. **Nested resources bind the parent.** `/projects/:pid/tasks/:tid` loads the task with `project_id = :pid` *and* checks access to `:pid`. (WEB-02)
6. **Not visible and not found look the same.** Return 404 for an object the caller may not see; return 403 only when they can see it but may not perform this action. (WEB-02, WEB-89)
7. **Return only fields the caller may see.** Serialize through an explicit field list or response DTO, not the whole ORM row (no `password_hash`, tokens, internal flags, other tenants' ids). (WEB-07)
8. **Changing ownership or sharing is its own permission.** Fields like `owner_id`, `role`, `members`, `visibility` and share links are writable only by the actions meant for them. (WEB-60, WEB-87)
9. **Every path enforces suspension and soft delete.** Deactivated users, archived tenants and soft-deleted rows are filtered in the shared scope, not in one list query. (WEB-88)
10. **Background work keeps the tenant.** Jobs, cron and consumers carry the tenant and actor they act for; a missing tenant context denies, it does not mean "all tenants". (WEB-03, WEB-73)

## Template
```text
route  = authenticated(router)                      # 1  inherited, not per-handler opt-in
handler(req):
  actor  = req.principal                            # 4  {id, tenant_id, role} from the session
  require(can(actor, "orders.update"))              # 2  role/permission for this action
  order  = Orders.scopedTo(actor).find(id)          # 3  WHERE id=? AND tenant_id=? [AND owner_id=?]
  if not order: return 404                          # 6
  ...change only the fields this action owns...     # 8
  return OrderView(order)                           # 7  explicit fields
```
Put the scope in one place (`scopedTo(actor)`, a repository method, an ORM default scope, a policy object) and call it from every handler. If the project already has one, use it.

## Wrong vs right
```js
// Wrong: fetch by id, then nothing (or a check on one path only)
const order = db.get("SELECT * FROM orders WHERE id = ?", req.params.id);
res.json(order);

// Right: the access condition is part of the lookup, and the response is shaped
const order = db.get(
  `SELECT id, item, amount_cents, status, user_id, created_at FROM orders
   WHERE id = ? AND tenant_id = ? AND (? = 'admin' OR user_id = ?)`,
  id, actor.tenant_id, actor.role, actor.id);
if (!order) return res.status(404).json({ error: "not_found" });
res.json(order);
```

## Negative tests to write
- No credentials → 401 on every new route and method.
- User of tenant B requests tenant A's object by id: GET, PATCH, DELETE, download, export → 404, and the row is unchanged.
- Regular user calls the admin-only action → 403. Regular user reads another user's object in the same tenant, when visibility is per owner → 404.
- A list or search as tenant B never contains tenant A ids.
- Nested route with a parent the caller owns and a child from another parent → 404.

Framework specifics (global guards, DRF permissions, Spring method security, Next.js server actions): your `fw-*` file, section "access".
