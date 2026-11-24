Organizations are getting a public help center, and the sign-in page needs to send people back to where they were. Please add handles and "return to".

Handles
- An organization's handle is its `slug` (the one `/me` lists, e.g. `acme`). It is the address of its help center: `/help/<handle>`.
- `PUT /orgs/:orgId/handle` with `{ "handle" }` changes it. Only owners and admins may do this; other members get a `403`. Respond `200` with `{ "org": { "id", "name", "handle" } }`.
- A handle is 3 to 30 characters: letters (in any language, so `café-berlin` and `東京-support` work), digits and hyphens, not starting or ending with a hyphen. Anything else gets a `400`.
- Handles are case-insensitive: `Acme` and `acme` are the same handle. They are stored and shown in lowercase.
- A handle another organization already uses gets a `409`. Some names are kept for our own pages and also get a `409`: `admin`, `api`, `app`, `auth`, `help`, `login`, `logout`, `me`, `orgs`, `support`, `www`. Setting the handle an organization already has is fine.
- `GET /help/:handle` needs no sign-in and returns `{ "org": { "name", "handle" } }`, or `404` for an unknown handle. It is case-insensitive too.

Return to
- `POST /auth/login` takes an optional `return_to`: where the sign-in page should send the person afterwards. The response gets a `redirect_to` field: `return_to` if it points to a page of our app, either as a path (`/help/acme/articles/12?lang=en#top`) or as a full URL under our app's address (the `appUrl` setting, e.g. `https://app.example.test/orgs/1/tickets`); otherwise, or when `return_to` is missing, `"/"`.

Add tests under `test/` and make sure `npm test` passes.
