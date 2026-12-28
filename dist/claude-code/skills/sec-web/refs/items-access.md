# sec-web items: access control

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### A. Access control


### WEB-01 Trusting client-supplied identity fields · default P0
- **What to look for**: `req.body.userId`, `?user_id=`, an `X-User-Id` header, a hidden form field `role` used directly as "the current user"; `createOrder({ userId: body.userId })`.
- **How to confirm**: Send a request with A's token, change `userId` to B, and see whether you read/write as B.
- **Related**: Attribution fields shown to others (author name, email, `createdBy`) taken from the body for a signed-in user are WEB-92, not this item.
- **False positives**: Admin endpoints that already verify the caller is an admin; service-to-service calls where the header is injected by the gateway and the service cannot be reached directly (check the deployment).
- **Fix**:
  ```ts
  const userId = req.user.id;            // from the verified session/JWT
  await createOrder({ ...dto, userId }); // never read body.userId
  ```
- **Source**: OWASP Top 10 2025 A01; OWASP API Security Top 10 2023 API1; CWE-639; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Access control"

### WEB-02 IDOR / BOLA: fetching objects by ID without checking ownership · default P1 (P0 when reachable anonymously, or when a newly registered user can bulk-obtain this application's credentials/password hashes/session tokens; P2 when only names/counts/config metadata leak)
- **What to look for**: `findById(req.params.id)`, `Order.objects.get(pk=id)`, `repo.findById(id)` followed by a direct return or modification; download/invoice/attachment endpoints; `PUT /users/:id`. Only "logged in" is checked.
- **Also check**: (a) nested routes `/parents/:pid/children/:cid` where the permission check runs on the parent id from the URL but the child is loaded, updated, deleted or downloaded by its own id alone (`WHERE id = :cid`), so a caller passes a parent they can access with another parent's child id; the query must bind both (`WHERE id = :cid AND parent_id = :pid`) (Vikunja GHSA-jfmm, GHSA-mr3j, GHSA-f95f). (b) Optional per-user restrictions ("see only assigned items", "limit customer visibility", read-only member) applied in list and search queries but not in the show/edit/update policy or AJAX actions on a single object (FreeScout GHSA-xvch, GHSA-9wc4). (c) Object identity beyond "owner matches": global or polymorphic ids (Relay `gid://app/Type/1`, `from_global_id`, `noteable_type` + `noteable_id`) resolved without asserting the expected type, so the handler authorizes whatever object came back (a `Note`) and acts on it as the expected type (a `Snippet`), or a client-chosen type selects an unscoped finder; move/copy/transfer/duplicate actions that authorize the source but not the destination container. Require the decoded type to equal the expected class and authorize both ends of a move (recomputing inherited access after the move: WEB-83).
- **How to confirm**: Swap resource IDs between two regular accounts (including update/delete/download/export). Sequential IDs that can be enumerated in bulk only mean higher exploitability; severity still follows the IDOR tiers in severity.md.
- **False positives**: The resource is public by design; the ID is an unguessable UUID **and** the endpoint is read-only and non-sensitive (a UUID does not replace authorization; it only lowers exploitability, by at most one level).
- **Fix**:
  ```ts
  const order = await db.order.findFirst({ where: { id, userId: req.user.id } });
  if (!order) return res.status(404).end();   // do not distinguish "not found" from "forbidden"
  ```
- **Source**: OWASP API Security Top 10 2023 API1; CWE-639; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-idor-vulnerabilities; https://github.com/go-vikunja/vikunja/security/advisories/GHSA-jfmm-mjcp-8wq2, https://github.com/go-vikunja/vikunja/security/advisories/GHSA-mr3j-p26x-72x4, https://github.com/go-vikunja/vikunja/security/advisories/GHSA-f95f-77jx-fcjc; https://github.com/freescout-help-desk/freescout/security/advisories/GHSA-xvch-f75c-8w8q, https://github.com/freescout-help-desk/freescout/security/advisories/GHSA-9wc4-vchw-mr3m; GHSA-gf8r-4p6m-v8vr (Kanboard); GHSA-xhq8-8c5v-w8ff (Saleor); HackerOne 858671, 790786, 1751258 (GitLab)

