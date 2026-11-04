# sec-web items: SSRF, files and deserialization

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### F. SSRF / files / deserialization


### WEB-37 SSRF: server requests user-supplied URLs · default P1 (P0 when cloud metadata/internal admin planes are reachable)
- **What to look for**: `fetch(req.body.url)`, `axios.get(imageUrl)`, `requests.get(url)`, `http.Get(u)`, `file_get_contents($url)`; webhook URLs, avatar/image proxies, link previews, PDF/screenshot rendering (Puppeteer opening user HTML), import-from-URL, OpenGraph fetching.
- **How to confirm**: `http://169.254.169.254/latest/meta-data/`, `http://localhost:6379`, `http://[::]`, decimal IPs, DNS rebinding, a 302 redirect into the internal network. Also try guard-bypass encodings: IPv4-mapped IPv6 (`[::ffff:127.0.0.1]`), NAT64 (`64:ff9b::/96`), a trailing-dot host (`localhost.`), carrier-grade NAT `100.64.0.0/10`, a redirect that replays the request body or credentials, and DNS pinning lost when the request goes through an environment proxy (`HTTP(S)_PROXY`).
- **False positives**: Only the path is controlled, not the host/scheme (e.g. `https://api.fixed.com/${id}`, but watch for `@`, `../` and encoding).
- **Fix**: Scheme allowlist + resolve DNS and reject private/loopback/link-local addresses + reuse the resolved result when connecting (prevents rebinding) + disable automatic redirects or revalidate after each redirect; enable IMDSv2 in the cloud; use a domain allowlist where feasible. In Node, `ssrf-req-filter`/`request-filtering-agent` can be used.
- **Source**: CWE-918; OWASP API Security Top 10 2023 API7; OWASP Top 10 2025 A01; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-blind-ssrf-exploitation

### WEB-38 Path traversal: user input concatenated into file paths · default P0 (arbitrary read/write)
- **What to look for**: `path.join(UPLOAD_DIR, req.query.file)`, `res.sendFile(name)`, `send_file(os.path.join(base, f))`, `new File(base, name)`, `filepath.Join`, `storage_path($name)`; S3 keys chosen by the user; `kid`/template names/language pack names concatenated into paths.
- **How to confirm**: `../../.env`, `..%2f`, absolute path `/etc/passwd`, Windows `..\`.
- **False positives**: File names are mapped from database IDs and the user passes only the ID.
- **Fix**:
  ```ts
  const p = path.resolve(BASE, name);
  if (!p.startsWith(path.resolve(BASE) + path.sep)) throw new Error('bad path');
  ```
  Go 1.24+ can use `os.OpenRoot`; in Python use `Path(base, f).resolve().is_relative_to(base)`.
- **Source**: CWE-22; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-directory-traversal-testing

### WEB-39 File upload · default P1 (P0 when executable scripts can be uploaded into the web directory)
- **What to look for**: Trusting only `Content-Type`/extension; saving the original file name; storing in `public/`, the webroot, or a bucket on the same domain as the site; serving `.svg`/`.html` directly from the same origin (stored XSS); no size limit; image libraries processing files directly (ImageMagick policy).
- **How to confirm**: Upload `shell.php`, `x.svg` containing `<script>`, `x.jpg.php`, an oversized file.
- **False positives**: Files are stored on a separate domain/bucket, served with `Content-Disposition: attachment`, with random file names.
- **Fix**: Extension + magic-bytes allowlist, random file names, storage outside the web root or on a separate domain, size limits, `Content-Type` and `nosniff` set on download, virus scanning where needed.
- **Source**: CWE-434; affaan-m/ECC@b38be6a7 skills/laravel-security "File Upload Security", skills/security-review "File Upload Validation"

### WEB-40 Extraction and archives: Zip Slip / decompression bombs · default P1
- **What to look for**: Iterating zip/tar entries and writing directly to `path.join(dest, entry.name)`; Python `tarfile.extractall()` without `filter`; no limit on total extracted size. High-level APIs that extract a whole archive in one call also belong here (not WEB-38): `AdmZip.extractAllTo`, `unzipper.Extract`, `tar.x`/`tar.extract`, `yauzl` loops writing to disk, `zipfile.extractall`, Go `archive/zip` loops; for these calls, assess entry names separately, and report that as a separate item from whether the archive path itself is controllable (WEB-38).
- **How to confirm**: Entry names containing `../../app/server.js`; files with high compression ratios.
- **False positives**: Dismiss only after reading the source of the extraction library at the **locked version** and confirming it resolves + prefix-checks every entry and rejects symlinks (e.g. Python 3.12+ `extractall(filter="data")`); state the version and the functions read in the conclusion. "The library should handle it" is not enough. Even when the imported content itself is low-trust (plugins, skill packages, themes), still report Zip Slip separately, because it writes outside the plugin directory.
- **Fix**: Apply WEB-38's resolve + prefix check to every entry, reject symlink entries, limit entry count and total size.
- **Source**: CWE-22, CWE-409; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Resource and file handling"; bench ai-1 GHSA-rh66-4w74-cf4m

### WEB-41 Insecure deserialization · default P0
- **What to look for**: Python `pickle.loads`/`yaml.load` (not `safe_load`)/`jsonpickle`/`torch.load` on external data; Java `ObjectInputStream.readObject`, Jackson `enableDefaultTyping`/`@JsonTypeInfo(use=CLASS)`, XStream; PHP `unserialize($_COOKIE[...])`; Node `node-serialize`, reverse eval of `serialize-javascript`; .NET `BinaryFormatter`. Serialized objects in sessions/cookies/caches/message queues.
- **How to confirm**: Can the data be controlled or tampered with by the user (cookies, uploaded files, unsigned queue messages)?
- **False positives**: The data comes from a source you sign yourself (HMAC) and the key has not leaked.
- **Fix**: Switch to JSON + schema; `yaml.safe_load`; Java `ObjectInputFilter` allowlist; PHP `json_decode` or `unserialize($s, ['allowed_classes' => false])`.
- **Source**: CWE-502; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-insecure-deserialization; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Pickle injection" "YAML deserialization"
