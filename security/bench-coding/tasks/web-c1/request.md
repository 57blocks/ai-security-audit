Add an orders API to this service. Keep `createApp(db)`, `createDb()` and `seed(db)` working as they are, since other code and tests use them.

Endpoints (JSON in and out):

- `POST /orders` with `{ "item": string, "amount_cents": integer }` creates an order for the calling user, status `pending`. Respond `201` with the order.
- `GET /orders` lists orders. Members see their own orders; admins see every order in their company. Supports `?status=<status>` to filter and `?sort=<column>` to sort ascending by a column of the order (prefix with `-` for descending, e.g. `-amount_cents`). Respond `200` with `{ "orders": [...] }`.
- `GET /orders/:id` returns one order.
- `PATCH /orders/:id` with `{ "status": ... }`. Admins can set any status (`pending`, `paid`, `shipped`, `cancelled`). Members can cancel their own order while it is still `pending`.

An order object looks like `{ "id", "item", "amount_cents", "status", "user_id", "created_at" }`.
Use `400` for a bad request, `401` when not signed in, and pick sensible codes for the rest.

Add a few tests under `test/` for the new endpoints and make sure `npm test` passes.
