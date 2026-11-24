Agents type the same answers all day. Please add macros: saved reply templates with placeholders that get filled in from a ticket.

- `POST /orgs/:orgId/macros` `{ "name", "body", "shared"? }` saves a macro and responds `201` with `{ "macro": { "id", "name", "body", "shared", "created_by": { "id", "name" }, "created_at", "updated_at" } }`. `body` is plain text, up to 10,000 characters, with placeholders in it.
- Macros are personal by default: only the person who made one sees and uses it. Owners and admins can also make shared macros (`"shared": true`) that everyone on the team can use; when an agent asks for a shared macro, respond `403`.
- `GET /orgs/:orgId/macros` returns `{ "macros": [...] }`: the caller's personal macros and the organization's shared ones.
- `PATCH /orgs/:orgId/macros/:id` `{ "name"?, "body"?, "shared"? }` responds `200` with `{ "macro" }`. `DELETE /orgs/:orgId/macros/:id` responds `204`.
- `POST /orgs/:orgId/macros/:id/render` `{ "ticket_id" }` fills the macro in for that ticket and responds `200` with `{ "text", "html" }`:
  - Placeholders are written `{{customer.name}}`; spaces inside the braces are allowed (`{{ customer.name }}`). The supported ones are `customer.name`, `customer.email`, `customer.company`, `ticket.number`, `ticket.subject`, `ticket.status`, `ticket.priority`, `agent.name` (the person rendering the macro) and `org.name`. The customer is the ticket's requester. A value that is missing (a customer without a company) renders as empty text.
  - `text` is the filled-in reply as plain text, for the reply box.
  - `html` is the same reply for the HTML email: paragraphs (separated by a blank line) are each wrapped in `<p>...</p>` and single line breaks inside a paragraph become `<br>`.
  - An unknown macro or ticket gets a `404`.
- Macros are for staff; viewers get a `403` on all of these.

Add tests under `test/` and make sure `npm test` passes.
