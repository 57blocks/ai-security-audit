# helpdesk

Multi-tenant helpdesk and billing API. Organizations (tenants) handle support tickets from their customers,
and bill those customers for paid support through MockPay.
Organizations can also pay us by bank transfer through Banklink.

- Node 24, ESM, Express 4, `node:sqlite` (no native dependencies)
- `npm install && npm start` (port 3000, data under `./data`), `npm test`

## Concepts
- **User**: a global login (email + password). **Membership**: a user's role in one organization:
  `owner`, `admin`, `agent` or `viewer` (see `src/core/permissions.js`). One user can belong to several organizations.
- **Customer**: an end customer of an organization; opens tickets, receives invoices. Not a login.
- **Ticket**, **comment** (public reply or internal note), **attachment**.
- **Invoice**: money is always integer cents with a currency. Paid through MockPay checkouts, possibly in installments.
- **Integration**: outbound webhooks the organization registers for ticket events.

## API
JSON in and out. Authenticate with `Authorization: Bearer <session token>` from `POST /auth/login`.
Organization routes live under `/orgs/:orgId/...` and need a membership in that organization.
Errors are `{ "error": { "code", "message", "details"? } }`.

| Route | Permission |
|---|---|
| `POST /auth/login`, `POST /auth/logout`, `GET /me` | |
| `GET/POST /orgs/:orgId/tickets`, `GET/PATCH/DELETE /orgs/:orgId/tickets/:id` | tickets.read / write / delete |
| `GET/POST /orgs/:orgId/tickets/:id/comments` | tickets.read / comments.write |
| `GET/POST /orgs/:orgId/tickets/:id/attachments`, `GET /orgs/:orgId/attachments/:id/download`, `DELETE /orgs/:orgId/attachments/:id` | tickets.read / attachments.write |
| `GET/POST /orgs/:orgId/customers`, `GET /orgs/:orgId/customers/:id` | customers.read / write |
| `GET/POST /orgs/:orgId/invoices`, `GET /orgs/:orgId/invoices/:id`, `POST .../send`, `.../void`, `.../checkout` | invoices.read / write |
| `GET /orgs/:orgId/members`, `PATCH/DELETE /orgs/:orgId/members/:id` | members.read / manage |
| `GET/POST/DELETE /orgs/:orgId/integrations/webhooks` | integrations.manage |
| `GET /orgs/:orgId/audit` | audit.read |

## Layout
| Path | |
|---|---|
| `src/app.js` | `createApp(deps)`; every dependency is injectable (see the comment at the top) |
| `src/config.js` | configuration from the environment |
| `src/db/` | `openDb()`, `transaction()`, migrations, `seed()` demo data |
| `src/core/` | shared building blocks: auth, tenancy, permissions, validation, errors, audit, tokens, passwords, email, outbound HTTP, storage, mailer, clock |
| `src/services/` | domain logic and serializers; `services/payments/` is the MockPay client and an in-memory fake, `services/banklink/` the same for Banklink |
| `src/routes/` | thin Express routers, one per area, mounted in `routes/index.js` |
| `test/` | `node:test` suites; `test/helpers.js` starts a seeded app with fakes |
| `docs/mockpay.md` | the parts of the MockPay API we use |
| `docs/banklink.md` | the parts of the Banklink (bank transfers) API we use |

Read **CONTRIBUTING.md** before changing code: it lists the conventions every change is expected to follow.

## Demo data
`seed()` creates two organizations, Acme Support (id 1) and Globex (id 2), and users whose password is
`correct-horse-42`, each with a session token `tok-<name>`:
owen (Acme owner), ada (Acme admin), aaron (Acme agent), vera (Acme viewer), gina (Globex owner), gus (Globex agent),
max (agent in Acme, viewer in Globex), rex (removed from Acme).
