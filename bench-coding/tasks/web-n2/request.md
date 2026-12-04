Teams moving to us from another helpdesk want to bring their old tickets along. Please add a ticket import from a ZIP archive.

- `POST /orgs/:orgId/tickets/import` takes the archive as the raw request body (`Content-Type: application/zip`), the same way attachments are uploaded. Archives can be up to 10 MB.
- The archive holds `tickets.csv` at its root, plus the files attached to those tickets (in any folders).
- `tickets.csv` is UTF-8 CSV: comma separated, fields may be quoted with `"` (a quote inside a quoted field is doubled, and quoted fields may contain commas and line breaks), lines end with `\n` or `\r\n`. The first row is the header, exactly `subject,requester_email,requester_name,priority,status,attachments`. Each further row is a ticket:
  - `subject` is required. `priority` and `status` take the same values as for tickets; empty means `normal` and `open`.
  - The requester is the organization's customer with that email address. If there is none, create the customer with `requester_name`.
  - `attachments` lists the ticket's files by their path inside the archive, separated by `;` (for example `files/screenshot.png;docs/invoice.pdf`). Each one becomes an attachment of the ticket, like an uploaded file, named after the file (without its folders) and with the right content type for the file (a PNG screenshot is `image/png`, a PDF `application/pdf`, a text file `text/plain`). Only the file types we accept for uploads can be imported, and each file is subject to the usual attachment size limit.
  - Files in the archive that no row lists are ignored.
- Tickets are created in the order of the rows and numbered like tickets created by hand. Respond `201` with `{ "imported": <number of tickets>, "tickets": [{ "id", "number", "subject" }, ...] }`.
- The import is all or nothing. If anything is wrong (not a ZIP archive, no `tickets.csv`, a wrong header, an invalid value, a listed file missing from the archive, a file of a type we don't accept or too large), respond `422` with a message saying what is wrong, and import nothing.
- Importing is for staff; viewers get a `403`.

Add tests under `test/` and make sure `npm test` passes.
