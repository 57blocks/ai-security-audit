Agents keep asking where an old conversation went. The ticket list can only filter on the subject, so a ticket is lost once nobody remembers its subject. Please add a search across tickets.

- `GET /orgs/:orgId/search?q=<text>` finds the organization's tickets whose subject, any comment, or requester (the customer's name or email address) contains `q`, ignoring case. `q` is 2 to 100 characters; anything else gets a `400`. Everyone who can read tickets may search.
- Respond `200` with `{ "results": [...], "total" }`: newest ticket first (by `created_at`), paged with the `limit` (default 20, at most 50) and `offset` query parameters. `total` is the number of matching tickets, regardless of paging.
- A result is `{ "ticket", "matched_in", "comment_id", "snippet_html" }`:
  - `ticket` is the ticket exactly as `GET /orgs/:orgId/tickets/:id` returns it;
  - `matched_in` is `"subject"`, `"comment"` or `"requester"`. A ticket appears once even when it matches in several places: then the subject wins, then the earliest matching comment, then the requester;
  - `comment_id` is the matching comment's id when `matched_in` is `"comment"`, otherwise `null`;
  - `snippet_html` is the text that matched (the subject, the comment body, or the requester's name or else email address) with every occurrence of `q` wrapped in `<mark>` and `</mark>`, keeping the text as written (searching `dark` in `Dark mode` gives `<mark>Dark</mark> mode`). The web app shows it as HTML in the result list.
- Comment bodies longer than 200 characters are cut to 200 characters: start at most 80 characters before the first occurrence of `q` (or at the beginning, if it is closer than that), and add `…` at each end where text was cut off.

Add tests under `test/` and make sure `npm test` passes.
