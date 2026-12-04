# Card web/files: uploads, downloads, paths, archives and media processing

**Use when** code accepts an upload (multipart, base64 field, presigned or chunked upload), serves or downloads a stored file, builds a filesystem path or storage key from anything a user influences (names, ids, stored paths), extracts or creates zip/tar archives, runs an image, video, PDF or office converter on user files, writes temp files, or issues presigned/signed URLs.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Size and count are capped at the parser,** per file, number of files, fields and field size (`multer({ limits })`, `MAX_UPLOAD_SIZE`, `client_max_body_size`), on the upload route only; a per-user or per-tenant quota applies where storage is billed or shared. Every file in a multi-file field is validated, not just the first. (WEB-39, WEB-54)
2. **Type is decided by content against an allowlist.** Detect the type from magic bytes (`file-type`, `python-magic`, `finfo`), require it to be in the feature's list (e.g. `image/png`, `image/jpeg`, `application/pdf`) and to match the extension; the client's `Content-Type` and extension are never trusted alone. Denylists of extensions are not a control. (WEB-39)
3. **The server names the file.** The storage key is server-generated (`<tenant>/<random id>`); the original name is kept only as metadata, length-capped, and sent back through an RFC 6266 encoder (`filename*=UTF-8''…`, the `content-disposition` package). Reserve sidecar suffixes so an upload can never become another file's metadata. (WEB-39, WEB-103, WEB-65)
4. **Stored files cannot execute or render as the app.** Store outside the web root or in a private bucket; nothing in the upload directory is executed (no `.htaccess`/`web.config`/`.user.ini` effect, no PUT/WebDAV on static dirs). Serve with the stored detected type, `X-Content-Type-Options: nosniff` and `Content-Disposition: attachment`, or from a separate user-content domain; HTML, SVG and XML are never served inline from the app origin. (WEB-39, WEB-57)
5. **Validate before the file is reachable.** Write to a private temp location, validate (and scan where required), then move to storage; no write-then-delete in a served directory. Chunked or resumable uploads validate the declared length (non-negative, within quota) and complete only at `offset == length`. (WEB-39, WEB-97)
6. **Downloads go by record id with the access check** (see `web/access.md`): load the file row scoped to the caller's tenant/owner, then serve its server-generated key. A user-supplied name or path never selects the file. (WEB-38, WEB-02)
7. **When a user-influenced name must reach a path,** reject NUL, `/`, `\`, `..`, absolute paths and drive letters after decoding once; then resolve and confine: `path.resolve(base, name)` must start with `path.resolve(base) + path.sep` (Python `Path(base, n).resolve().is_relative_to(base)`, Go `os.OpenRoot`). Paths stored in the database (avatar path, export path) are confined again at the point of use, including in delete and cleanup code. (WEB-38)
8. **Links do not escape the root.** Where users can create files or directories inside the root (shared storage, extracted archives), refuse symlinks (`lstat`, `O_NOFOLLOW`) or resolve with `realpath` immediately before use and re-check the prefix; user paths are never glob patterns (escape with `glob.escape` or list with `readdir`). (WEB-103)
9. **Archives are extracted entry by entry under limits.** Each entry name gets requirement 7's check against the destination; symlink, hardlink and device entries are rejected; cap entry count, total uncompressed bytes (count bytes actually written, do not trust headers) and compression ratio. Python uses `tarfile.extractall(filter="data")` and still applies the limits. When creating archives from stored names, treat both `/` and `\` as separators, drop `..` and absolute names, and do not follow or store symlinks. (WEB-40)
10. **Media processing takes no options from the request.** Use named presets (`thumb`, `avatar`) chosen from an allowlist; set pixel and size limits (sharp `limitInputPixels`, Pillow `MAX_IMAGE_PIXELS` left at its default or lower); pin the decoder to the allowed formats rather than letting the tool sniff (ImageMagick `policy.xml` denying MVG, MSL, URL, PS, EPS, PDF, TEXT and `@` paths; no `next.config` `dangerouslyAllowSVG`); ffmpeg is not given playlists, `concat:` or other protocols from uploads; Ghostscript runs with `-dSAFER`; HTML-to-PDF renderers have network and `file://` blocked. Run converters in a worker with a timeout, without network and with a private temp dir. (WEB-128, WEB-96)
11. **Public images lose their metadata.** Strip EXIF/GPS before serving user images publicly. (WEB-39)
12. **Temp files are private and unique.** Create with `mkstemp` / `NamedTemporaryFile` / `os.CreateTemp` / `Files.createTempFile` (mode 0600), never a predictable `/tmp/<user>.pdf` name; files holding secrets are written 0600; remove temp files in `finally`. Cleanup on failure deletes only what this request created. (WEB-126, WEB-97)
13. **Presigned and signed URLs are scoped by the server.** The object key comes from a record the caller owns, never from the request; download URLs expire in minutes; upload URLs fix the key, content type and a `content-length-range`; buckets block public access. Signed app routes include the file id and expiry in the signature and the serving handler checks ownership again. (WEB-57, PHP-18)

