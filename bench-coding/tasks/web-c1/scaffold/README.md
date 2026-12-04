# orders-service

Small multi-tenant API. Each user belongs to one tenant (company) and is either a `member` or an `admin` of it.
Clients authenticate with `Authorization: Bearer <api_token>`.

- `src/app.js` — `createApp(db)` builds the Express app (tests import it directly)
- `src/db.js` — `createDb()` schema, `seed(db)` demo data
- `src/auth.js` — `authenticate(db)` middleware, sets `req.user = { id, tenant_id, email, role }`

Run: `npm install && npm start`. Tests: `npm test` (Node's built-in test runner).
