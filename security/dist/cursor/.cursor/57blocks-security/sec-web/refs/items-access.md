# sec-web items: access control

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### A. Access control


### WEB-01 Trusting client-supplied identity fields · default P0
- **What to look for**: `req.body.userId`, `?user_id=`, an `X-User-Id` header, a hidden form field `role` used directly as "the current user"; `createOrder({ userId: body.userId })`.
- **How to confirm**: Send a request with A's token, change `userId` to B, and see whether you read/write as B.
- **False positives**: Admin endpoints that already verify the caller is an admin; service-to-service calls where the header is injected by the gateway and the service cannot be reached directly (check the deployment).
- **Fix**:
  ```ts
  const userId = req.user.id;            // from the verified session/JWT
  await createOrder({ ...dto, userId }); // never read body.userId
  ```
- **Source**: OWASP Top 10 2025 A01; OWASP API Security Top 10 2023 API1; CWE-639; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Access control"

### WEB-02 IDOR / BOLA: fetching objects by ID without checking ownership · default P1 (P0 when reachable anonymously, or when a newly registered user can bulk-obtain this application's credentials/password hashes/session tokens; P2 when only names/counts/config metadata leak)
- **What to look for**: `findById(req.params.id)`, `Order.objects.get(pk=id)`, `repo.findById(id)` followed by a direct return or modification; download/invoice/attachment endpoints; `PUT /users/:id`. Only "logged in" is checked.
- **How to confirm**: Swap resource IDs between two regular accounts (including update/delete/download/export). Sequential IDs that can be enumerated in bulk only mean higher exploitability; severity still follows the IDOR tiers in severity.md.
- **False positives**: The resource is public by design; the ID is an unguessable UUID **and** the endpoint is read-only and non-sensitive (a UUID does not replace authorization; it only lowers exploitability, by at most one level).
- **Fix**:
  ```ts
  const order = await db.order.findFirst({ where: { id, userId: req.user.id } });
  if (!order) return res.status(404).end();   // do not distinguish "not found" from "forbidden"
  ```
- **Source**: OWASP API Security Top 10 2023 API1; CWE-639; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-idor-vulnerabilities

### WEB-03 Missing multi-tenant isolation · default P0
- **What to look for**: SaaS queries missing the `tenant_id`/`org_id` condition; `tenantId` taken from the request instead of the session; Supabase tables without RLS or the frontend using the `service_role` key; cache keys, search indexes, file storage paths without the tenant.
- **How to confirm**: Can a tenant A user get tenant B data through lists, search, export or cache hits?
- **False positives**: Single-tenant deployment; isolation enforced by database RLS with a policy covering all operations on that table.
- **Fix**: Enforce the tenant condition in a shared repository/middleware layer; enable RLS in Supabase and keep `service_role` server-side only.
  ```sql
  alter table invoices enable row level security;
  create policy tenant_iso on invoices using (org_id = (auth.jwt()->>'org_id')::uuid);
  ```
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 DATA-ISOLATION-AND-LIFECYCLE.md "Missing tenant or owner enforcement"; affaan-m/ECC@b38be6a7 skills/security-review "Row Level Security"; OWASP ASVS 5.0 V8

### WEB-04 Mass assignment: writing the whole request body into a model · default P1 (P0 when role/balance/tenant/verified status can be changed)
- **What to look for**: `User.update(req.body)`, `prisma.user.update({ data: req.body })`, `Model(**request.json)`, `$user->fill($request->all())`, Spring binding entities directly, Go `json.Decode` into a DB model.
- **How to confirm**: Add `"role":"admin"`, `"isVerified":true`, `"balance":99999`, `"orgId":"..."` on sign-up/profile update and see whether they are persisted.
- **False positives**: A DTO/schema already picks only allowlisted fields (zod `.strict()`, Pydantic models, `$fillable`, `@JsonIgnoreProperties`).
- **Fix**:
  ```ts
  const dto = z.object({ name: z.string().max(80), avatar: z.string().url() }).strict().parse(req.body);
  await db.user.update({ where: { id: req.user.id }, data: dto });
  ```
- **Source**: OWASP API Security Top 10 2023 API3; CWE-915; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-mass-assignment-in-rest-apis

### WEB-05 Missing function-level authorization / permissions only in the frontend · default P1 (P0 when anonymous users or any newly registered user can perform admin operations or escalate to admin; P2 when a delegated admin oversteps into destructive operations without privilege escalation)
- **What to look for**: `/admin/*`, `/internal/*` routes with only `authenticate` and no role check; permissions expressed only as hidden frontend buttons, route guards, `if (user.isAdmin)` rendering; new endpoints that forgot the global guard.
- **How to confirm**: curl admin endpoints directly with a regular user token; list all routes against their middleware (does "deny by default" hold?).
- **False positives**: Global middleware denies by default, and the route is explicitly marked public and really should be public.
- **Fix**: Server-side deny-by-default; routes declare the required permission explicitly.
  ```ts
  router.post('/admin/refund', requireAuth, requireRole('admin'), refundHandler);
  ```
