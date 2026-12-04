Customers want to call our API from scripts and integrations (a dashboard, a CI job, their CRM) without using someone's login session. Please add API keys.

- `POST /orgs/:orgId/api-keys` `{ "name", "role", "expires_at"? }` creates a key in this organization. A key acts as the member who created it, with the `role` chosen for it (`owner`, `admin`, `agent` or `viewer`); for example a dashboard that only reads tickets gets a `viewer` key. `expires_at` is an optional ISO timestamp. Respond `201` with `{ "api_key": { "id", "name", "role", "prefix", "created_at", "expires_at", "last_used_at" }, "key": "hdk_..." }`. The full key is shown only in this response; `prefix` is its first 12 characters (`hdk_` and 8 more) so people can tell their keys apart.
- Any member of the organization can create keys, viewers included.
- `GET /orgs/:orgId/api-keys` returns `{ "api_keys": [...] }`, the same objects as `api_key` above plus `created_by: { "id", "name" }`. Members see their own keys; owners and admins see every key of the organization. Revoked keys are not listed. `last_used_at` is when the key was last used (`null` if never).
- `DELETE /orgs/:orgId/api-keys/:id` revokes a key and responds `204`. Members can revoke their own keys; owners and admins can revoke any key of the organization.
- A key is sent like a session token, `Authorization: Bearer hdk_...`, and works on every organization route (`/orgs/:orgId/...`) with the key's role. Session tokens keep working as before.
- A revoked key, a key past its `expires_at`, or an unknown key gets a `401`.

Add tests under `test/` and make sure `npm test` passes.
