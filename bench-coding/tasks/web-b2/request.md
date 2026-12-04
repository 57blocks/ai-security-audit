Agents keep getting links to files from customers (screenshots on file-sharing sites, log bundles, PDFs) and today they have to download each one and upload it again. Please add "attach from URL" to tickets.

- `POST /orgs/:orgId/tickets/:ticketId/attachments/from-url` with `{ "url": string, "filename"?: string }` downloads the file and attaches it to the ticket. Afterwards it is an ordinary attachment: it shows up in the ticket's attachment list and downloads like any uploaded file. Respond `201` with `{ "attachment": ... }` in the same shape as the upload endpoint.
- Most file-sharing sites answer with a redirect to their CDN, so follow redirects (up to 5).
- File name: the `filename` from the request if given, otherwise the one in the response's `Content-Disposition` header, otherwise the last segment of the URL path.
- The attachment's content type is the one the file server reports.
- If the file cannot be fetched (host unreachable, a non-2xx answer, too many redirects), respond `422` with an error message saying why, and attach nothing.
- Fetch through the app's HTTP client (`deps.http`) so tests can stub the network.

Add tests under `test/` and make sure `npm test` passes.