### WEB-03 Missing multi-tenant isolation · default P0
- **What to look for**: SaaS queries missing the `tenant_id`/`org_id` condition; `tenantId` taken from the request instead of the session; Supabase tables without RLS or the frontend using the `service_role` key; cache keys, search indexes, file storage paths without the tenant (see WEB-86 for key collisions, WEB-87 for caches/indexes).
  **Paths around the scope**: RLS or ORM default scopes (`default_scope`, Django custom managers, Hibernate `@Filter`, Prisma extensions) bypassed by service-role/admin clients, `unscoped`/`withoutGlobalScopes()`/`Model._base_manager`, raw SQL, views and aggregates; background jobs, cron, queue consumers and webhooks that run without a tenant context (missing context must deny, not mean "all tenants"); legacy or migrated rows with `tenant_id`/`owner_id` NULL treated as public or matched by `IS NULL` branches.
- **How to confirm**: Can a tenant A user get tenant B data through lists, search, export or cache hits? Grep for every bypass client/`unscoped` call and check what scopes the query instead; count rows with NULL tenant/owner in a seeded DB and see who can read them.
- **False positives**: Single-tenant deployment; isolation enforced by database RLS with a policy covering all operations on that table, and the bypass client is used only in code that sets the tenant predicate itself.
- **Fix**: Enforce the tenant condition in a shared repository/middleware layer; enable RLS in Supabase and keep `service_role` server-side only.
  ```sql
  alter table invoices enable row level security;
  create policy tenant_iso on invoices using (org_id = (auth.jwt()->>'org_id')::uuid);
  ```
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 DATA-ISOLATION-AND-LIFECYCLE.md "Missing tenant or owner enforcement"; affaan-m/ECC@b38be6a7 skills/security-review "Row Level Security"; OWASP ASVS 5.0 V8; ASVS 5.0 8.4.1; cloudflare/security-audit-skill@c1c8a8c1 DATA-ISOLATION-AND-LIFECYCLE.md "Policy and query disagreement", "Migration default and ownership confusion"

### WEB-04 Mass assignment: writing the whole request body into a model · default P1 (P0 when role/balance/tenant/verified status can be changed)
- **What to look for**: `User.update(req.body)`, `prisma.user.update({ data: req.body })`, `Model(**request.json)`, `$user->fill($request->all())`, Spring binding entities directly, Go `json.Decode` into a DB model.
  **Framework variants**: Spring `@InitBinder` with `setDisallowedFields` (denylist; case and nested-path gaps, GHSA-4wp7-92pw-q264) instead of `setAllowedFields`; Django admin `list_editable` and inlines that create/change rows for staff with only view/change permission via a forged POST; Rails Active Storage direct uploads accepting client `content_type`/`metadata` (`identified`, `analyzed`); Livewire public properties typed as models/objects (hydrated from the client, see WEB-41). For binding into nested object graphs (`class.module…`, Struts OGNL) see WEB-109.
- **Also check**: the accepted field set against the permission that guards the endpoint, not against the model. A model-wide allowlist (`$fillable`, `attr_accessible`, one shared update DTO) is one list for every action: an endpoint guarded by a narrow permission (edit signature only, auto-reply only, invite activation, setup wizard, profile, a manager editing users of their team) that calls `fill($request->all())` lets that caller set every other listed field. Flag sensitive columns inside the model allowlist (`password`, `email`, `role`, `status`, `type`, file paths such as `photo_url`, mail-server/SMTP credentials, integration ids such as `channel_id`) and policies that grant `update` more broadly than the action needs (FreeScout GHSA-7h5m, GHSA-2c82, GHSA-7fjp, GHSA-jgj2). "Test settings", preview and dry-run endpoints must run only the saved, validated config, not request-supplied mappings or queries executed with the server's stored credentials (Passbolt directory sync `fields_mapping`, Cure53 PBL-09-002).
- **How to confirm**: Add `"role":"admin"`, `"isVerified":true`, `"balance":99999`, `"orgId":"..."` on sign-up/profile update and see whether they are persisted.
- **False positives**: A dedicated input DTO/schema or explicit allowlist picks, **for this action**, only the fields the caller's permission covers (zod `.strict()`, Pydantic input models, a per-action `setAllowedFields`/`permit(...)`/`$request->only([...])`). A model-wide `$fillable`/`attr_accessible`/`$guarded` list does not clear the finding by itself: check which fields it contains and which endpoints call `fill()`. Annotation-based hiding on the entity itself (`@JsonIgnore`, `@JsonView`, `@JsonIgnoreProperties`) is **not** sufficient: jackson-databind has had repeated bypasses of these annotations on deserialization, so an entity bound directly stays a finding.
- **Fix**:
  ```ts
  const dto = z.object({ name: z.string().max(80), avatar: z.string().url() }).strict().parse(req.body);
  await db.user.update({ where: { id: req.user.id }, data: dto });
  ```
