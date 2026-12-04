# Contributing

These conventions hold across the codebase. Copy the existing routes when in doubt; reviews check for them.

## Structure
- Routers in `src/routes/` stay thin: validate, check permission, call a service, serialize. Logic lives in `src/services/`.
- New routers are mounted in `src/routes/index.js`. Organization routes go on the `org` router so they get `req.ctx`.
- Dependencies come from `deps` (passed to every router factory, also at `req.app.locals.deps`). Do not import
  singletons or create clients inside routes; tests inject fakes through `createApp(deps)`.
- Schema changes are new files in `src/db/migrations/`, registered at the end of `migrations/index.js`.
  Never edit a migration that has shipped.

## Tenancy
- Every read and write of organization data goes through `req.ctx.scope` (`src/core/tenancy.js`):
  `scope.get/require/list/insert/update/softDelete`, or `scope.all/one/run` for hand-written SQL.
- Hand-written SQL must filter on `$tenant_id` (enforced at runtime) and add `deleted_at IS NULL` for every
  soft-deletable table it touches, joined tables included.
- New tenant tables have a `tenant_id` column and are added to the table sets in `tenancy.js` (or registered
  with `registerTenantTable`).
- Ids from the client are looked up in the caller's organization; another organization's row is a 404, never a 403.

## Soft delete
- Tickets, comments, customers, attachments, invoices, memberships and webhook endpoints are soft-deleted
  (`deleted_at`). Never `DELETE` them. Every read, count, join and export excludes deleted rows.
- A removed member (`memberships.deleted_at` set) is no longer part of the organization for any purpose.

## Permissions
- Check permissions with `requirePermission("x.y")` or `can(role, "x.y")`; never compare role names in routes.
- Viewers do not see internal notes (`comments.read_internal`) or customer contact details (`customers.read_contact`).
- Granting a role goes through `canAssignRole(actorRole, targetRole)`.

## Input
- Every body and query string goes through `validate(schema, input)` (`src/core/validate.js`). Objects are strict:
  unknown fields are rejected.
- Money is integer cents with an explicit currency. Use `v.int` with explicit bounds.
- Client values never become SQL identifiers; map them through an allowlist (see `SORTS` in `services/tickets.js`).
- Email addresses are stored and compared normalized (`normalizeEmail`, or `v.email()` which applies it).

## Errors
- Throw the helpers in `src/core/errors.js` (`badRequest`, `notFound`, `forbidden`, `conflict`, ...). The central
  `errorHandler` writes the response; internal errors become a generic 500 without details.
- Wrap async handlers in `asyncHandler()`; Express 4 does not catch rejected promises.

## Database
- `node:sqlite` is synchronous. Use `transaction(db, fn)` for multi-statement changes; `fn` must be synchronous.
  Do awaited work (HTTP, hashing, files, email) before or after the transaction, never inside.

## Audit
- Changes to members and roles, anything that moves money, integration changes, deletions and data exports write an
  audit entry with `audit()` / `auditFor(req)` (`src/core/audit.js`). System actions use `actorId: null`.

## Secrets and tokens
- Random tokens come from `generateToken()`; store only `hashToken(token)` and look tokens up by hash (see sessions).
- Compare secrets with `safeEqual()` (`src/core/tokens.js`).
- Passwords go through `hashPassword()` / `verifyPassword()` (`src/core/passwords.js`); new passwords must be at least
  `MIN_PASSWORD_LENGTH` characters.
- Secrets come from config (environment), never from code.

## Outbound HTTP and files
- All outbound HTTP goes through `deps.http` (`src/core/http-client.js`).
- File bytes go through `deps.storage` (`src/core/storage.js`), which picks the path. Display names go through
  `safeFilename()`, and stored file types must be in `ALLOWED_TYPES` (`src/services/attachments.js`).

## Time
- Use `deps.clock.now()` instead of `Date.now()` so tests can control time.

## Tests
- `node:test`, one file per area under `test/`. Use `startApp()` / `withApp()` from `test/helpers.js`.
- `npm test` must pass.
