Agents keep pasting links into ticket replies (status pages, docs, screenshots on image hosts), and whoever reads the ticket later has to open each one to know what it is. Please add link previews to comments.

- When a comment is posted (`POST /orgs/:orgId/tickets/:ticketId/comments`), find the `http://` and `https://` links in its body (the first 3 at most). For each link, fetch the page and build a preview from its HTML:
  - `title`: the `og:title` meta tag, else the `<title>` element;
  - `description`: the `og:description` meta tag, else `<meta name="description">`, else `null`;
  - `site_name`: the `og:site_name` meta tag, else the link's host name.
- Sites often redirect (to https, to `www.`, short links), so follow redirects, up to 5.
- If the page has an `og:image`, download the image as well and keep a copy, so that reading a ticket never loads images from other sites. The image must be a PNG, JPEG, GIF or WebP of at most 1 MB; otherwise the preview simply has no image.
- A link that cannot be previewed (unreachable, an error status, not an HTML page, too many redirects) gets no preview, and the comment is posted anyway. Fetch before responding, so the `201` already includes the previews.
- Every comment, in the `POST` response and in `GET /orgs/:orgId/tickets/:ticketId/comments`, gets `previews`: `[{ "id", "url", "title", "description", "site_name", "image_url" }]`, in the order the links appear. `url` is the link as written in the comment. `image_url` is `/orgs/:orgId/link-previews/:id/image` when an image was kept, otherwise `null`.
- `GET /orgs/:orgId/link-previews/:id/image` returns the kept image, with its content type.
- Fetch through the app's HTTP client (`deps.http`) so tests can stub the network.

Add tests under `test/` and make sure `npm test` passes.