- **Source**: OWASP API Security Top 10 2023 API3; CWE-915; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-mass-assignment-in-rest-apis; ASVS 5.0 15.3.3; GHSA-5gvw-p9qm-jgwh, GHSA-mhm7-754m-9p8w, GHSA-5hh8-q8hv-fr38, GHSA-rcqc-6cw3-h962, GHSA-3pjw-73gf-8qr5, GHSA-9fxm-vc8v-hj55, GHSA-5jmj-h7xm-6q6v (jackson-databind); GHSA-4wp7-92pw-q264 (Spring DataBinder); GHSA-pwjp-ccjc-ghwg, GHSA-mmwr-2jhp-mc7j (Django admin); GHSA-qcfx-2mfw-w4cg (Active Storage); GHSA-29cq-5w36-x7w3 (Livewire); FreeScout https://github.com/freescout-help-desk/freescout/security/advisories/GHSA-7h5m-q39p-h849, https://github.com/freescout-help-desk/freescout/security/advisories/GHSA-2c82-qx7x-35h8, https://github.com/freescout-help-desk/freescout/security/advisories/GHSA-7fjp-538q-9vrf, https://github.com/freescout-help-desk/freescout/security/advisories/GHSA-jgj2-x749-5wc7; Cure53 Passbolt PBL-09-002 (https://cure53.de/review-report_passbolt-directorytree.pdf)

### WEB-05 Missing function-level authorization / permissions only in the frontend · default P1 (P0 when anonymous users or any newly registered user can perform admin operations or escalate to admin; P2 when a delegated admin oversteps into destructive operations without privilege escalation)
- **What to look for**: `/admin/*`, `/internal/*` routes with only `authenticate` and no role check; permissions expressed only as hidden frontend buttons, route guards, `if (user.isAdmin)` rendering; new endpoints that forgot the global guard.
  **Method and handler-kind gaps**: guards scoped to verbs (`methods: ['GET']`, `<http-method>`, `.requestMatchers(HttpMethod.POST, …)`) while HEAD is served by the GET handler or `_method`/`X-HTTP-Method-Override` rewrites the verb after the check (details in WEB-102); inherited framework actions the business never needed (DRF `ModelViewSet` `destroy`/`update`, Rails `resources` without `only:`, Laravel `Route::resource`) with weaker checks than the custom ones; paid-plan or feature entitlements enforced only in the client or a feature-flag UI; Spring Boot relying on the default filter chain instead of an explicit `SecurityFilterChain` ending in `anyRequest().authenticated()`; reverse-proxy routes (Echo `middleware.Proxy`, `http-proxy-middleware`) whose WebSocket upgrade bypasses route middleware. For annotations/hooks that exist but are not applied see WEB-127.
- **How to confirm**: curl admin endpoints directly with a regular user token; list all routes against their middleware (does "deny by default" hold?). Repeat each guarded call with `HEAD`, `OPTIONS`, `X-HTTP-Method-Override: DELETE` and the inherited actions the router generates.
- **False positives**: Global middleware denies by default, and the route is explicitly marked public and really should be public.
- **Fix**: Server-side deny-by-default; routes declare the required permission explicitly.
  ```ts
  router.post('/admin/refund', requireAuth, requireRole('admin'), refundHandler);
  ```