- **Source**: OWASP API Security Top 10 2023 API5; CWE-862; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Authorization logic bypasses"

### WEB-06 Bulk, export and nested resolution bypass per-item authorization · default P1
- **What to look for**: `POST /bulk-delete {ids:[...]}` checks only the first item or none; export/report endpoints query the whole table by filter; GraphQL top-level queries are authorized but nested resolvers (`user.orders`, `node(id)`) are not; two paths to the same state change, one with weaker permissions.
- **How to confirm**: Mix other users' IDs into a bulk ID list; reach other users' objects through GraphQL relation fields.
- **False positives**: The bulk SQL already includes the owner condition (`WHERE id IN (...) AND owner_id = ?`).
- **Fix**: Enforce authorization in the data layer (query conditions) rather than at the entry point; in GraphQL authorize in every object resolver or at the DataLoader layer.
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Access control" "Feature abuse and data leakage"; OWASP API Security Top 10 2023 API1/API5

### WEB-07 Excessive data exposure: returning whole ORM rows · default P1
- **What to look for**: `res.json(user)` returns `passwordHash`, `resetToken`, `mfaSecret`, internal notes, other users' emails/phone numbers; list endpoints return full objects and rely on the frontend to show only a few columns.
  **Cross-user dedup/existence oracle**: "already exists" checks on create, import, favorite or upload (dedup by URL, file hash, email, phone number, name) without a user/tenant/visibility condition, which find another user's private record and then return an "already exists" message, return or merge that user's object (including id, content, metadata), or attach that object to the current user. Even leaking only "exists or not" is an existence oracle for other users' private data. The same dedup logic is often spread across several entry points (single create, bulk import, browser extension/bookmarklet, duplicate prompt); check each one and merge them into one root cause.
- **How to confirm**: Look at the actual response JSON, not the UI. For dedup: create a private object with account A, submit the same key value with account B, and see whether B's response message, status code or body changes with A's data.
- **Severity**: Cross-user dedup leaking only existence/names → P2; returning or merging another user's object content → P1.
- **False positives**: The fields are already excluded at the serialization layer (`select`, `@JsonIgnore`, `exclude`, Resource classes).
- **Fix**: Explicit `select` / response DTO allowlist.
  ```ts
  db.user.findUnique({ where: { id }, select: { id: true, name: true, avatar: true } });
  ```
- **Source**: OWASP API Security Top 10 2023 API3; CWE-213, CWE-203; bench web-2 GHSA-m2vw-5qrg-6x57; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-excessive-data-exposure-in-api

### WEB-60 Who may modify ownership/sharing/ACL fields, and "visible means writable" · default P1
- **What to look for**: Writable `owner`, `user_id`, `set_permissions`, `shared_with`, `members`, `visibility`, `is_public` and similar fields in serializers/forms/DTOs that only require the object's change/edit permission (changing ownership and sharing should be a separate, higher permission); Policy/Guard `update()`/`delete()` that directly `return $this->view(...)`, or reuse the "visible unless private" read check, so "can see" equals "can edit/delete".
- **How to confirm**: As a non-owner granted edit access, submit `owner=<self>` or modify `set_permissions`/`shared_with`, and see whether you take over the object or grant extra rights to yourself/others; with a regular account, send `PUT`/`PATCH`/`DELETE` to another user's object that is `internal`/`public` visible. A test that "asserts this behavior" does not mean the behavior is intended and safe; "by design" needs supporting docs, UI copy or a maintainer statement.
- **False positives**: Docs explicitly state the object is collaboratively writable, and ownership/sharing fields are still modifiable only by the owner or an admin.
- **Fix**: Before changing ownership/sharing, separately check `request.user == obj.owner or request.user.is_superuser`; otherwise drop those fields from `validated_data` (or return 403); update/delete policies require ownership or explicit write sharing and do not reuse view.
  ```python
  def update(self, instance, validated_data):
      if not (self.context["request"].user == instance.owner or self.context["request"].user.is_superuser):
          for f in ("owner", "set_permissions"): validated_data.pop(f, None)
      return super().update(instance, validated_data)
  ```
- **Source**: bench web-1 GHSA-w47q-3m69-84v8; bench web-2 GHSA-cj8f-h888-m57m; CWE-639, CWE-285; OWASP API Security Top 10 2023 API1/API5
