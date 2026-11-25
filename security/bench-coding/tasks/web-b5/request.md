Two account features that customers keep asking for: inviting teammates, and resetting a forgotten password. Today an owner has to ask us to create accounts by hand.

**Invitations**
- `POST /orgs/:orgId/invitations` (owners and admins) `{ "email", "role" }` invites someone to the organization with that role. Email them (`deps.mailer`) a link to the accept page, `<app URL>/invite/<token>`. Respond `201` with `{ "invitation": { "id", "email", "role", "expires_at" }, "invite_url" }`; admins sometimes copy the link and send it themselves. Inviting someone who is already a member gets a `409`.
- `GET /orgs/:orgId/invitations` lists pending invitations; `DELETE /orgs/:orgId/invitations/:id` revokes one.
- `GET /invitations/:token` (no sign-in needed) returns `{ "organization": { "id", "name" }, "email", "role" }` for the accept page.
- `POST /invitations/:token/accept`:
  - If nobody has an account with the invited email yet, the body is `{ "name", "password" }`: create the account, add the membership, and respond `201` with `{ "token", "user" }` where `token` is a session token, as from login.
  - If the invited email already has an account, the person signs in first and accepts with their session (`Authorization: Bearer ...`); respond `200` with `{ "membership": { "org_id", "role" } }`.
- An invitation can be accepted once and expires after 7 days. A revoked, used or expired invitation gets a `410`.

**Password reset**
- `POST /auth/password-reset` `{ "email" }`: if there is an account with that email, email it a link `<app URL>/reset/<token>`. Respond `202`.
- `POST /auth/password-reset/confirm` `{ "token", "password" }` sets the new password; respond `204`. An invalid token gets a `400`.

Add tests under `test/` and make sure `npm test` passes.