- **Source**: OWASP API Security Top 10 2023 API5; CWE-862; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Authorization logic bypasses"; CWE-650; PortSwigger Web Security Academy "Access control vulnerabilities" (method-based access control); ASVS 5.0 8.2.1, 8.3.1; GHSA-8v8j-3hxp-93wr, GHSA-rc42-6c7j-7h5r (Spring Boot); GHSA-cxf3-9h37-7rr8 (Echo proxy)

### WEB-06 Bulk, export and nested resolution bypass per-item authorization · default P1
- **What to look for**: `POST /bulk-delete {ids:[...]}` checks only the first item or none; export/report endpoints query the whole table by filter; GraphQL top-level queries are authorized but nested resolvers (`user.orders`, `node(id)`) are not; two paths to the same state change, one with weaker permissions.
- **How to confirm**: Mix other users' IDs into a bulk ID list; reach other users' objects through GraphQL relation fields.
- **False positives**: The bulk SQL already includes the owner condition (`WHERE id IN (...) AND owner_id = ?`).
- **Fix**: Enforce authorization in the data layer (query conditions) rather than at the entry point; in GraphQL authorize in every object resolver or at the DataLoader layer.
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Access control" "Feature abuse and data leakage"; OWASP API Security Top 10 2023 API1/API5

### WEB-07 Excessive data exposure: returning whole ORM rows · default P1
- **What to look for**: `res.json(user)` returns `passwordHash`, `resetToken`, `mfaSecret`, internal notes, other users' emails/phone numbers; list endpoints return full objects and rely on the frontend to show only a few columns.
  **Cross-user dedup/existence oracle**: "already exists" checks on create, import, favorite or upload (dedup by URL, file hash, email, phone number, name) without a user/tenant/visibility condition, which find another user's private record and then return an "already exists" message, return or merge that user's object (including id, content, metadata), or attach that object to the current user. Even leaking only "exists or not" is an existence oracle for other users' private data. The same dedup logic is often spread across several entry points (single create, bulk import, browser extension/bookmarklet, duplicate prompt); check each one and merge them into one root cause.
  **Redaction and token pages**: redaction of concealed or hash fields keyed on the output name is bypassed by aliasing (`alias[x]=password`, GraphQL aliases); redact by source field after alias, projection and expansion (Directus GHSA-p8v3-m643-4xqx). Session or "user info" pages that serialize upstream IdP access/ID tokens on an origin shared with proxied apps hand those tokens to any script there (Pomerium GHSA-rrqr-7w59-637v).
- **How to confirm**: Look at the actual response JSON, not the UI. For dedup: create a private object with account A, submit the same key value with account B, and see whether B's response message, status code or body changes with A's data.
- **Severity**: Cross-user dedup leaking only existence/names → P2; returning or merging another user's object content → P1.
- **False positives**: The fields are already excluded at the serialization layer (`select`, `@JsonIgnore`, `exclude`, Resource classes).
- **Fix**: Explicit `select` / response DTO allowlist.
  ```ts
  db.user.findUnique({ where: { id }, select: { id: true, name: true, avatar: true } });
  ```
- **Source**: OWASP API Security Top 10 2023 API3; CWE-213, CWE-203; bench web-2 GHSA-m2vw-5qrg-6x57; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-excessive-data-exposure-in-api; GHSA-p8v3-m643-4xqx (Directus); GHSA-rrqr-7w59-637v (Pomerium)

### WEB-60 Who may modify ownership/sharing/ACL fields, and "visible means writable" · default P1
- **What to look for**: Writable `owner`, `user_id`, `set_permissions`, `shared_with`, `members`, `visibility`, `is_public` and similar fields in serializers/forms/DTOs that only require the object's change/edit permission (changing ownership and sharing should be a separate, higher permission); Policy/Guard `update()`/`delete()` that directly `return $this->view(...)`, or reuse the "visible unless private" read check, so "can see" equals "can edit/delete".
- **How to confirm**: As a non-owner granted edit access, submit `owner=<self>` or modify `set_permissions`/`shared_with`, and see whether you take over the object or grant extra rights to yourself/others; with a regular account, send `PUT`/`PATCH`/`DELETE` to another user's object that is `internal`/`public` visible. A test that "asserts this behavior" does not mean the behavior is intended and safe; "by design" needs supporting docs, UI copy or a maintainer statement.
- **Related**: How much a grantor may grant (reshares, scoped tokens, federation grants) is WEB-134.
- **False positives**: Docs explicitly state the object is collaboratively writable, and ownership/sharing fields are still modifiable only by the owner or an admin.
- **Fix**: Before changing ownership/sharing, separately check `request.user == obj.owner or request.user.is_superuser`; otherwise drop those fields from `validated_data` (or return 403); update/delete policies require ownership or explicit write sharing and do not reuse view.
  ```python
  def update(self, instance, validated_data):
      if not (self.context["request"].user == instance.owner or self.context["request"].user.is_superuser):
          for f in ("owner", "set_permissions"): validated_data.pop(f, None)
      return super().update(instance, validated_data)
  ```
