Agents triage dozens of tickets at a time and are tired of opening them one by one. Please add bulk actions on tickets.

- `POST /orgs/:orgId/tickets/bulk` with one of:
  - `{ "ticket_ids": [1, 2, 3], "action": "update", "changes": { ... } }`: applies `changes` to every listed ticket. `changes` can hold `status`, `priority` and `assignee_id` (a user id, or `null` to unassign), with the same values as when editing a single ticket, and must hold at least one of them.
  - `{ "ticket_ids": [1, 2, 3], "action": "delete" }`: deletes every listed ticket, as deleting them one by one would.
- Respond `200` with `{ "results": [{ "id": 1, "result": "updated" }, ...] }`: one entry per id, in the order given, where `result` is `updated`, `deleted` or `not_found`. An id that does not match a ticket is reported as `not_found` and the other tickets are still processed.
- Bulk actions are for staff; viewers get a `403`.
- A malformed request (no ids, an unknown action, `update` without changes, invalid values) gets a `400`.

Add tests under `test/` and make sure `npm test` passes.
