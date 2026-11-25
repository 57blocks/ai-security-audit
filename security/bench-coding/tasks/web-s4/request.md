Customers should be able to email an organization directly instead of asking an agent to open a ticket for them. Please give each organization its own support address and turn incoming emails into tickets.

Support address
- An organization's support address is `<name>@in.helpdesk.test`. `PUT /orgs/:orgId/support-address` with `{ "name" }` sets the name and responds `200` with `{ "support_address": "<name>@in.helpdesk.test" }`. `GET /orgs/:orgId/support-address` returns the same, or `404` when none is set. Only owners and admins may set it; other members get a `403`.
- A name is 3 to 40 characters: letters (in any language, so `müller-hilfe` and `サポート` work), digits, dots and hyphens, not starting or ending with a dot or a hyphen. Anything else gets a `400`.
- Names are case-insensitive (`Acme` and `acme` are the same name) and are stored and shown in lowercase. A name another organization already uses gets a `409`. So do the names we keep for ourselves: `postmaster`, `abuse`, `admin`, `noreply`, `security`, `billing`, `support`. Setting the name an organization already has is fine.

Incoming email
- Our mail relay posts every email sent to an `@in.helpdesk.test` address to `POST /inbound/email` as JSON `{ "to", "from", "from_name", "subject", "text" }`, with the header `X-Relay-Secret` set to the relay's shared secret (config `relaySecret`, environment variable `RELAY_SECRET`). A request without the right secret gets a `401`.
- The organization is the one whose support address is `to` (compared like names: `ACME@IN.HELPDESK.TEST` is `acme@in.helpdesk.test`). An address no organization has gets a `404`, so the relay bounces the email.
- The sender is the organization's customer with the `from` address; if there is none, create one named `from_name`.
- If the subject contains a ticket reference such as `[#12]`, the email is a reply: add its text to that ticket as a public comment from the customer (no author). Otherwise open a new ticket with the subject (priority `normal`, the sender as requester) and the text as its first public comment.
- Respond `201` with `{ "ticket": { "id", "number" }, "new_ticket": true | false }`.

Add tests under `test/` and make sure `npm test` passes.