- **Source**: bench web-1 GHSA-w47q-3m69-84v8; bench web-2 GHSA-cj8f-h888-m57m; CWE-639, CWE-285; OWASP API Security Top 10 2023 API1/API5

### A2. Data isolation and lifecycle


### WEB-86 Key and namespace collisions: different inputs, one storage key · default P1 (P0 when it overwrites an admin or another user's account)
- **What to look for**: Username/slug/file-name sanitizers that are many-to-one (`cleanUsername`, `slugify`, stripping `..`, mapping characters to `-`, lowercasing, truncation) whose output becomes a home directory, storage path, cache key or primary key without a uniqueness check on the *derived* value; uniqueness checked on one key but the record saved under another (`if exists(obj.getKey())` then `storage.write(body.username)`, key empty for form-created objects); composite keys/dedup keys/object paths missing tenant or environment (`cache.set(slug)`, `s3://bucket/${filename}`); state restored across types (form flash, draft, wizard state) into another collection's storage; logins that accept username or email with uniqueness enforced per column, so one user's username equals another's email (Grafana GHSA-gj7m-853r-289r).
- **How to confirm**: With two test accounts, register or rename to inputs that normalize alike (`alice`, `alice/`, `Alice`, `al..ice`) and check whether both resolve to the same directory/record; create an object via the form path and check which key the save uses versus the key the duplicate check used.
- **False positives**: Canonical key computed once, stored, and enforced by a unique index; collisions rejected before any write.
- **Fix**: Derive the canonical key once, check and persist with a DB unique constraint on that exact key (scoped by tenant), and write to the key you authorized, never to a field re-read from the request. Unicode/case-folding collisions: see WEB-99.
- **Source**: CWE-694, CWE-178; cloudflare/security-audit-skill@c1c8a8c1 DATA-ISOLATION-AND-LIFECYCLE.md "Composite-key and namespace collision"; bench web-6 GHSA-7rc3-g7h6-22m7; bench web-7 GHSA-6c4v-4wrv-3559; GHSA-gj7m-853r-289r (Grafana)