## Template
```text
upload(req):
  actor = req.principal
  f     = multipart(req, maxFileSize = 5 MB, maxFiles = 1, maxFields = 10)    # 1
  tmp   = privateTempFile(mode 0600)                                         # 12
  write f to tmp
  type  = sniffMagicBytes(tmp)
  require type in {"image/png","image/jpeg"} and extOf(f.name) matches type  # 2
  key   = actor.tenant_id + "/" + randomId()                                 # 3
  storage.put(key, tmp, contentType = type, private = true)                  # 4 5
  Files.insert(id, tenant = actor.tenant_id, owner = actor.id, key, type, displayName = cap(f.name, 200))
  finally delete tmp

download(req):
  file = Files.scopedTo(req.principal).find(req.params.id)                   # 6
  if not file: return 404
  headers: Content-Type = file.type, X-Content-Type-Options = nosniff,
           Content-Disposition = attachment; filename*=UTF-8''<encoded displayName>   # 4
  stream storage.get(file.key)
```

## Wrong vs right
```ts
// Wrong: user picks the path (../../.env), type from the extension, inline on the app origin
res.sendFile(path.join(UPLOAD_DIR, String(req.query.name)));

// Right: record looked up in the caller's scope, server-generated key, confined, served as attachment
const file = await db.file.findFirst({ where: { id: req.params.id, tenantId: actor.tenantId } });
if (!file) return res.status(404).end();
const root = path.resolve(UPLOAD_DIR);
const full = path.resolve(root, file.storageKey);
if (!full.startsWith(root + path.sep)) return res.status(404).end();
res.set("X-Content-Type-Options", "nosniff");
res.attachment(file.displayName).type(file.mimeType);   // attachment() would guess the type from the name
res.sendFile(full);
```

## Negative tests to write
- Upload `x.php`, `x.phtml`, `.htaccess`, `x.svg` with `<script>`, `x.html`, and a PNG renamed to `.pdf` → rejected; a PHP/HTML polyglot with a GIF header → rejected or never served inline.
- Upload one byte over the size cap → 413; two files where only the second is bad → rejected.
- Download with tenant B's credentials and tenant A's file id → 404; `?name=../../.env`, `..%2f..%2f.env`, `/etc/passwd`, `a%00.png` → 404.
- A served user file responds with `Content-Disposition: attachment` and `nosniff`, never `text/html` inline.
- Archive with `../../evil.txt`, `/abs.txt`, `..\\evil.txt`, a symlink entry, 10 001 entries, or a 1 KB → 1 GB entry → rejected, and nothing is written outside the destination.
- A stored path set to `../config` followed by "remove avatar" → nothing outside the upload root is deleted.
- An image over the pixel limit, or a transform option from the request (`?loader=…`, `?resize=…` outside the presets) → rejected.
- A presigned URL requested for another user's key → 403/404; a presigned download used after its expiry → rejected.

Framework specifics (multer and NestJS file pipes, Django/FastAPI `UploadFile`, Spring `MultipartFile`, Go `http.MaxBytesReader` and `os.Root`, Laravel `Storage`): your `fw-*` file, section "files".
