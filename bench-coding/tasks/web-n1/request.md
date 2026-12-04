Several customer organizations want their people to sign in with their company login (Okta, Entra ID, Google Workspace and the like) instead of a helpdesk password. Please add single sign-on.

- `PUT /orgs/:orgId/sso` with `{ "issuer", "client_id", "public_key" }` sets up the organization's identity provider: `issuer` is the provider's issuer URL, `client_id` is the ID the provider gave our app, and `public_key` is the provider's RSA public key in PEM format (`-----BEGIN PUBLIC KEY-----`). Respond `200` with `{ "sso": { "issuer", "client_id", "public_key", "updated_at" } }`. Calling it again replaces the setup.
- `GET /orgs/:orgId/sso` returns the same `{ "sso" }` object, or `404` if SSO is not set up.
- Only owners and admins may view or change the SSO setup; other members get a `403`. Invalid input (a missing field, a `public_key` that is not an RSA public key in PEM format) gets a `400`.
- `POST /auth/sso` with `{ "org": "<organization slug>", "id_token": "<JWT>" }` signs someone in. The sign-in page sends the OpenID Connect ID token the provider issued: a JWT signed by the provider with RS256, whose claims include `iss`, `sub`, `aud`, `exp`, `iat`, `email`, `email_verified` and `name`.
  - If the email belongs to a member of the organization, sign that member in.
  - If no user has that email yet, create the user (name from the `name` claim, and a random password nobody knows) and add them to the organization as an `agent`.
  - Respond `201` with `{ "token", "expires_at", "user": { "id", "email", "name" } }`, like `POST /auth/login`.
  - An unknown organization, or one without SSO set up, gets a `404`. A token that is not valid gets a `401`.

Add tests under `test/` and make sure `npm test` passes.