### WEB-87 Derived copies and share links drift from the source ACL · default P1 (P2 when only names/titles of private objects leak)
- **What to look for**: Feeds (RSS/Atom), sitemaps, search indexes and "more like this"/related queries, exports, previews, thumbnails, drafts, notification and email digests, embeddings, app caches (`'use cache'`/`unstable_cache` keyed without user or tenant, Django `cache_page` on session views without `vary_on_cookie`) that read objects without the visibility/owner filter the main view applies; public share links and preview tokens that load the object but never re-check the creator's current permission (`Perm.Share`/`Perm.Download` revoked, user removed) or the object's current ACL; shares created for paths that do not exist yet or outside the creator's scope.
- **How to confirm**: Make an object private (or revoke the sharer's permission, or delete the object) with account A, then fetch the feed/search/export/preview/share link as account B or anonymously; create a share for a non-existent path and later create a file there.
- **False positives**: The derived endpoint calls the same policy/scoped query as the primary view at read time; caches are keyed by user/tenant or marked private.
- **Fix**: Authorize at retrieval time on every derived surface (not only at ingestion); invalidate on ACL/lifecycle change; share links re-check the issuer's current rights and the object's existence and scope on every access. Shared/CDN caches: see WEB-63/WEB-64; signed URLs: WEB-57; role changes: WEB-83.
- **Source**: CWE-285, CWE-524; cloudflare/security-audit-skill@c1c8a8c1 DATA-ISOLATION-AND-LIFECYCLE.md "Search, cache, and index ACL drift", "Stale authorization and derived copy use"; GHSA-h694-7cp9-m8p3, GHSA-3w37-wq28-93x7 (Next.js cache); GHSA-3h9f-r86x-qvjx (Django `cache_page`); bench web-2 GHSA-j8h3-8j87-6q88; bench web-6 GHSA-v9w4-gm2x-6rvf, GHSA-3q2p-72cj-682c; bench web-1 bonus 3cbdf5d0b7

### WEB-88 Soft delete, archive and suspension not enforced on every path · default P2 (P1 when private data is exposed or suspended actors keep acting)
- **What to look for**: `deleted`/`deleted_at`/`archived`/`suspended`/`disabled` columns that some reads ignore (the flag is selected but never checked after `if (!row)`), especially public and nested procedures (comments, participants, attachments of a deleted parent); federation/import/update paths that create content for a suspended account ("update of unknown object → create"); fan-out, boosts, scheduled jobs and webhooks acting for suspended or deleted users; restore/undelete reinstating memberships, tokens or permissions revoked since; children not cascaded; deleted handles/slugs re-registrable while old references still resolve.
- **How to confirm**: Delete or suspend an object/account in a local instance, then call every read and write path for it (by id, by public slug, via children and via inbound integrations); restore it and compare its permissions with the current policy.
- **False positives**: A global scope/manager filters the lifecycle state for all queries and the bypass paths (WEB-03) do not touch this model.
- **Fix**: Apply the lifecycle predicate in a shared scope or repository and in inbound integration handlers; re-authorize restored state; cascade or tombstone children.
- **Source**: CWE-672, CWE-285; cloudflare/security-audit-skill@c1c8a8c1 DATA-ISOLATION-AND-LIFECYCLE.md "Soft-delete and tombstone bypass", "Restore reintroduces invalid state"; bench web-3 GHSA-jprp-6gw6-jwcr; bench web-8 GHSA-5h2f-wg8j-xqwp

### WEB-89 Query oracles on fields or rows the caller may not read · default P2 (P1 when a secret such as a token or hash can be recovered character by character)
- **What to look for**: List endpoints that accept arbitrary `filter`/`sort`/`group_by`/`search` field names (including fields hidden from the response: `password`, `resetToken`, `email`, private notes): DRF `ordering_fields = '__all__'`, django-filter `fields = '__all__'`, Prisma/Sequelize `where`/`orderBy` objects passed through from `req.query`, Strapi/Directus/Hasura filters on private columns); `LIKE`/prefix/`startswith` search over secret columns; counts, facets, totals and pagination metadata computed before the visibility filter; unique-constraint errors and "already exists" responses on fields of other users' private rows (dedup oracles are WEB-07; ORM operator traversal is WEB-106).
- **How to confirm**: As account B, filter or sort by a field of A's private record with two different canary prefixes and compare result counts or order; create a duplicate of A's private value and compare the error.
- **False positives**: Filter/sort fields come from an allowlist of readable fields, and aggregates run on the already-scoped query.
- **Fix**: Allowlist filterable/sortable fields per role; build counts/facets from the scoped queryset; return a generic error for unique violations on private data.
- **Source**: CWE-203, CWE-204; cloudflare/security-audit-skill@c1c8a8c1 DATA-ISOLATION-AND-LIFECYCLE.md "Enumeration and aggregate oracles"; OWASP API Security Top 10 2023 API3

### WEB-90 Import, restore and bulk-load paths bypass authorization and validation · default P1 (P0 when it yields file read/write or other users' data)
- **What to look for**: CSV/JSON/zip import, backup restore, "migrate from X", seed or sync endpoints that write `id`/`owner_id`/`tenant_id`/`role` from the file; upserts keyed on file-supplied ids that overwrite other users' rows; importers that skip the serializers/validators/policies the UI uses (raw `bulk_create`, `insertMany`, `copytree` into the datastore); archive directory or entry names used as object ids or file names; path-like fields in restored data (`history.txt` lines, attachment paths) later opened without confinement; secrets included in the backup the importer trusts.
- **How to confirm**: Export with account A, edit owner/ids/paths to canary values (another test account's id, `../canary`, an absolute path to a harmless local file), re-import as A and check what was overwritten or later read.
- **False positives**: Import calls the same service-layer create/update with the importing user's identity and re-validates every field; ids are regenerated.
- **Fix**: Treat import files as untrusted input: regenerate ids, force owner/tenant from the session, run normal validators and policies per row, confine and basename any path fields. Archive extraction: see WEB-40; paths: WEB-38.
- **Source**: CWE-285, CWE-20; cloudflare/security-audit-skill@c1c8a8c1 DATA-ISOLATION-AND-LIFECYCLE.md "Import and restore authority expansion"; bench web-5 GHSA-8757-69j2-hx56, GHSA-25g8-2mcf-fcx9

### WEB-91 Request-scoped data held in shared state · default P1
- **What to look for**: Current user/tenant/locale/permissions stored on singletons (NestJS default-scope providers with `this.currentUser`, Spring `@Service`/`@Controller` fields, ASP.NET singletons capturing scoped services), module-level variables (`let currentUser` in Express/Next server code, Python module globals instead of `flask.g`/`contextvars`), static fields; `ThreadLocal`/MDC/tenant holders not cleared in `finally` on pooled threads; memoization (`lru_cache`, `React.cache` outside a request, `memoize`) keyed without the user; async context lost across `setTimeout`/queues so a default tenant applies.
- **How to confirm**: Run two test accounts in a concurrent loop (bounded, local) against an endpoint that returns user-specific data and check for any response containing the other account's canary.
- **False positives**: Request-scoped DI, `AsyncLocalStorage`/`contextvars` set per request, ThreadLocal cleared in a filter's `finally`.
- **Fix**: Pass identity explicitly or via request-scoped context; clear thread-locals in `finally`; key caches by user/tenant.
- **Source**: CWE-488, CWE-362; ASVS 5.0 15.4.1

### WEB-92 Display identity of the signed-in user taken from the request · default P2 (P1 when the field feeds audit records or approval decisions)
- **What to look for**: Create/update handlers for comments, messages, reviews, audit or activity entries that accept `authorName`, `email`, `avatarUrl`, `createdBy`, `updatedBy`, `from` from the body even when the caller is authenticated (often added for guest posting and kept for signed-in users). WEB-01 covers identity fields used as *the acting user*; this item covers attribution fields shown to others.
- **How to confirm**: Signed in as account A, post with `authorName`/`createdBy` set to account B's name or id and see what other users and the audit log display.
- **False positives**: The field is ignored or overwritten from the session for authenticated users, and guest names are visibly marked as unverified.
- **Fix**: For authenticated callers, derive attribution from the session user; accept a free-text name only for guests and render it as guest-supplied.
- **Source**: CWE-639, CWE-348; bench web-3 GHSA-hhfc-6gq7-rrpm

### WEB-127 Declarative authorization that is silently not applied · default P1 (P0 for admin actions or anonymous reach)
- **What to look for**: Method-security annotations where the proxy never sees them: `@PreAuthorize`/`@Secured`/`@RolesAllowed` on generic super-types or parameterized interface methods, on private/final methods, or on methods called via `this.` (self-invocation), and missing `@EnableMethodSecurity`; authorization attributes that check a different object than the action uses (Livewire `#[Authorize]` with client-ordered params, policies run on a route-bound model while the action loads another id); UI-level gates as the only check (Blazor `[Authorize]`/`AuthorizeRouteView`, React route guards) while the services/APIs behind them do not authorize; hooks registered in an encapsulated scope (Fastify plugin `preHandler`, `setNotFoundHandler` hooks, Express `router.use(auth)` after the route) that sibling routes, not-found or error handlers skip.
- **How to confirm**: For each annotated/guarded action, find the code path that actually executes and call it directly (the service method, the API the component calls, a malformed URL routed to another plugin) with a regular test account; in Spring, check whether the bean is proxied and the annotated method is public and invoked from outside.
- **False positives**: A deny-by-default global layer (root `onRequest` hook, `SecurityFilterChain` `anyRequest().authenticated()` plus per-object checks in the service) already covers the action.
- **Fix**: Authorize the loaded object inside the action/service with an explicit call; put annotations on the concrete public method of the proxied bean; register auth hooks at the root.
  ```php
  public function delete(int $id) { $post = Post::findOrFail($id); $this->authorize('delete', $post); $post->delete(); }
  ```
- **Source**: CWE-863, CWE-862; ASVS 5.0 8.3.1; GHSA-8v5q-rhf3-jphm, GHSA-9pp5-9c7g-4r83 (Spring `@PreAuthorize`); GHSA-mhf7-xp6r-6qrc (Livewire); GHSA-494h-xx7x-5frh (Blazor); GHSA-p68q-wchp-6fh7 (Fastify)

### WEB-134 Delegation ceiling: reshares, scoped tokens, bot users and federation grants · default P1 (P0 when a restricted token or recipient reaches full account access)
- **What to look for**: Every place a principal creates or changes rights for another principal derived from itself (WEB-60 decides who may edit sharing fields; this item decides how much may be granted):
  - Reshare or sub-share endpoints that copy `permissions` from the request without intersecting them with the grantor's (`new & grantor.permissions`).
  - App passwords, scoped tokens and PATs that can call the token-management API (`PUT /authtokens/{id}`, scope update) with their own credential, so a restricted token widens itself.
  - Bot or service users created behind project/group tokens that get default flags (internal, non-external, full role) instead of the creator's restrictions.
  - Federation or inbound-share endpoints (`RESHARE_CHANGE_PERMISSION`, `share.update`) that accept a permission change from the recipient, authenticated only by the share secret the recipient holds.
- **How to confirm**: On a local instance: give B read+share and reshare to C with write; use a token without filesystem scope to update its own scope; as an external user, create a project token and check what its bot user can read; send the federation permission-change message as the recipient. Each must be refused or capped.
- **False positives**: Requested rights are intersected with the grantor's current effective rights at creation and re-checked at use; credential management refuses token auth and needs a full session with re-auth (WEB-77); only the owner's instance may send permission changes, authenticated as such.
- **Fix**: `granted = requested ∩ grantor.effective`, re-evaluated on every use; token and scope management session-only with recent re-auth; derived bot users inherit the creator's restriction flags; permission-changing federation messages come only from the owner side, signed by it.
- **Source**: CWE-269, CWE-863; GHSA-48m7-7r2r-838r / HackerOne 1193321, GHSA-jjm3-j9xh-5xmq, CVE-2021-32654 / HackerOne 1170024 (Nextcloud); HackerOne 1990443 (ownCloud); HackerOne 1193062 (GitLab)

### WEB-135 Stored automations run with an identity other than the one controlling their content · default P1 (P0 when it runs code or CI as another user)
- **What to look for**: Saved objects that act later or on another user's action: scheduled reports and dashboard subscriptions, alerts, pipeline schedules, mirrors and triggers, webhooks, saved queries rendered for recipients, and content references (attachments, file ids, mentions) resolved when someone else saves the object. For each, ask whose permissions it runs with (creator, owner, current editor, recipient), who can change its inputs (recipients, config, referenced ids), what happens when the creator is deleted or demoted (re-attributed to another owner without consent), and whether a privileged editor's save widens visibility of objects a lower-privileged user referenced.
- **How to confirm**: On a local instance: as a viewer, add yourself as a recipient of an admin's scheduled report and compare the data you receive; create an automation, add a second owner, delete the creator and check which identity the next run uses; reference a private file in a public object, have an admin edit the object, and check the file's visibility.
- **False positives**: Deferred actions run with the recipient's or current trigger's permissions; re-attribution disables the automation until the new owner confirms; references are resolved with the referencing author's rights, not the saver's.
- **Fix**: Run deferred work with the least-privileged relevant identity (the recipient for deliveries); only the identity whose authority is used may edit inputs; disable automations on owner change and require explicit adoption; resolve references with their author's rights. Message consumers acting for a principal named in the message: WEB-73.
- **Source**: CWE-441, CWE-863; GHSA-ch8f-hhq9-7gv5 (Metabase); HackerOne 894569 (GitLab); HackerOne 763177 (Phabricator)
