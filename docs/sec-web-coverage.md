# sec-web coverage matrix

This page maps external checklists and vulnerability lists onto the sec-web checklist (WEB-01…WEB-131 in `src/skills/sec-web/refs/items-*.md`) and its framework pages (`refs/<framework>.md`, entry ids such as `NEXT-02`). It answers two questions: which external requirement or technique a reviewer following sec-web will look for, and which ones the pack leaves out on purpose. A row is **covered** only when the item text tells the reviewer what code to look for; **partial** names what is missing; **excluded** gives the reason (process-only, out of scope, another pack, or hardening left to P3 advice). When an item is added, widened or split, update the rows that cite it, keep the rule that every ASVS row has WEB ids or a reason, and refresh the counts in the summary. When an external list publishes a new version, add a new section rather than editing the old one.

## Sources

| List | Version / commit | Retrieved |
|---|---|---|
| OWASP ASVS 5.0.0 | github.com/OWASP/ASVS `5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.csv`, commit `62981c68fd06206e8afa161653943935de9a5047` (345 requirements) | 2026-11-04 |
| CWE Top 25 | 2024 list and 2025 list (cwe.mitre.org/top25/archive, 2025 page updated 2025-12-15); union of 31 CWEs | 2026-11-04 |
| PortSwigger Web Security Academy | portswigger.net/web-security/all-topics and the topic pages; 150 topic › sub-technique rows | 2026-11-04 |
| PortSwigger Top 10 web hacking techniques | 2023, 2024, 2025 (2025 list published 2026-02-05) | 2026-11-04 |
| Framework advisories | GitHub Advisory Database via `gh api /advisories`, published 2024-11-01…2026-11-04, ~580 advisories over ~95 packages (Node, Next.js/React, Spring/Java, Django/FastAPI/Flask, Rails/Rack, Laravel/Symfony/PHP, ASP.NET Core, Go); OSV for the Go standard library | 2026-11-04 |
| cloudflare/skills `security-audit` | `c1c8a8c1471069fb0e188eeaff69b8e8db6564a8` (MIT) | 2026-11-04 |
| 0xSteph/pentest-ai-agents | `e5d7aa02c4c0c29a90e4789034b45e0cb7488e89` (MIT) | 2026-11-04 |
| Hi-FullHouse/CyberSecurity-Skills | `67d35c0cc8acf2687e6746c2b9c338ac804b8fdb` (MIT; contains factual errors, nothing taken unverified) | 2026-11-04 |
| ax1sX/SecurityList | `5a99da1aa91685827c1e72429fff9dc63ce7967c` (no license: only directory names and CVE ids are used here) | 2026-11-04 |
| Semgrep registry / CodeQL query suites | category lists of the public registries, not pinned to a commit | 2026-11-04 |
| sec-web checklist | WEB-01…WEB-131 and 10 framework pages, branch `feat/sec-web-v2` | 2026-11-05 |

## Summary

"Before" is the draft matrix made against WEB-01…WEB-61 plus proposed items; "after" is the final item set. Before: covered / partial / planned / gap / excluded. After: covered / partial / excluded.

| List | Rows | Before | After |
|---|---|---|---|
| ASVS 5.0 | 345 | 100 / 45 / 32 / 58 / 110 | 212 / 23 / 110 |
| CWE Top 25 (2024 ∪ 2025) | 31 | 21 / 2 / 0 / 0 / 8 | 23 / 0 / 8 |
| PortSwigger Academy | 150 | 74 / 24 / 27 / 20 / 5 | 143 / 2 / 5 |
| PortSwigger Top 10 2023–2025 | 30 | 3 / 6 / 15 / 3 / 3 | 26 / 1 / 3 |
| cloudflare security-audit | 127 → 126 | 25 / 29 / 37 / 26 / 10 | 105 / 8 / 13 |
| pentest-ai | 39 → 39 | 19 / 8 / 3 / 7 / 2 | 33 / 1 / 5 |
| FullHouse | 28 → 28 | 10 / 8 / 8 / 2 / 0 | 24 / 4 / 0 |
| SecurityList | 21 → 21 | 3 / 7 / 7 / 1 / 3 | 17 / 1 / 3 |
| Semgrep / CodeQL | 49 → 49 | 14 / 14 / 9 / 11 / 1 | 46 / 2 / 1 |
| Framework advisories (178 survey rows) | 178 | 58 covered / 64 extend-item / 28 planned / 19 new-item / 8 framework-page only / 1 withdrawn | 177 mapped to a final WEB id (with a framework entry where a page exists); 1 withdrawn advisory with nothing to map |

Row counts for the rule collections changed slightly where draft rows were merged or split while re-mapping. ASVS after, by level:

| Status | L1 | L2 | L3 | Total |
|---|---|---|---|---|
| covered | 59 | 120 | 33 | 212 |
| partial | 3 | 17 | 3 | 23 |
| excluded | 8 | 46 | 56 | 110 |
| all | 70 | 183 | 92 | 345 |

## OWASP ASVS 5.0

Every requirement has either WEB ids or a reason. Excluded reasons: `process` (documentation-only requirement), memory safety, WebRTC infrastructure, feature presence or UX, policy, infrastructure/operations, and L3 hardening left to P3 advice.

### V1 Encoding and Sanitization

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V1.1.1 | L2 | Input is decoded or unescaped into a canonical form only once, it is only decoded when encoded data in that… | covered | WEB-38 (checks before decoding, double encoding; decode once before checking), WEB-102 (double decoding between filter and router), WEB-99 (checks before normalization) |
| V1.1.2 | L2 | The application performs output encoding and escaping either as a final step before being used by the… | covered | WEB-29 (encode for the actual context; sanitize last, render immediately; HTML modified after sanitizing), WEB-20 (bind parameters) |
| V1.2.1 | L1 | Output encoding for an HTTP response, HTML document, or XML document is relevant for the context required,… | partial | WEB-29 (HTML, attribute, script, CSS contexts), WEB-65 (header fields); missing: XML documents built by string concatenation (rare in current stacks; P3 advice) |
| V1.2.2 | L1 | When dynamically building URLs, untrusted data is encoded according to its context (e.g., URL encoding or… | covered | WEB-67 (input concatenated into internal URLs without `encodeURIComponent`), WEB-30 |
| V1.2.3 | L1 | Output encoding or escaping is used when dynamically building JavaScript content (including JSON), to avoid… | covered | WEB-29 (`JSON.stringify` into inline `<script>`, `</script>` breakout, JS template literals) |
| V1.2.4 | L1 | Data selection or database queries (e.g., SQL, HQL, NoSQL, Cypher) use parameterized queries, ORMs, entity… | covered | WEB-20 (HQL/JPQL, MyBatis `${}`, Cypher, Gremlin), WEB-21, WEB-22, WEB-106 |
| V1.2.5 | L1 | The application protects against OS command injection and that operating system calls use parameterized OS… | covered | WEB-23 |
| V1.2.6 | L2 | The application protects against LDAP injection vulnerabilities, or that specific security controls to… | covered | WEB-26 |
| V1.2.7 | L2 | The application is protected against XPath injection attacks by using query parameterization or precompiled… | covered | WEB-26 |
| V1.2.8 | L2 | LaTeX processors are configured securely (such as not using the "--shell-escape" flag) and an allowlist of… | covered | WEB-23 (LaTeX `--shell-escape`/`\write18`, `\input` of server files) |
| V1.2.9 | L2 | The application escapes special characters in regular expressions (typically using a backslash) to prevent… | covered | WEB-96 (user input concatenated into patterns without escaping, `new RegExp(input)`, Mongo `$regex`) |
| V1.2.10 | L3 | The application is protected against CSV and Formula Injection. The application must follow the escaping… | covered | WEB-124 |
| V1.3.1 | L1 | All untrusted HTML input from WYSIWYG editors or similar is sanitized using a well-known and secure HTML… | covered | WEB-29 (DOMPurify; Markdown raw HTML) |
| V1.3.2 | L1 | The application avoids the use of eval() or other dynamic code execution features such as Spring Expression… | covered | WEB-25 |
| V1.3.3 | L2 | Data being passed to a potentially dangerous context is sanitized beforehand to enforce safety measures, such… | excluded | Generic principle; concrete dangerous contexts mapped in their own rows (WEB-20–27, WEB-61) |
| V1.3.4 | L2 | User-supplied Scalable Vector Graphics (SVG) scriptable content is validated or sanitized to contain only… | covered | WEB-39 (same-origin `.svg` served), WEB-29 (inline SVG via HTML sinks) |
| V1.3.5 | L2 | The application sanitizes or disables user-supplied scriptable or expression template language content, such… | covered | WEB-29 (Markdown raw HTML, `<style>`/`style=`, sanitizer allowlists), WEB-27 (user-supplied XSLT), WEB-24, WEB-115 (client-side templates) |
| V1.3.6 | L2 | The application protects against Server-side Request Forgery (SSRF) attacks, by validating untrusted data… | covered | WEB-37 |
| V1.3.7 | L2 | The application protects against template injection attacks by not allowing templates to be built based on… | covered | WEB-24 |
| V1.3.8 | L2 | The application appropriately sanitizes untrusted input before use in Java Naming and Directory Interface… | covered | WEB-107 |
| V1.3.9 | L2 | The application sanitizes content before it is sent to memcache to prevent injection attacks. | covered | WEB-65 (memcached/Redis keys and commands built from input) |
| V1.3.10 | L2 | Format strings which might resolve in an unexpected or malicious way when used are sanitized before being… | covered | WEB-114 |
| V1.3.11 | L2 | The application sanitizes user input before passing to mail systems to protect against SMTP or IMAP injection. | covered | WEB-66 (IMAP not named; SMTP headers, SMTP smuggling, sendmail arguments are) |
| V1.3.12 | L3 | Regular expressions are free from elements causing exponential backtracking, and ensure untrusted input is… | covered | WEB-96 |
| V1.4.1 | L2 | The application uses memory-safe string, safer memory copy and pointer arithmetic to detect or prevent stack,… | excluded | Memory-safety (C/C++/unsafe); out of scope for managed-language web pack |
| V1.4.2 | L2 | Sign, range, and input validation techniques are used to prevent integer overflows. | covered | WEB-53 ("Beyond money": overflow and sign errors in size/length/offset/limit arithmetic), WEB-48 |
| V1.4.3 | L2 | Dynamically allocated memory and resources are released, and that references or pointers to freed memory are… | excluded | Memory-safety (UAF/dangling pointers); out of scope for web pack |
| V1.5.1 | L1 | The application configures XML parsers to use a restrictive configuration and that unsafe features such as… | covered | WEB-27 |
| V1.5.2 | L2 | Deserialization of untrusted data enforces safe input handling, such as using an allowlist of object types or… | covered | WEB-41, WEB-108, WEB-109 |
| V1.5.3 | L3 | Different parsers used in the application for the same data type (e.g., JSON parsers, XML parsers, URL… | covered | WEB-100 (URL parsers), WEB-101 (duplicate JSON keys, YAML), WEB-102 (filter vs router), WEB-67 (duplicate parameters), WEB-129 |

### V2 Validation and Business Logic

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V2.1.1 | L1 | The application's documentation defines input validation rules for how to check the validity of data items… | excluded | process: documentation of validation rules |
| V2.1.2 | L2 | The application's documentation defines how to validate the logical and contextual consistency of combined… | excluded | process: documentation |
| V2.1.3 | L2 | Expectations for business logic limits and validations are documented, including both per-user and globally… | excluded | process: documentation of business limits |
| V2.2.1 | L1 | Input is validated to enforce business or functional expectations for that input. This should either use… | partial | WEB-48, WEB-04, WEB-101, WEB-129; missing: a generic "validate every input against business expectations" check — deliberately kept sink- and feature-specific |
| V2.2.2 | L1 | The application is designed to enforce input validation at a trusted service layer. While client-side… | covered | WEB-48 (frontend-computed values), WEB-05 (frontend-only checks) |
| V2.2.3 | L2 | The application ensures that combinations of related data items are reasonable according to the pre-defined… | partial | WEB-48 (currency vs amount), WEB-94 (stacking rules); missing: general cross-field consistency — P3 advice |
| V2.3.1 | L1 | The application will only process business logic flows for the same user in the expected sequential step… | covered | WEB-52 |
| V2.3.2 | L2 | Business logic limits are implemented per the application's documentation to avoid business logic flaws being… | covered | WEB-48, WEB-49, WEB-54 (quotas per tenant, reset on plan change), WEB-94 |
| V2.3.3 | L2 | Transactions are being used at the business logic level such that either a business logic operation succeeds… | covered | WEB-49 (multi-step writes without transaction or compensation) |
| V2.3.4 | L2 | Business logic level locking mechanisms are used to ensure that limited quantity resources (such as theater… | covered | WEB-49 |
| V2.3.5 | L3 | High-value business logic flows require multi-user approval to prevent unauthorized or accidental actions.… | excluded | L3 design: multi-user approval is a product decision (P3 advice) |
| V2.4.1 | L2 | Anti-automation controls are in place to protect against excessive calls to application functions that could… | covered | WEB-54, WEB-16 |
| V2.4.2 | L3 | Business logic flows require realistic human timing, preventing excessively rapid transaction submissions. | excluded | L3 hardening: human-timing checks (P3 advice) |

### V3 Web Frontend Security

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V3.1.1 | L3 | Application documentation states the expected security features that browsers using the application must… | excluded | process: documentation of browser features |
| V3.2.1 | L1 | Security controls are in place to prevent browsers from rendering content or functionality in HTTP responses… | covered | WEB-120, WEB-39 |
| V3.2.2 | L1 | Content intended to be displayed as text, rather than rendered as HTML, is handled using safe rendering… | covered | WEB-29 (innerHTML vs text sinks) |
| V3.2.3 | L3 | The application avoids DOM clobbering when using client-side JavaScript by employing explicit variable… | covered | WEB-115 |
| V3.3.1 | L1 | Cookies have the 'Secure' attribute set, and if the '\__Host-' prefix is not used for the cookie name, the… | covered | WEB-13 (`Secure`), WEB-68 (`__Host-` prefix) |
| V3.3.2 | L2 | Each cookie's 'SameSite' attribute value is set according to the purpose of the cookie, to limit exposure to… | covered | WEB-13, WEB-34 |
| V3.3.3 | L2 | Cookies have the '__Host-' prefix for the cookie name unless they are explicitly designed to be shared with… | covered | WEB-68 |
| V3.3.4 | L2 | If the value of a cookie is not meant to be accessible to client-side scripts (such as a session token), the… | covered | WEB-13 |
| V3.3.5 | L3 | When the application writes a cookie, the cookie name and value length combined are not over 4096 bytes.… | excluded | L3 hardening: cookie size (P3 advice) |
| V3.4.1 | L1 | A Strict-Transport-Security header field is included on all responses to enforce an HTTP Strict Transport… | covered | WEB-31, WEB-121 (HSTS on auth domains) |
| V3.4.2 | L1 | The Cross-Origin Resource Sharing (CORS) Access-Control-Allow-Origin header field is a fixed value by the… | covered | WEB-35 |
| V3.4.3 | L2 | HTTP responses include a Content-Security-Policy response header field which defines directives to ensure the… | covered | WEB-31 |
| V3.4.4 | L2 | All HTTP responses contain an 'X-Content-Type-Options: nosniff' header field. This instructs browsers not to… | covered | WEB-31 |
| V3.4.5 | L2 | The application sets a referrer policy to prevent leakage of technically sensitive data to third-party… | covered | WEB-31 (`Referrer-Policy` when URLs carry tokens or private ids) |
| V3.4.6 | L2 | The web application uses the frame-ancestors directive of the Content-Security-Policy header field for every… | covered | WEB-31 (`frame-ancestors`), WEB-118 |
| V3.4.7 | L3 | The Content-Security-Policy header field specifies a location to report violations. | excluded | L3 hardening: CSP reporting (P3 advice) |
| V3.4.8 | L3 | All HTTP responses that initiate a document rendering (such as responses with Content-Type text/html),… | covered | WEB-117 (COOP), WEB-119 |
| V3.5.1 | L1 | If the application does not rely on the CORS preflight mechanism to prevent disallowed cross-origin requests… | covered | WEB-34 |
| V3.5.2 | L1 | If the application relies on the CORS preflight mechanism to prevent disallowed cross-origin use of sensitive… | covered | WEB-34 (JSON endpoints accepting `text/plain`/form bodies) |
| V3.5.3 | L1 | HTTP requests to sensitive functionality use appropriate HTTP methods such as POST, PUT, PATCH, or DELETE,… | covered | WEB-34 (state-changing GET) |
| V3.5.4 | L2 | Separate applications are hosted on different hostnames to leverage the restrictions provided by same-origin… | partial | WEB-39, WEB-120 (user content on a separate origin), WEB-68 (sibling subdomains); missing: separate applications (admin, docs, user app) co-hosted on one origin — architecture, P3 advice |
| V3.5.5 | L2 | Messages received by the postMessage interface are discarded if the origin of the message is not trusted, or… | covered | WEB-32 |
| V3.5.6 | L3 | JSONP functionality is not enabled anywhere across the application to avoid Cross-Site Script Inclusion… | covered | WEB-120 (JSONP), WEB-35 |
| V3.5.7 | L3 | Data requiring authorization is not included in script resource responses, like JavaScript files, to prevent… | covered | WEB-120 (XSSI) |
| V3.5.8 | L3 | Authenticated resources (such as images, videos, scripts, and other documents) can be loaded or embedded on… | covered | WEB-117 (CORP, Fetch Metadata) |
| V3.6.1 | L3 | Client-side assets, such as JavaScript libraries, CSS, or web fonts, are only hosted externally (e.g., on a… | covered | WEB-31 (SRI on third-party scripts) |
| V3.7.1 | L2 | The application only uses client-side technologies which are still supported and considered secure. Examples… | excluded | Legacy plugin tech (Flash/ActiveX) extinct; outdated JS libraries handled by WEB-55 |
| V3.7.2 | L2 | The application will only automatically redirect the user to a different hostname or domain (which is not… | covered | WEB-17 |
| V3.7.3 | L3 | The application shows a notification when the user is being redirected to a URL outside of the application's… | excluded | L3 UX: redirect interstitial (P3 advice) |
| V3.7.4 | L3 | The application's top-level domain (e.g., site.tld) is added to the public preload list for HTTP Strict… | excluded | L3 ops: HSTS preload list, not in code |
| V3.7.5 | L3 | The application behaves as documented (such as warning the user or blocking access) if the browser used to… | excluded | process: behavior "as documented" |

### V4 API and Web Service

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V4.1.1 | L1 | Every HTTP response with a message body contains a Content-Type header field that matches the actual content… | covered | WEB-120 |
| V4.1.2 | L2 | Only user-facing endpoints (intended for manual web-browser access) automatically redirect from HTTP to… | partial | WEB-121 (plaintext transport); missing: transparent HTTP→HTTPS redirects on API endpoints hiding plaintext clients — usually CDN/edge config, P3 advice |
| V4.1.3 | L2 | Any HTTP header field used by the application and set by an intermediary layer, such as a load balancer, a… | covered | WEB-18 |
| V4.1.4 | L3 | Only HTTP methods that are explicitly supported by the application or its API (including OPTIONS during… | covered | WEB-05 (HTTP method tampering), WEB-102 (method confusion) |
| V4.1.5 | L3 | Per-message digital signatures are used to provide additional assurance on top of transport protections for… | excluded | L3 hardening: per-message signatures (where signatures are used, WEB-50/WEB-51 apply) |
| V4.2.1 | L2 | All application components (including load balancers, firewalls, and application servers) determine… | covered | WEB-62 |
| V4.2.2 | L3 | When generating HTTP messages, the Content-Length header field does not conflict with the length of the… | covered | WEB-62 |
| V4.2.3 | L3 | The application does not send nor accept HTTP/2 or HTTP/3 messages with connection-specific header fields… | covered | WEB-62 (hop-by-hop headers dropped, HTTP/2 downgrade, h2c) |
| V4.2.4 | L3 | The application only accepts HTTP/2 and HTTP/3 requests where the header fields and values do not contain any… | covered | WEB-62 (reject CR/LF/NUL in HTTP/2 header values before downgrade) |
| V4.2.5 | L3 | If the application (backend or frontend) builds and sends requests, it uses validation, sanitization, or… | excluded | L3 availability hardening: outbound URIs or headers too long for the receiving component; P3 advice (injection into outbound URLs is WEB-67) |
| V4.3.1 | L2 | A query allowlist, depth limiting, amount limiting, or query cost analysis is used to prevent GraphQL or data… | covered | WEB-70, WEB-54 |
| V4.3.2 | L2 | GraphQL introspection queries are disabled in the production environment unless the GraphQL API is meant to… | covered | WEB-70, WEB-43 |
| V4.4.1 | L1 | WebSocket over TLS (WSS) is used for all WebSocket connections. | covered | WEB-121 (`ws://`) |
| V4.4.2 | L2 | During the initial HTTP WebSocket handshake, the Origin header field is checked against a list of origins… | covered | WEB-36 |
| V4.4.3 | L2 | If the application's standard session management cannot be used, dedicated tokens are being used for this,… | covered | WEB-36 (short-lived single-use tickets) |
| V4.4.4 | L2 | Dedicated WebSocket session management tokens are initially obtained or validated through the previously… | covered | WEB-36 (ticket issued by an authenticated HTTPS endpoint) |

### V5 File Handling

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V5.1.1 | L2 | The documentation defines the permitted file types, expected file extensions, and maximum size (including… | excluded | process: documentation of upload rules |
| V5.2.1 | L1 | The application will only accept files of a size which it can process without causing a loss of performance… | covered | WEB-39, WEB-54 (size limits) |
| V5.2.2 | L1 | When the application accepts a file, either on its own or within an archive such as a zip file, it checks if… | covered | WEB-39 (extension + magic bytes) |
| V5.2.3 | L2 | The application checks compressed files (e.g., zip, gz, docx, odt) against maximum allowed uncompressed size… | covered | WEB-40 |
| V5.2.4 | L3 | A file size quota and maximum number of files per user are enforced to ensure that a single user cannot fill… | excluded | L3 hardening: per-user storage quota (P3 advice under WEB-39/WEB-54) |
| V5.2.5 | L3 | The application does not allow uploading compressed files containing symlinks unless this is specifically… | covered | WEB-40 (reject symlink entries) |
| V5.2.6 | L3 | The application rejects uploaded images with a pixel size larger than the maximum allowed, to prevent pixel… | covered | WEB-96 (pixel floods), WEB-128 |
| V5.3.1 | L1 | Files uploaded or generated by untrusted input and stored in a public folder, are not executed as server-side… | covered | WEB-39 |
| V5.3.2 | L1 | When the application creates file paths for file operations, instead of user-submitted filenames, it uses… | covered | WEB-38 |
| V5.3.3 | L3 | Server-side file processing, such as file decompression, ignores user-provided path information to prevent… | covered | WEB-40 |
| V5.4.1 | L2 | The application validates or ignores user-submitted filenames, including in a JSON, JSONP, or URL parameter… | covered | WEB-39 (random names, Content-Disposition) |
| V5.4.2 | L2 | File names served (e.g., in HTTP response header fields or email attachments) are encoded or sanitized (e.g.,… | covered | WEB-65 (`Content-Disposition` filename without RFC 6266 encoding) |
| V5.4.3 | L2 | Files obtained from untrusted sources are scanned by antivirus scanners to prevent serving of known malicious… | partial | WEB-39 (virus scanning named in Fix only); missing as a look-for — AV scanning is an operational control, P3 advice |

### V6 Authentication

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V6.1.1 | L1 | Application documentation defines how controls such as rate limiting, anti-automation, and adaptive response,… | excluded | process: documentation of anti-automation |
| V6.1.2 | L2 | A list of context-specific words is documented in order to prevent their use in passwords. The list could… | excluded | process: context-specific word list |
| V6.1.3 | L2 | If the application includes multiple authentication pathways, these are all documented together with the… | excluded | process: documentation of auth pathways |
| V6.2.1 | L1 | User set passwords are at least 8 characters in length although a minimum of 15 characters is strongly… | covered | WEB-45 (minimum length under 8; P3) |
| V6.2.2 | L1 | Users can change their password. | excluded | Feature presence (ability to change password), not a vulnerability pattern |
| V6.2.3 | L1 | Password change functionality requires the user's current and new password. | covered | WEB-77 |
| V6.2.4 | L1 | Passwords submitted during account registration or password change are checked against an available set of,… | covered | WEB-45 (no breached/common-password check) |
| V6.2.5 | L1 | Passwords of any composition can be used, without rules limiting the type of characters permitted. There must… | covered | WEB-45 (composition rules) |
| V6.2.6 | L1 | Password input fields use type=password to mask the entry. Applications may allow the user to temporarily… | excluded | UI requirement (`type=password`), not a code-review vulnerability pattern; P3 advice |
| V6.2.7 | L1 | "paste" functionality, browser password helpers, and external password managers are permitted. | excluded | UX requirement (paste/password managers), not a vulnerability; P3 advice at most |
| V6.2.8 | L1 | The application verifies the user's password exactly as received from the user, without any modifications… | covered | WEB-45 (`trim()`/`toLowerCase()`, silent truncation) |
| V6.2.9 | L2 | Passwords of at least 64 characters are permitted. | partial | WEB-45 (silent truncation); missing: a maximum length set below 64 characters (long passphrases rejected) — P3 policy advice |
| V6.2.10 | L2 | A user's password stays valid until it is discovered to be compromised or the user rotates it. The… | excluded | policy: no forced rotation |
| V6.2.11 | L2 | The documented list of context specific words is used to prevent easy to guess passwords being created. | excluded | process: depends on documented word list |
| V6.2.12 | L2 | Passwords submitted during account registration or password changes are checked against a set of breached… | covered | WEB-45 |
| V6.3.1 | L1 | Controls to prevent attacks such as credential stuffing and password brute force are implemented according to… | covered | WEB-16 |
| V6.3.2 | L1 | Default user accounts (e.g., "root", "admin", or "sa") are not present in the application or are disabled. | covered | WEB-44 |
| V6.3.3 | L2 | Either a multi-factor authentication mechanism or a combination of single-factor authentication mechanisms,… | excluded | policy: whether MFA is required is a product decision; MFA bypass and downgrade are WEB-76 |
| V6.3.4 | L2 | If the application includes multiple authentication pathways, there are no undocumented pathways and that… | covered | WEB-76 (alternate doors), WEB-72 (legacy login routes), WEB-84 |
| V6.3.5 | L3 | Users are notified of suspicious authentication attempts (successful or unsuccessful). This may include… | excluded | L3 feature: suspicious-login notifications |
| V6.3.6 | L3 | Email is not used as either a single-factor or multi-factor authentication mechanism. | excluded | L3 policy: email as auth factor (magic links are a product choice) |
| V6.3.7 | L3 | Users are notified after updates to authentication details, such as credential resets or modification of the… | covered | WEB-77, WEB-15 (old email/phone not notified) |
| V6.3.8 | L3 | Valid users cannot be deduced from failed authentication challenges, such as by basing on error messages,… | covered | WEB-16 (enumeration incl. timing) |
| V6.4.1 | L1 | System generated initial passwords or activation codes are securely randomly generated, follow the existing… | covered | WEB-15 (initial passwords, activation and invite codes without expiry or forced change), WEB-46 |
| V6.4.2 | L1 | Password hints or knowledge-based authentication (so-called "secret questions") are not present. | covered | WEB-15 (knowledge-based recovery) |
| V6.4.3 | L2 | A secure process for resetting a forgotten password is implemented, that does not bypass any enabled… | covered | WEB-76 (password-reset completion that logs in without MFA) |
| V6.4.4 | L2 | If a multi-factor authentication factor is lost, evidence of identity proofing is performed at the same level… | covered | WEB-76 (MFA reset by support or email link alone) |
| V6.4.5 | L3 | Renewal instructions for authentication mechanisms which expire are sent with enough time to be carried out… | excluded | L3 feature: renewal reminders |
| V6.4.6 | L3 | Administrative users can initiate the password reset process for the user, but that this does not allow them… | covered | WEB-15 (support/admin recovery that sets a known password) |
| V6.5.1 | L2 | Lookup secrets, out-of-band authentication requests or codes, and time-based one-time passwords (TOTPs) are… | covered | WEB-76 (TOTP accepted twice), WEB-15 (recovery codes invalidated individually), WEB-49 (atomic consumption) |
| V6.5.2 | L2 | When being stored in the application's backend, lookup secrets with less than 112 bits of entropy (19 random… | covered | WEB-15 (stored hashes, per-code invalidation) |
| V6.5.3 | L2 | Lookup secrets, out-of-band authentication code, and time-based one-time password seeds, are generated using… | covered | WEB-46 |
| V6.5.4 | L2 | Lookup secrets and out-of-band authentication codes have a minimum of 20 bits of entropy (typically 4 random… | partial | WEB-16 (attempt caps on small-space codes), WEB-76 (low-entropy recovery codes), WEB-46; missing: an explicit 20-bit minimum for SMS/email codes — reviewers rate the space through WEB-16 instead |
| V6.5.5 | L2 | Out-of-band authentication requests, codes, or tokens, as well as time-based one-time passwords (TOTPs) have… | partial | WEB-15 (reset and magic-link expiry), WEB-76 (wide TOTP windows); missing: a lifetime ceiling for SMS/email OTPs — P3 advice |
| V6.5.6 | L3 | Any authentication factor (including physical devices) can be revoked in case of theft or other loss. | excluded | L3 feature: factor revocation |
| V6.5.7 | L3 | Biometric authentication mechanisms are only used as secondary factors together with either something you… | excluded | L3 / mobile pack: biometrics |
| V6.5.8 | L3 | Time-based one-time passwords (TOTPs) are checked based on a time source from a trusted service and not from… | excluded | L3 hardening: TOTP time source |
| V6.6.1 | L2 | Authentication mechanisms using the Public Switched Telephone Network (PSTN) to deliver One-time Passwords… | covered | WEB-76 (SMS factor enrolled without verifying the number); offering alternatives and user notices are product decisions |
| V6.6.2 | L2 | Out-of-band authentication requests, codes, or tokens are bound to the original authentication request for… | covered | WEB-76 (OTP not bound to the pending login) |
| V6.6.3 | L2 | A code based out-of-band authentication mechanism is protected against brute force attacks by using rate… | covered | WEB-16 |
| V6.6.4 | L3 | Where push notifications are used for multi-factor authentication, rate limiting is used to prevent push… | excluded | L3: push-bombing rate limits (rare in app code) |
| V6.7.1 | L3 | The certificates used to verify cryptographic authentication assertions are stored in a way protects them… | excluded | L3 ops: certificate store integrity |
| V6.7.2 | L3 | The challenge nonce is at least 64 bits in length, and statistically unique or unique over the lifetime of… | covered | WEB-78 |
| V6.8.1 | L2 | If the application supports multiple identity providers (IdPs), the user's identity cannot be spoofed via… | covered | WEB-14 (account linking by email across IdPs) |
| V6.8.2 | L2 | The presence and integrity of digital signatures on authentication assertions (for example on JWTs or SAML… | covered | WEB-08, WEB-75 |
| V6.8.3 | L2 | SAML assertions are uniquely processed and used only once within the validity period to prevent replay… | covered | WEB-75 (assertion-ID replay cache) |
| V6.8.4 | L2 | If an application uses a separate Identity Provider (IdP) and expects specific authentication strength,… | covered | WEB-77 (`auth_time`, `acr`/`amr`, `max_age`) |

### V7 Session Management

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V7.1.1 | L2 | The user's session inactivity timeout and absolute maximum session lifetime are documented, are appropriate… | excluded | process: documented session timeouts |
| V7.1.2 | L2 | The documentation defines how many concurrent (parallel) sessions are allowed for one account as well as the… | excluded | process: documented concurrent-session policy |
| V7.1.3 | L2 | All systems that create and manage user sessions as part of a federated identity management ecosystem (such… | excluded | process: federation documentation |
| V7.2.1 | L1 | The application performs all session token verification using a trusted, backend service. | covered | WEB-08 (frontend/middleware-only decoding) |
| V7.2.2 | L1 | The application uses either self-contained or reference tokens that are dynamically generated for session… | partial | WEB-10, WEB-19; missing: one static shared secret used as every user's session token — rare in reviewed code, P3 advice |
| V7.2.3 | L1 | If reference tokens are used to represent user sessions, they are unique and generated using a… | covered | WEB-46 |
| V7.2.4 | L1 | The application generates a new session token on user authentication, including re-authentication, and… | covered | WEB-12 |
| V7.3.1 | L2 | There is an inactivity timeout such that re-authentication is enforced according to risk analysis and… | partial | WEB-11 (long-lived tokens); missing: server-side inactivity timeout — depends on documented risk decisions, P3 advice |
| V7.3.2 | L2 | There is an absolute maximum session lifetime such that re-authentication is enforced according to risk… | partial | WEB-81, WEB-82 (absolute lifetime for sliding refresh and remember-me), WEB-11; missing: absolute lifetime of ordinary sliding sessions — P3 advice |
| V7.4.1 | L1 | When session termination is triggered (such as logout or expiration), the application disallows any further… | covered | WEB-12 |
| V7.4.2 | L1 | The application terminates all active sessions when a user account is disabled or deleted (such as an… | covered | WEB-11 (still valid after ban; P3 severity note) |
| V7.4.3 | L2 | The application gives the option to terminate all other active sessions after a successful change or removal… | covered | WEB-12 (password change kicks other sessions) |
| V7.4.4 | L2 | All pages that require authentication have easy and visible access to logout functionality. | excluded | UI presence (logout link) |
| V7.4.5 | L2 | Application administrators are able to terminate active sessions for an individual user or for all users. | excluded | Feature presence (admin session kill) |
| V7.5.1 | L2 | The application requires full re-authentication before allowing modifications to sensitive account attributes… | covered | WEB-77 |
| V7.5.2 | L2 | Users are able to view and (having authenticated again with at least one factor) terminate any or all… | excluded | Feature presence (session list) |
| V7.5.3 | L3 | The application requires further authentication with at least one factor or secondary verification before… | covered | WEB-77 (step-up binding) |
| V7.6.1 | L2 | Session lifetime and termination between Relying Parties (RPs) and Identity Providers (IdPs) behave as… | excluded | process: RP/IdP session behavior "as documented" |
| V7.6.2 | L2 | Creation of a session requires either the user's consent or an explicit action, preventing the creation of… | partial | WEB-14 (login CSRF); missing: silent session creation (`prompt=none`, auto-SSO without user action) — mostly IdP config, P3 advice |

### V8 Authorization

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V8.1.1 | L1 | Authorization documentation defines rules for restricting function-level and data-specific access based on… | excluded | process: authorization documentation |
| V8.1.2 | L2 | Authorization documentation defines rules for field-level access restrictions (both read and write) based on… | excluded | process: field-level rules documentation |
| V8.1.3 | L3 | The application's documentation defines the environmental and contextual attributes (including but not… | excluded | process: L3 documentation |
| V8.1.4 | L3 | Authentication and authorization documentation defines how environmental and contextual factors are used in… | excluded | process: L3 documentation |
| V8.2.1 | L1 | The application ensures that function-level access is restricted to consumers with explicit permissions. | covered | WEB-05 |
| V8.2.2 | L1 | The application ensures that data-specific access is restricted to consumers with explicit permissions to… | covered | WEB-02, WEB-06 |
| V8.2.3 | L2 | The application ensures that field-level access is restricted to consumers with explicit permissions to… | covered | WEB-04 (write), WEB-07 (read), WEB-60 |
| V8.2.4 | L3 | Adaptive security controls based on a consumer's environmental and contextual attributes (such as time of… | excluded | L3 hardening: adaptive/contextual authz |
| V8.3.1 | L1 | The application enforces authorization rules at a trusted service layer and doesn't rely on controls that an… | covered | WEB-05, WEB-01 |
| V8.3.2 | L3 | Changes to values on which authorization decisions are made are applied immediately. Where changes cannot be… | covered | WEB-83, WEB-11 |
| V8.3.3 | L3 | Access to an object is based on the originating subject's (e.g. consumer's) permissions, not on the… | partial | WEB-67 (internal call with a privileged service credential), WEB-73 (principal taken from message bodies), WEB-18; missing: an explicit "downstream call uses the service's own rights instead of the caller's" check for token-exchange designs |
| V8.4.1 | L2 | Multi-tenant applications use cross-tenant controls to ensure consumer operations will never affect tenants… | covered | WEB-03 |
| V8.4.2 | L3 | Access to administrative interfaces incorporates multiple layers of security, including continuous consumer… | excluded | L3 infra: zero-trust admin access |

### V9 Self-contained Tokens

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V9.1.1 | L1 | Self-contained tokens are validated using their digital signature or MAC to protect against tampering before… | covered | WEB-08 |
| V9.1.2 | L1 | Only algorithms on an allowlist can be used to create and verify self-contained tokens, for a given context.… | covered | WEB-09 |
| V9.1.3 | L1 | Key material that is used to validate self-contained tokens is from trusted pre-configured sources for the… | covered | WEB-09 (`jku`/`x5u`/`kid`) |
| V9.2.1 | L1 | If a validity time span is present in the token data, the token and its content are accepted only if the… | covered | WEB-11 (checks switched off, claims checked only when present) |
| V9.2.2 | L2 | The service receiving a token validates the token to be the correct type and is meant for the intended… | covered | WEB-79 |
| V9.2.3 | L2 | The service only accepts tokens which are intended for use with that service (audience). For JWTs, this can… | covered | WEB-11 |
| V9.2.4 | L2 | If a token issuer uses the same private key for issuing tokens to different audiences, the issued tokens… | covered | WEB-11 (aud pinning) |

### V10 OAuth and OIDC

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V10.1.1 | L2 | Tokens are only sent to components that strictly need them. For example, when using a backend-for-frontend… | partial | WEB-13 (tokens in browser storage), WEB-14 (`client_secret` in the frontend); missing: backend-for-frontend token confinement — architecture choice, P3 advice |
| V10.1.2 | L2 | The client only accepts values from the authorization server (such as the authorization code or ID Token) if… | covered | WEB-14 (state/PKCE/nonce binding) |
| V10.2.1 | L2 | If the code flow is used, the OAuth client has protection against browser-based request forgery attacks,… | covered | WEB-14 |
| V10.2.2 | L2 | If the OAuth client can interact with more than one authorization server, it has a defense against mix-up… | covered | WEB-14 (IdP mix-up, `iss` response parameter) |
| V10.2.3 | L3 | The OAuth client only requests the required scopes (or other authorization parameters) in requests to the… | excluded | L3 hardening: minimal scopes requested |
| V10.3.1 | L2 | The resource server only accepts access tokens that are intended for use with that service (audience). The… | covered | WEB-11 (aud) |
| V10.3.2 | L2 | The resource server enforces authorization decisions based on claims from the access token that define… | covered | WEB-79 |
| V10.3.3 | L2 | If an access control decision requires identifying a unique user from an access token (JWT or related token… | covered | WEB-14 (identity by email instead of iss+sub) |
| V10.3.4 | L2 | If the resource server requires specific authentication strength, methods, or recentness, it verifies that… | covered | WEB-77 |
| V10.3.5 | L3 | The resource server prevents the use of stolen access tokens or replay of access tokens (from unauthorized… | excluded | L3: sender-constrained tokens (DPoP/mTLS) |
| V10.4.1 | L1 | The authorization server validates redirect URIs based on a client-specific allowlist of pre-registered URIs… | covered | WEB-14 (prefix/regex redirect_uri matching) |
| V10.4.2 | L1 | If the authorization server returns the authorization code in the authorization response, it can be used only… | covered | WEB-81 |
| V10.4.3 | L1 | The authorization code is short-lived. The maximum lifetime can be up to 10 minutes for L1 and L2… | covered | WEB-81 |
| V10.4.4 | L1 | For a given client, the authorization server only allows the usage of grants that this client needs to use.… | covered | WEB-81 |
| V10.4.5 | L1 | The authorization server mitigates refresh token replay attacks for public clients, preferably using… | covered | WEB-81 (reuse detection) |
| V10.4.6 | L2 | If the code grant is used, the authorization server mitigates authorization code interception attacks by… | covered | WEB-14 (PKCE for public clients) |
| V10.4.7 | L2 | If the authorization server supports unauthenticated dynamic client registration, it mitigates the risk of… | covered | WEB-81 |
| V10.4.8 | L2 | Refresh tokens have an absolute expiration, including if sliding refresh token expiration is applied. | covered | WEB-81 (absolute lifetime) |
| V10.4.9 | L2 | Refresh tokens and reference access tokens can be revoked by an authorized user using the authorization… | excluded | Feature presence: token revocation UI |
| V10.4.10 | L2 | Confidential client is authenticated for client-to-authorized server backchannel requests such as token… | covered | WEB-81 |
| V10.4.11 | L2 | The authorization server configuration only assigns the required scopes to the OAuth client. | excluded | process/config: scope assignment per client |
| V10.4.12 | L3 | For a given client, the authorization server only allows the 'response_mode' value that this client needs to… | excluded | L3 hardening |
| V10.4.13 | L3 | Grant type 'code' is always used together with pushed authorization requests (PAR). | excluded | L3 hardening: PAR |
| V10.4.14 | L3 | The authorization server issues only sender-constrained (Proof-of-Possession) access tokens, either with… | excluded | L3 hardening: sender-constrained tokens |
| V10.4.15 | L3 | For a server-side client (which is not executed on the end-user device), the authorization server ensures… | excluded | L3 hardening |
| V10.4.16 | L3 | The client is confidential and the authorization server requires the use of strong client authentication… | excluded | L3 hardening: private_key_jwt/mTLS client auth |
| V10.5.1 | L2 | The client (as the relying party) mitigates ID Token replay attacks. For example, by ensuring that the… | covered | WEB-14 (nonce) |
| V10.5.2 | L2 | The client uniquely identifies the user from ID Token claims, usually the 'sub' claim, which cannot be… | covered | WEB-14 (sub vs email) |
| V10.5.3 | L2 | The client rejects attempts by a malicious authorization server to impersonate another authorization server… | covered | WEB-14 (AS metadata `issuer`) |
| V10.5.4 | L2 | The client validates that the ID Token is intended to be used for that client (audience) by checking that the… | covered | WEB-14 (ID token aud) |
| V10.5.5 | L2 | When using OIDC back-channel logout, the relying party mitigates denial of service through forced logout and… | covered | WEB-14 (back-channel logout tokens) |
| V10.6.1 | L2 | The OpenID Provider only allows values 'code', 'ciba', 'id_token', or 'id_token code' for response mode. Note… | covered | WEB-81 |
| V10.6.2 | L2 | The OpenID Provider mitigates denial of service through forced logout. By obtaining explicit confirmation… | excluded | Low-impact forced-logout DoS on a self-built OpenID Provider; P3 advice |
| V10.7.1 | L2 | The authorization server ensures that the user consents to each authorization request. If the identity of the… | covered | WEB-81 |
| V10.7.2 | L2 | When the authorization server prompts for user consent, it presents sufficient and clear information about… | excluded | UX: consent screen content |
| V10.7.3 | L2 | The user can review, modify, and revoke consents which the user has granted through the authorization server. | excluded | Feature presence: consent management |

### V11 Cryptography

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V11.1.1 | L2 | There is a documented policy for management of cryptographic keys and a cryptographic key lifecycle that… | excluded | process: key management policy |
| V11.1.2 | L2 | A cryptographic inventory is performed, maintained, regularly updated, and includes all cryptographic keys,… | excluded | process: crypto inventory |
| V11.1.3 | L3 | Cryptographic discovery mechanisms are employed to identify all instances of cryptography in the system,… | excluded | process/L3: crypto discovery |
| V11.1.4 | L3 | A cryptographic inventory is maintained. This must include a documented plan that outlines the migration path… | excluded | process/L3: PQC migration plan |
| V11.2.1 | L2 | Industry-validated implementations (including libraries and hardware-accelerated implementations) are used… | covered | WEB-47 (home-made encryption) |
| V11.2.2 | L2 | The application is designed with crypto agility such that random number, authenticated encryption, MAC, or… | excluded | Design: crypto agility |
| V11.2.3 | L2 | All cryptographic primitives utilize a minimum of 128-bits of security based on the algorithm, key size, and… | covered | WEB-47 (RSA < 2048, symmetric keys < 128 bits), WEB-10 |
| V11.2.4 | L3 | All cryptographic operations are constant-time, with no 'short-circuit' operations in comparisons,… | covered | WEB-19 (constant-time comparison) |
| V11.2.5 | L3 | All cryptographic modules fail securely, and errors are handled in a way that does not enable… | covered | WEB-47 (CBC without MAC) |
| V11.3.1 | L1 | Insecure block modes (e.g., ECB) and weak padding schemes (e.g., PKCS#1 v1.5) are not used. | covered | WEB-47 (PKCS#1 v1.5 encryption padding, ECB) |
| V11.3.2 | L1 | Only approved ciphers and modes such as AES with GCM are used. | covered | WEB-47 (DES/3DES/RC4/Blowfish) |
| V11.3.3 | L2 | Encrypted data is protected against unauthorized modification preferably by using an approved authenticated… | covered | WEB-47 |
| V11.3.4 | L3 | Nonces, initialization vectors, and other single-use numbers are not used for more than one encryption key… | covered | WEB-47 (fixed IV, GCM nonce reuse) |
| V11.3.5 | L3 | Any combination of an encryption algorithm and a MAC algorithm is operating in encrypt-then-MAC mode. | partial | WEB-47 (CBC without MAC); missing: MAC-then-encrypt ordering — L3, P3 advice |
| V11.4.1 | L1 | Only approved hash functions are used for general cryptographic use cases, including digital signatures,… | covered | WEB-47 (MD5/SHA-1 for signatures, HMACs, integrity), WEB-45 |
| V11.4.2 | L2 | Passwords are stored using an approved, computationally intensive, key derivation function (also known as a… | covered | WEB-45 |
| V11.4.3 | L2 | Hash functions used in digital signatures, as part of data authentication or data integrity are collision… | covered | WEB-47 |
| V11.4.4 | L2 | The application uses approved key derivation functions with key stretching parameters when deriving secret… | covered | WEB-47 (keys from passwords) |
| V11.5.1 | L2 | All random numbers and strings which are intended to be non-guessable must be generated using a… | covered | WEB-46 |
| V11.5.2 | L3 | The random number generation mechanism in use is designed to work securely, even under heavy demand. | excluded | L3 hardening: RNG under load |
| V11.6.1 | L2 | Only approved cryptographic algorithms and modes of operation are used for key generation and seeding, and… | covered | WEB-47 (DSA, RSA < 2048), WEB-09 |
| V11.6.2 | L3 | Approved cryptographic algorithms are used for key exchange (such as Diffie-Hellman) with a focus on ensuring… | excluded | L3 infra: key exchange parameters |
| V11.7.1 | L3 | Full memory encryption is in use that protects sensitive data while it is in use, preventing access by… | excluded | L3 infra: memory encryption |
| V11.7.2 | L3 | Data minimization ensures the minimal amount of data is exposed during processing, and ensure that data is… | excluded | L3 hardening: data minimization in memory |

### V12 Secure Communication

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V12.1.1 | L1 | Only the latest recommended versions of the TLS protocol are enabled, such as TLS 1.2 and TLS 1.3. The latest… | covered | WEB-121 |
| V12.1.2 | L2 | Only recommended cipher suites are enabled, with the strongest cipher suites set as preferred. L3… | covered | WEB-121 (weak cipher suites, P3) |
| V12.1.3 | L2 | The application validates that mTLS client certificates are trusted before using the certificate identity for… | covered | WEB-80 |
| V12.1.4 | L3 | Proper certification revocation, such as Online Certificate Status Protocol (OCSP) Stapling, is enabled and… | excluded | L3 infra: OCSP stapling |
| V12.1.5 | L3 | Encrypted Client Hello (ECH) is enabled in the application's TLS settings to prevent exposure of sensitive… | excluded | L3 infra: ECH |
| V12.2.1 | L1 | TLS is used for all connectivity between a client and external facing, HTTP-based services, and does not fall… | covered | WEB-121 |
| V12.2.2 | L1 | External facing services use publicly trusted TLS certificates. | excluded | Infra/ops: publicly trusted certificates, not in code |
| V12.3.1 | L2 | An encrypted protocol such as TLS is used for all inbound and outbound connections to and from the… | covered | WEB-121 |
| V12.3.2 | L2 | TLS clients validate certificates received before communicating with a TLS server. | covered | WEB-47 |
| V12.3.3 | L2 | TLS or another appropriate transport encryption mechanism used for all connectivity between internal,… | covered | WEB-121 |
| V12.3.4 | L2 | TLS connections between internal services use trusted certificates. Where internally generated or self-signed… | covered | WEB-47 (custom CA bundle instead of disabling verification) |
| V12.3.5 | L3 | Services communicating internally within a system (intra-service communications) use strong authentication to… | partial | WEB-80, WEB-58 (internal services without authentication), WEB-18; missing: strong mutual authentication on every intra-service hop — architecture, needs-verification |

### V13 Configuration

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V13.1.1 | L2 | All communication needs for the application are documented. This must include external services which the… | excluded | process: communication documentation |
| V13.1.2 | L3 | For each service the application uses, the documentation defines the maximum number of concurrent connections… | excluded | process/L3: connection limits documentation |
| V13.1.3 | L3 | The application documentation defines resource‑management strategies for every external system or service it… | excluded | process/L3: resource management documentation |
| V13.1.4 | L3 | The application's documentation defines the secrets that are critical for the security of the application and… | excluded | process/L3: secret rotation schedule |
| V13.2.1 | L2 | Communications between backend application components that don't support the application's standard user… | covered | WEB-58 (no authentication on internal services) |
| V13.2.2 | L2 | Communications between backend application components, including local or operating system services, APIs,… | covered | WEB-58 (database user rights) |
| V13.2.3 | L2 | If a credential has to be used for service authentication, the credential being used by the consumer is not a… | covered | WEB-44 (default credentials of bundled services) |
| V13.2.4 | L2 | An allowlist is used to define the external resources or systems with which the application is permitted to… | covered | WEB-37 (domain allowlist) |
| V13.2.5 | L2 | The web or application server is configured with an allowlist of resources or systems to which the server can… | partial | WEB-37 (app-level destination checks); missing: server/network egress allowlist — infra, P3 advice |
| V13.2.6 | L3 | Where the application connects to separate services, it follows the documented configuration for each… | excluded | process/L3: documented connection config |
| V13.3.1 | L2 | A secrets management solution, such as a key vault, is used to securely create, store, control access to, and… | covered | WEB-42 |
| V13.3.2 | L2 | Access to secret assets adheres to the principle of least privilege. | partial | WEB-58 (IAM least privilege); missing: secret-store access policies — infra, needs-verification |
| V13.3.3 | L3 | All cryptographic operations are performed using an isolated security module (such as a vault or hardware… | excluded | L3 infra: HSM |
| V13.3.4 | L3 | Secrets are configured to expire and be rotated based on the application's documentation. | excluded | process/L3: secret rotation |
| V13.4.1 | L1 | The application is deployed either without any source control metadata, including the .git or .svn folders,… | covered | WEB-43 (`.git/`, `.svn/` under a static root), WEB-59 |
| V13.4.2 | L2 | Debug modes are disabled for all components in production environments to prevent exposure of debugging… | covered | WEB-43 |
| V13.4.3 | L2 | Web servers do not expose directory listings to clients unless explicitly intended. | covered | WEB-43 (directory listing) |
| V13.4.4 | L2 | Using the HTTP TRACE method is not supported in production environments, to avoid potential information… | covered | WEB-43 (TRACE, P3) |
| V13.4.5 | L2 | Documentation (such as for internal APIs) and monitoring endpoints are not exposed unless explicitly intended. | covered | WEB-43 (Swagger, actuator, /metrics, pprof) |
| V13.4.6 | L3 | The application does not expose detailed version information of backend components. | excluded | L3 hardening: version banners (P3 advice) |
| V13.4.7 | L3 | The web tier is configured to only serve files with specific file extensions to prevent unintentional… | covered | WEB-43 (static root on the project root, backups, dotfiles) |

### V14 Data Protection

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V14.1.1 | L2 | All sensitive data created and processed by the application has been identified and classified into… | excluded | process: data classification |
| V14.1.2 | L2 | All sensitive data protection levels have a documented set of protection requirements. This must include (but… | excluded | process: protection requirements |
| V14.2.1 | L1 | Sensitive data is only sent to the server in the HTTP message body or header fields, and that the URL and… | covered | WEB-19, WEB-56 (secrets/tokens in URLs) |
| V14.2.2 | L2 | The application prevents sensitive data from being cached in server components, such as load balancers and… | covered | WEB-64 (personalized responses in shared and app caches), WEB-63 |
| V14.2.3 | L2 | Defined sensitive data is not sent to untrusted parties (e.g., user trackers) to prevent unwanted collection… | covered | WEB-56 (analytics/third-party reporting) |
| V14.2.4 | L2 | Controls around sensitive data related to encryption, integrity verification, retention, how the data is to… | excluded | process: documented data controls |
| V14.2.5 | L3 | Caching mechanisms are configured to only cache responses which have the expected content type for that… | covered | WEB-64 (cache deception) |
| V14.2.6 | L3 | The application only returns the minimum required sensitive data for the application's functionality. For… | covered | WEB-07 |
| V14.2.7 | L3 | Sensitive information is subject to data retention classification, ensuring that outdated or unnecessary data… | excluded | process/L3: retention |
| V14.2.8 | L3 | Sensitive information is removed from the metadata of user-submitted files unless storage is consented to by… | covered | WEB-39 (EXIF/GPS, P3) |
| V14.3.1 | L1 | Authenticated data is cleared from client storage, such as the browser DOM, after the client or session is… | covered | WEB-116 |
| V14.3.2 | L2 | The application sets sufficient anti-caching HTTP response header fields (i.e., Cache-Control: no-store) so… | covered | WEB-31 (`Cache-Control: no-store`) |
| V14.3.3 | L2 | Data stored in browser storage (such as localStorage, sessionStorage, IndexedDB, or cookies) does not contain… | covered | WEB-116, WEB-13 |

### V15 Secure Coding and Architecture

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V15.1.1 | L1 | Application documentation defines risk based remediation time frames for 3rd party component versions with… | excluded | process: remediation timeframes |
| V15.1.2 | L2 | An inventory catalog, such as software bill of materials (SBOM), is maintained of all third-party libraries… | excluded | process: SBOM |
| V15.1.3 | L2 | The application documentation identifies functionality which is time-consuming or resource-demanding. This… | excluded | process: documented resource-heavy functions |
| V15.1.4 | L3 | Application documentation highlights third-party libraries which are considered to be "risky components". | excluded | process/L3 |
| V15.1.5 | L3 | Application documentation highlights parts of the application where "dangerous functionality" is being used. | excluded | process/L3 |
| V15.2.1 | L1 | The application only contains components which have not breached the documented update and remediation time… | covered | WEB-55 |
| V15.2.2 | L2 | The application has implemented defenses against loss of availability due to functionality which is… | covered | WEB-54, WEB-95 |
| V15.2.3 | L2 | The production environment only includes functionality that is required for the application to function, and… | covered | WEB-44 (test code/backdoors in production), WEB-43 |
| V15.2.4 | L3 | Third-party components and all of their transitive dependencies are included from the expected repository,… | covered | WEB-55 (dependency confusion) |
| V15.2.5 | L3 | The application implements additional protections around parts of the application which are documented as… | excluded | process/L3: protections per documented dangerous functionality |
| V15.3.1 | L1 | The application only returns the required subset of fields from a data object. For example, it should not… | covered | WEB-07 |
| V15.3.2 | L2 | Where the application backend makes calls to external URLs, it is configured to not follow redirects unless… | covered | WEB-37 (disable/revalidate redirects) |
| V15.3.3 | L2 | The application has countermeasures to protect against mass assignment attacks by limiting allowed fields per… | covered | WEB-04 |
| V15.3.4 | L2 | All proxying and middleware components transfer the user's original IP address correctly using trusted data… | covered | WEB-18 |
| V15.3.5 | L2 | The application explicitly ensures that variables are of the correct type and performs strict equality and… | covered | WEB-101 |
| V15.3.6 | L2 | JavaScript code is written in a way that prevents prototype pollution, for example, by using Set() or Map()… | covered | WEB-28 |
| V15.3.7 | L2 | The application has defenses against HTTP parameter pollution attacks, particularly if the application… | covered | WEB-67 |
| V15.4.1 | L3 | Shared objects in multi-threaded code (such as caches, files, or in-memory objects accessed by multiple… | covered | WEB-91 (request data in shared state), WEB-98 (concurrent map access), WEB-49 |
| V15.4.2 | L3 | Checks on a resource's state, such as its existence or permissions, and the actions that depend on them are… | covered | WEB-49 |
| V15.4.3 | L3 | Locks are used consistently to avoid threads getting stuck, whether by waiting on each other or retrying… | excluded | L3 reliability: deadlocks |
| V15.4.4 | L3 | Resource allocation policies prevent thread starvation by ensuring fair access to resources, such as by… | excluded | L3 reliability: thread starvation |

### V16 Security Logging and Error Handling

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V16.1.1 | L2 | An inventory exists documenting the logging performed at each layer of the application's technology stack,… | excluded | process: logging inventory |
| V16.2.1 | L2 | Each log entry includes necessary metadata (such as when, where, who, what) that would allow for a detailed… | covered | WEB-123 (actor, target, time, outcome) |
| V16.2.2 | L2 | Time sources for all logging components are synchronized, and that timestamps in security event metadata use… | excluded | ops: time sync |
| V16.2.3 | L2 | The application only stores or broadcasts logs to the files and services that are documented in the log… | excluded | process: log destinations per inventory |
| V16.2.4 | L2 | Logs can be read and correlated by the log processor that is in use, preferably by using a common logging… | excluded | ops: log format |
| V16.2.5 | L2 | When logging sensitive data, the application enforces logging based on the data's protection level. For… | covered | WEB-56 |
| V16.3.1 | L2 | All authentication operations are logged, including successful and unsuccessful attempts. Additional… | covered | WEB-123 (login success/failure) |
| V16.3.2 | L2 | Failed authorization attempts are logged. For L3, this must include logging all authorization decisions,… | partial | WEB-123 (audit trail for privileged actions); missing: logging of authorization failures — detection engineering, P3 advice |
| V16.3.3 | L2 | The application logs the security events that are defined in the documentation and also logs attempts to… | partial | WEB-123; missing: logging of validation/business-logic/anti-automation bypass attempts — detection engineering, P3 advice |
| V16.3.4 | L2 | The application logs unexpected errors and security control failures such as backend TLS failures. | partial | WEB-123; missing: logging of security-control failures (TLS, backend auth) — detection engineering, P3 advice |
| V16.4.1 | L2 | All logging components appropriately encode data to prevent log injection. | covered | WEB-123 (log injection) |
| V16.4.2 | L2 | Logs are protected from unauthorized access and cannot be modified. | partial | WEB-123 (audit rows the acting user can edit or delete); log storage protection is ops |
| V16.4.3 | L2 | Logs are securely transmitted to a logically separate system for analysis, detection, alerting, and… | excluded | ops: log shipping |
| V16.5.1 | L2 | A generic message is returned to the consumer when an unexpected or security-sensitive error occurs, ensuring… | covered | WEB-43 |
| V16.5.2 | L2 | The application continues to operate securely when external resource access fails, for example, by using… | covered | WEB-93 |
| V16.5.3 | L2 | The application fails gracefully and securely, including when an exception occurs, preventing fail-open… | covered | WEB-93 |
| V16.5.4 | L3 | A "last resort" error handler is defined which will catch all unhandled exceptions. This is both to avoid… | covered | WEB-98 (errors outside the handler chain), WEB-43 |

### V17 WebRTC

| ASVS id | Level | Short requirement | Status | WEB ids / reason |
|---|---|---|---|---|
| V17.1.1 | L2 | The Traversal Using Relays around NAT (TURN) service only allows access to IP addresses that are not reserved… | excluded | WebRTC TURN/media infrastructure — out of web pack scope (candidate RTC pack) |
| V17.1.2 | L3 | The Traversal Using Relays around NAT (TURN) service is not susceptible to resource exhaustion when… | excluded | WebRTC infra |
| V17.2.1 | L2 | The key for the Datagram Transport Layer Security (DTLS) certificate is managed and protected based on the… | excluded | WebRTC infra |
| V17.2.2 | L2 | The media server is configured to use and support approved Datagram Transport Layer Security (DTLS) cipher… | excluded | WebRTC infra |
| V17.2.3 | L2 | Secure Real-time Transport Protocol (SRTP) authentication is checked at the media server to prevent Real-time… | excluded | WebRTC infra |
| V17.2.4 | L2 | The media server is able to continue processing incoming media traffic when encountering malformed Secure… | excluded | WebRTC infra |
| V17.2.5 | L3 | The media server is able to continue processing incoming media traffic during a flood of Secure Real-time… | excluded | WebRTC infra |
| V17.2.6 | L3 | The media server is not susceptible to the "ClientHello" Race Condition vulnerability in Datagram Transport… | excluded | WebRTC infra |
| V17.2.7 | L3 | Any audio or video recording mechanisms associated with the media server are able to continue processing… | excluded | WebRTC infra |
| V17.2.8 | L3 | The Datagram Transport Layer Security (DTLS) certificate is checked against the Session Description Protocol… | excluded | WebRTC infra |
| V17.3.1 | L2 | The signaling server is able to continue processing legitimate incoming signaling messages during a flood… | excluded | WebRTC signaling infra (generic rate limiting is WEB-54) |
| V17.3.2 | L2 | The signaling server is able to continue processing legitimate signaling messages when encountering malformed… | excluded | WebRTC signaling infra |

## CWE Top 25 (2024 and 2025)

| CWE | Name | 2024 | 2025 | Status | WEB ids / reason |
|---|---|---|---|---|---|
| CWE-79 | Cross-site Scripting | 1 | 1 | covered | WEB-29, WEB-30, WEB-115, WEB-120 |
| CWE-89 | SQL Injection | 3 | 2 | covered | WEB-20, WEB-21, WEB-106 |
| CWE-352 | Cross-Site Request Forgery | 4 | 3 | covered | WEB-34, WEB-68 |
| CWE-862 | Missing Authorization | 9 | 4 | covered | WEB-02, WEB-05, WEB-06, WEB-71, WEB-127 |
| CWE-787 | Out-of-bounds Write | 2 | 5 | excluded | memory safety, not web |
| CWE-22 | Path Traversal | 5 | 6 | covered | WEB-38, WEB-40, WEB-103 |
| CWE-416 | Use After Free | 8 | 7 | excluded | memory safety, not web |
| CWE-125 | Out-of-bounds Read | 6 | 8 | excluded | memory safety, not web |
| CWE-78 | OS Command Injection | 7 | 9 | covered | WEB-23 |
| CWE-94 | Code Injection | 11 | 10 | covered | WEB-25, WEB-24, WEB-104, WEB-111, WEB-112 |
| CWE-120 | Classic Buffer Overflow | – | 11 | excluded | memory safety, not web |
| CWE-434 | Unrestricted Upload of File with Dangerous Type | 10 | 12 | covered | WEB-39 |
| CWE-476 | NULL Pointer Dereference | 21 | 13 | excluded | memory safety, not web (Go nil-map/panic crashes are WEB-98) |
| CWE-121 | Stack-based Buffer Overflow | – | 14 | excluded | memory safety, not web |
| CWE-502 | Deserialization of Untrusted Data | 16 | 15 | covered | WEB-41, WEB-108 |
| CWE-122 | Heap-based Buffer Overflow | – | 16 | excluded | memory safety, not web |
| CWE-863 | Incorrect Authorization | 18 | 17 | covered | WEB-03, WEB-05, WEB-60, WEB-79, WEB-83, WEB-102 |
| CWE-20 | Improper Input Validation | 12 | 18 | covered | WEB-48, WEB-53, WEB-101, WEB-105, WEB-129 |
| CWE-284 | Improper Access Control | – | 19 | covered | WEB-01–07, WEB-60, WEB-86–92, WEB-127 |
| CWE-200 | Exposure of Sensitive Information | 17 | 20 | covered | WEB-07, WEB-43, WEB-56, WEB-87, WEB-89 |
| CWE-306 | Missing Authentication for Critical Function | 25 | 21 | covered | WEB-05, WEB-43, WEB-58, WEB-61 |
| CWE-918 | Server-Side Request Forgery | 19 | 22 | covered | WEB-37, WEB-100 |
| CWE-77 | Command Injection | 13 | 23 | covered | WEB-23, WEB-26, WEB-65, WEB-66 |
| CWE-639 | Authorization Bypass Through User-Controlled Key | – | 24 | covered | WEB-02 |
| CWE-770 | Allocation of Resources Without Limits | – | 25 | covered | WEB-54, WEB-95, WEB-96 |
| CWE-119 | Improper Restriction of Operations within Memory Buffer | 20 | – | excluded | memory safety, not web |
| CWE-287 | Improper Authentication | 14 | – | covered | WEB-08–16, WEB-75–78 |
| CWE-269 | Improper Privilege Management | 15 | – | covered | WEB-04, WEB-05, WEB-60, WEB-84 |
| CWE-798 | Use of Hard-coded Credentials | 22 | – | covered | WEB-10, WEB-42, WEB-44 |
| CWE-190 | Integer Overflow or Wraparound | 23 | – | covered | WEB-53 (money and size/offset/limit bounds); memory-corruption aspect out of scope |
| CWE-400 | Uncontrolled Resource Consumption | 24 | – | covered | WEB-54, WEB-95–98 |

## PortSwigger Web Security Academy topics

| # | Topic › sub-technique | Status | WEB ids / reason |
|---|---|---|---|
| 1 | SQLi › hidden data / login bypass | covered | WEB-20 |
| 2 | SQLi › UNION attacks, examining the database | covered | WEB-20 |
| 3 | SQLi › blind (conditional, error, time, OOB) | covered | WEB-20 |
| 4 | SQLi › XML/JSON-encoded filter bypass | covered | WEB-20 (sink-based, encoding irrelevant) |
| 5 | SQLi › second-order | covered | WEB-20, WEB-125 |
| 6 | Authentication › username enumeration (responses, timing) | covered | WEB-16 (timing before hash compare) |
| 7 | Authentication › flawed brute-force protection | covered | WEB-16 (counter reset by success, password arrays), WEB-18 |
| 8 | Authentication › HTTP basic auth | covered | WEB-16 |
| 9 | Authentication › 2FA simple bypass | covered | WEB-76, WEB-52 |
| 10 | Authentication › 2FA broken logic | covered | WEB-76 (OTP not bound to the pending login) |
| 11 | Authentication › 2FA code brute force | covered | WEB-16 |
| 12 | Authentication › stay-logged-in cookie brute force | covered | WEB-82 |
| 13 | Authentication › offline password cracking from cookie | covered | WEB-82 |
| 14 | Authentication › password reset broken logic | covered | WEB-15 |
| 15 | Authentication › password reset poisoning | covered | WEB-15, WEB-18 |
| 16 | Authentication › password change brute force / no current password | covered | WEB-77, WEB-16 |
| 17 | Path traversal › all variants | covered | WEB-38 |
| 18 | OS command injection › in-band and blind | covered | WEB-23 |
| 19 | Logic › excessive trust in client-side controls | covered | WEB-48 |
| 20 | Logic › unconventional input (negative, overflow, truncation) | covered | WEB-53, WEB-99 (column truncation) |
| 21 | Logic › inconsistent security controls (privilege by email domain) | covered | WEB-85 |
| 22 | Logic › flawed assumptions (skipped steps, dropped params) | covered | WEB-52 |
| 23 | Logic › domain-specific flaws (coupons, gift cards) | covered | WEB-48, WEB-49, WEB-94 |
| 24 | Logic › encryption oracle | covered | WEB-82 |
| 25 | Logic › email address parser discrepancies | covered | WEB-99, WEB-15 |
| 26 | Info disclosure › error messages | covered | WEB-43 |
| 27 | Info disclosure › debug page | covered | WEB-43 |
| 28 | Info disclosure › backup files / directory listing | covered | WEB-43 |
| 29 | Info disclosure › TRACE revealing a custom header | covered | WEB-43 (TRACE), WEB-18 |
| 30 | Info disclosure › version control history | covered | WEB-43 (`.git/` served), WEB-42 |
| 31 | Access control › unprotected functionality | covered | WEB-05 |
| 32 | Access control › role in cookie / hidden param / profile update | covered | WEB-01, WEB-04 |
| 33 | Access control › X-Original-URL and method-based bypass | covered | WEB-18, WEB-102, WEB-05 |
| 34 | Access control › URL-matching discrepancies | covered | WEB-102 |
| 35 | Access control › horizontal IDOR and escalation | covered | WEB-02 |
| 36 | Access control › data leakage in redirect | partial | WEB-05 finds the missing check; missing: "redirect without return" (execution after redirect) is not named |
| 37 | Access control › multi-step process with unchecked step | covered | WEB-52, WEB-05 |
| 38 | Access control › Referer-based access control | covered | WEB-18 |
| 39 | Access control › location-based | covered | WEB-18 |
| 40 | File upload › unrestricted / Content-Type bypass | covered | WEB-39 |
| 41 | File upload › path traversal in filename | covered | WEB-39, WEB-38 |
| 42 | File upload › extension blacklist bypass, `.htaccess` | covered | WEB-39 |
| 43 | File upload › polyglot web shell | covered | WEB-39 |
| 44 | File upload › race condition | covered | WEB-39 (write-then-validate) |
| 45 | File upload › PUT method | covered | WEB-39, WEB-43 |
| 46 | File upload › SVG/HTML stored XSS | covered | WEB-39, WEB-120 |
| 47 | Race conditions › limit overrun | covered | WEB-49 |
| 48 | Race conditions › rate-limit bypass | covered | WEB-16 (atomic counters), WEB-49 |
| 49 | Race conditions › multi-step, multi-endpoint, partial construction | covered | WEB-49 |
| 50 | Race conditions › time-sensitive tokens | covered | WEB-15, WEB-46 |
| 51 | SSRF › against local server / back-end | covered | WEB-37 |
| 52 | SSRF › filter bypass | covered | WEB-37, WEB-100 |
| 53 | SSRF › via open redirect | covered | WEB-37, WEB-17 |
| 54 | SSRF › blind / OOB | covered | WEB-37 |
| 55 | SSRF › hidden surface (Referer fetchers, partial URLs) | covered | WEB-37 |
| 56 | XXE › file retrieval / SSRF | covered | WEB-27 |
| 57 | XXE › blind, error-based, local DTD | covered | WEB-27 |
| 58 | XXE › XInclude | covered | WEB-27 |
| 59 | XXE › via file upload | covered | WEB-27 |
| 60 | XXE › via modified content type | covered | WEB-27 |
| 61 | NoSQL › syntax injection | covered | WEB-22 |
| 62 | NoSQL › operator injection | covered | WEB-22, WEB-106 |
| 63 | NoSQL › `$where` / timing extraction | covered | WEB-22 |
| 64 | API testing › exposed documentation | covered | WEB-43, WEB-70 |
| 65 | API testing › hidden endpoints / HTTP methods | covered | WEB-05, WEB-72, WEB-102 |
| 66 | API testing › supported content types | covered | WEB-27, WEB-34 |
| 67 | API testing › mass assignment | covered | WEB-04 |
| 68 | API testing › server-side parameter pollution (query) | covered | WEB-67 |
| 69 | API testing › SSPP in REST paths | covered | WEB-67 |
| 70 | API testing › SSPP in structured data | covered | WEB-67, WEB-74 |
| 71 | Web cache deception › path mapping | covered | WEB-64 |
| 72 | Web cache deception › delimiters | covered | WEB-64 |
| 73 | Web cache deception › normalization | covered | WEB-64 |
| 74 | Web cache deception › file-name rules | covered | WEB-64 |
| 75 | XSS › reflected | covered | WEB-29 |
| 76 | XSS › stored | covered | WEB-29 |
| 77 | XSS › DOM-based | covered | WEB-29 (DOM sources, jQuery selector), WEB-30, WEB-25 |
| 78 | XSS › contexts (attribute, JS string, template literal, `</script>`) | covered | WEB-29 |
| 79 | XSS › client-side template injection | covered | WEB-115 |
| 80 | XSS › dangling markup | covered | WEB-31, WEB-29 |
| 81 | XSS › CSP bypass | covered | WEB-31 (CSP from input, JSONP on allowlisted hosts) |
| 82 | XSS › exploitation | covered | WEB-13 |
| 83 | CSRF › no defenses | covered | WEB-34 |
| 84 | CSRF › flawed token validation | covered | WEB-34 |
| 85 | CSRF › SameSite Lax bypass via method override | covered | WEB-34, WEB-102 |
| 86 | CSRF › SameSite Strict bypass (redirect gadget, sibling domain) | covered | WEB-34, WEB-68 |
| 87 | CSRF › SameSite Lax bypass via cookie refresh | covered | WEB-13, WEB-34 |
| 88 | CSRF › flawed Referer validation | covered | WEB-34 |
| 89 | CORS › origin reflection | covered | WEB-35 |
| 90 | CORS › trusted null origin | covered | WEB-35 |
| 91 | CORS › trusted insecure protocols / subdomains | covered | WEB-35 |
| 92 | CORS › internal network pivot | covered | WEB-35 |
| 93 | Clickjacking › all labs | covered | WEB-118 |
| 94 | DOM › open redirection | covered | WEB-17, WEB-30 |
| 95 | DOM › cookie manipulation | covered | WEB-30, WEB-68 |
| 96 | DOM › JavaScript injection | covered | WEB-25, WEB-29 |
| 97 | DOM › document.domain manipulation | excluded | setter disabled by default in current browsers |
| 98 | DOM › WebSocket-URL poisoning | covered | WEB-30 |
| 99 | DOM › link manipulation | covered | WEB-30 |
| 100 | DOM › web message manipulation | covered | WEB-32 |
| 101 | DOM › Ajax header, local file path, client-side SQL/XPath/JSON injection, storage, DOM-data, DoS | partial | WEB-29 (storage sources), WEB-30 (`setRequestHeader`, cookies); missing: client-side SQL/XPath/JSON injection, local file-path and DOM-data manipulation — rare in current apps, P3 advice |
| 102 | DOM › DOM clobbering | covered | WEB-115 |
| 103 | WebSockets › manipulating messages | covered | WEB-36, WEB-29, WEB-20 |
| 104 | WebSockets › handshake manipulation | covered | WEB-18 |
| 105 | WebSockets › cross-site WebSocket hijacking | covered | WEB-36 |
| 106 | Deserialization › modifying objects / data types | covered | WEB-41, WEB-101 |
| 107 | Deserialization › abusing app functionality | covered | WEB-41 |
| 108 | Deserialization › magic methods / custom chains | covered | WEB-41 (PHP POP chains) |
| 109 | Deserialization › pre-built gadget chains | covered | WEB-41 |
| 110 | Deserialization › PHAR | covered | WEB-41 (`phar://` reaching file functions) |
| 111 | Web LLM attacks | excluded | sec-ai-llm pack |
| 112 | GraphQL › endpoint discovery, introspection | covered | WEB-70, WEB-43 |
| 113 | GraphQL › private fields / IDOR | covered | WEB-02, WEB-06, WEB-07, WEB-70 |
| 114 | GraphQL › introspection-defense bypass | covered | WEB-70 |
| 115 | GraphQL › aliases to bypass rate limiting | covered | WEB-70, WEB-16 |
| 116 | GraphQL › CSRF | covered | WEB-34 |
| 117 | SSTI › all labs | covered | WEB-24 |
| 118 | Cache poisoning › unkeyed headers / cookies | covered | WEB-63 |
| 119 | Cache poisoning › unkeyed query, parameter cloaking, fat GET | covered | WEB-63, WEB-67 |
| 120 | Cache poisoning › key normalization / injection / internal cache | covered | WEB-63 |
| 121 | Host header › password reset poisoning | covered | WEB-15, WEB-18 |
| 122 | Host header › cache poisoning | covered | WEB-63, WEB-18 |
| 123 | Host header › auth bypass | covered | WEB-18 |
| 124 | Host header › routing-based SSRF | covered | WEB-18 (routers choosing the upstream by Host), WEB-37 |
| 125 | Host header › connection-state attacks | excluded | reverse-proxy implementation behaviour |
| 126 | Host header › dangling markup via Host | covered | WEB-18 |
| 127 | Request smuggling › CL.TE, TE.CL, TE.TE | covered | WEB-62 |
| 128 | Request smuggling › HTTP/2 downgrade, H2 CRLF, tunnelling | covered | WEB-62 |
| 129 | Request smuggling › response queue poisoning | covered | WEB-62 |
| 130 | Request smuggling › CL.0, client-side desync, pause-based | covered | WEB-62 (variants are test techniques for the same length-agreement check) |
| 131 | Request smuggling › 0.CL | covered | WEB-62 |
| 132 | OAuth › implicit-flow bypass | covered | WEB-14 |
| 133 | OAuth › forced profile linking | covered | WEB-14 |
| 134 | OAuth › hijack via redirect_uri | covered | WEB-14 |
| 135 | OAuth › token theft via open redirect / proxy page | covered | WEB-14, WEB-17 |
| 136 | OAuth › flawed scope validation | covered | WEB-79, WEB-81 |
| 137 | OAuth › unverified email registration | covered | WEB-14 |
| 138 | OpenID › dynamic client registration SSRF | covered | WEB-81 |
| 139 | JWT › unverified signature, `alg:none` | covered | WEB-08, WEB-09 |
| 140 | JWT › weak secret | covered | WEB-10 |
| 141 | JWT › `jwk` header injection | covered | WEB-09 |
| 142 | JWT › `jku` injection | covered | WEB-09 |
| 143 | JWT › `kid` path traversal | covered | WEB-09, WEB-38 |
| 144 | JWT › algorithm confusion | covered | WEB-09 |
| 145 | Prototype pollution › client-side | covered | WEB-28 |
| 146 | Prototype pollution › server-side detection and escalation | covered | WEB-28 |
| 147 | Prototype pollution › server-side RCE gadgets | covered | WEB-28 |
| 148 | Prototype pollution › filter bypass | covered | WEB-28 |
| 149 | Essential skills › obfuscating with encodings | excluded | testing technique; sink-based review is encoding-agnostic |
| 150 | Essential skills › Burp Scanner | excluded | tool skill |

## PortSwigger Top 10 web hacking techniques 2023–2025

| Year-# | Technique | Status | WEB ids / reason |
|---|---|---|---|
| 2023-1 | Smashing the state machine (multi-step races) | covered | WEB-49 |
| 2023-2 | Exploiting hardened .NET deserialization | covered | WEB-41, NET-14 |
| 2023-3 | SMTP smuggling | covered | WEB-66 (app side; MTA parsing itself out of scope) |
| 2023-4 | PHP filter chains | covered | WEB-112 (`php://filter`), PHPX-25 |
| 2023-5 | HTTP parser inconsistencies | covered | WEB-102, WEB-100, WEB-37 |
| 2023-6 | HTTP request splitting (nginx `$uri`) | covered | WEB-65 |
| 2023-7 | Hacking Microsoft Teams (Electron chain) | excluded | desktop/Electron, no pack |
| 2023-8 | Akamai/F5 desync to NTLM | covered | WEB-62 (needs-verification for the proxy chain) |
| 2023-9 | Cookie Crumbles | covered | WEB-68, WEB-34, WEB-12 |
| 2023-10 | Hacking root EPP servers | covered | WEB-27 (registry infrastructure itself out of scope) |
| 2024-1 | Confusion attacks in Apache httpd | excluded | web-server implementation; patching is WEB-55 |
| 2024-2 | SQLi smuggling at the protocol level | excluded | DB driver/protocol bug; patching is WEB-55 |
| 2024-3 | TE.0 request smuggling | covered | WEB-62 |
| 2024-4 | WorstFit (Windows best-fit) | covered | WEB-99 |
| 2024-5 | DOMPurify bypasses (mXSS) | covered | WEB-29 |
| 2024-6 | DoubleClickjacking | covered | WEB-118 |
| 2024-7 | PDF.js arbitrary JS (CVE-2024-4367) | partial | WEB-55 (version); missing: render user-supplied documents in patched viewers on an isolated origin — P3 advice |
| 2024-8 | OAuth non-happy path to ATO | covered | WEB-14 |
| 2024-9 | Wildcard web cache deception | covered | WEB-64 |
| 2024-10 | Hijacking OAuth flows via cookie tossing | covered | WEB-68 |
| 2025-1 | Parser differentials | covered | WEB-100, WEB-101, WEB-102 |
| 2025-2 | Playing with HTTP/2 CONNECT | covered | WEB-37 (apps acting as proxies); server implementation out of scope |
| 2025-3 | XSS-Leak: leaking cross-origin redirects | covered | WEB-117 |
| 2025-4 | Next.js internal cache poisoning | covered | WEB-63, NEXT-18 |
| 2025-5 | Cross-site ETag length leak | covered | WEB-117 |
| 2025-6 | SOAPwn (.NET HttpWebClientProtocol / WSDL) | covered | WEB-37, NET-21 |
| 2025-7 | Exploiting Unicode normalization | covered | WEB-99 |
| 2025-8 | SSRF via HTTP redirect loops | covered | WEB-37 |
| 2025-9 | ORM leaking more than you joined for | covered | WEB-106 |
| 2025-10 | Successful errors: error-based blind SSTI | covered | WEB-24, WEB-25 |

## Framework advisories

The advisory survey (178 rows, ~580 advisories) is summarised by class. Each class names the checklist items a reviewer applies to application code and the framework page entries that carry the framework-specific detail; the advisory ids are representative, not exhaustive. Version gates ("P0 when this version is in use") live in WEB-55 and in the framework pages, not in this table. Pure parser and memory DoS advisories are aggregated into WEB-54/WEB-55.

| Class | Items | Framework entries | Representative advisories |
|---|---|---|---|
| Authorization only in middleware/edge, bypassed by request variants | WEB-102, WEB-05 | NEXT-02, NEXT-20, NODE-20 | GHSA-f82v-jwr5-mffw (CVE-2025-29927), GHSA-267c-6grr-h53f, GHSA-p68q-wchp-6fh7 |
| Security filter vs router/resource resolver, path and method confusion | WEB-102 | JAVA-01, JLEG-08, JLEG-24, PY-24, NODE-22, GO-17, GO-19, PHPX-02, PHPX-08, PHPX-09 | GHSA-4wrg-8wpc-h923, GHSA-86qp-5c8j-p5mr, GHSA-x428-ghpx-8j92, GHSA-vfp3-v2gw-7wfq, GHSA-3rg7-wf37-54rm, GHSA-6439-2f28-8p8q, GHSA-x746-7m8f-x49c |
| Declarative authorization silently not applied | WEB-127 | JAVA-15, NET-01, NET-17, PHP-22 | GHSA-8v5q-rhf3-jphm, GHSA-9pp5-9c7g-4r83, GHSA-494h-xx7x-5frh, GHSA-mhf7-xp6r-6qrc |
| Fail-open: error-populated auth objects, sub-requests, programmatic login, decoder fallback | WEB-93 | NEXT-11, PHPX-10, RAILS-17 | GHSA-8fpg-xm3f-6cx3, GHSA-xmf8-cvqr-rfgj, GHSA-6h46-9jf5-q59x, GHSA-jxgr-3v7q-3w9v, GHSA-xcpr-7mr4-h4xq, GHSA-33qg-7wpp-89cq |
| Proxy/WebSocket upgrade paths skip route middleware | WEB-71 | GO-18 | GHSA-cxf3-9h37-7rr8 |
| Schema validation skipped or seen differently by the handler | WEB-129 | NODE-19 | GHSA-mg2h-6x62-wpwc, GHSA-hwr6-493r-vm6h, GHSA-w2qp-rph6-63g4 |
| Binding and mass assignment (ignore annotations bypassed, admin inlines, client metadata) | WEB-04, WEB-109 | JAVA-04, PY-20, RAILS-16, NET-03 | GHSA-5gvw-p9qm-jgwh, GHSA-4wp7-92pw-q264, GHSA-pwjp-ccjc-ghwg, GHSA-qcfx-2mfw-w4cg |
| ORM keyword/operator injection and request-chosen relation includes | WEB-106, WEB-20 | PY-17, PY-18, PHP-17, PHPX-03 | GHSA-frmv-pr5f-9mcr, GHSA-6w2r-r2m5-xq5w, GHSA-5wcm-3v2w-8362, GHSA-m9g8-fxxm-xg86 |
| Type confusion in credential lookups | WEB-101 | PHP-16, RAILS-10, PHPX-23 | GHSA-f9x3-7vq9-cph6 |
| Template injection; sandboxes are not a boundary | WEB-24 | JLEG-15, PHPX-04, PHPX-16, PY-08 | GHSA-xjw8-8c5c-9r79, GHSA-q2x7-8rv6-6q7h, GHSA-7p85-w9px-jpjp |
| Deserialization, framework wire formats and version-gated RCE | WEB-41, WEB-55 | NEXT-16, PHP-21, JLEG-11, JLEG-14, JAVA-09, PHPX-06, PHPX-26, NET-14, RAILS-04 | GHSA-fv66-9v8q-g76r (CVE-2025-55182), GHSA-29cq-5w36-x7w3, GHSA-crf3-v9rr-v7hj, GHSA-j3rv-43j4-c7qm, GHSA-ggwg-cmwp-46r5, GHSA-49rj-9fvp-4h2h |
| Framework secret keys, key rotation and signing salts | WEB-108, WEB-10, WEB-11 | RAILS-17, RAILS-18, PY-04, PY-22, NET-12, JLEG-06 | GHSA-33qg-7wpp-89cq, GHSA-4grg-w6v8-c28g, GHSA-h7pc-vwp9-298g |
| Token claims required only when present; revocation that deletes nothing | WEB-11 | NET-11, PHPX-12, PY-22 | GHSA-29fc-p6c4-24cg, GHSA-xw6w-gcfp-cf8m |
| OAuth multi-IdP binding; reset/confirmation mail to the request address | WEB-14, WEB-15, WEB-99 | NEXT-23, NET-08, RAILS-12 | GHSA-x445-f3h2-j279, GHSA-7rqj-j65f-68wh, GHSA-x3vp-85cm-q97r, GHSA-57hq-95w6-v4fc |
| Session fixation, resurrected sessions, remember-me tokens | WEB-12, WEB-82 | JLEG-07, JLEG-09, JAVA-18, RAILS-14, PHPX-12 | GHSA-fcvm-3cpj-f9qx, GHSA-4hfh-6x8g-gwpp, GHSA-vpfw-47h7-xj4g, GHSA-cg23-qf8f-62rr, GHSA-m8g6-vrr2-x7ff |
| Stale identity after refresh / sign-in refresh | WEB-83 | NET-10 | GHSA-2865-hh9g-w894 (CVE-2025-24070) |
| Forwarded/Host header trust and header-name conflation | WEB-18 | NODE-05, NODE-21, GO-20, GO-23, PY-19, RAILS-19, NET-20, NEXT-14, JLEG-25 | GHSA-246p-cpwv-v3jq, GHSA-3m5p-2c4r-xxw2, GHSA-mvfq-ggxm-9mc5, GHSA-g2pf-xv49-m2h5, GHSA-qfgr-crr9-7r49 |
| X.509 / mTLS principal mapping | WEB-80 | JAVA-19, PHPX-11 | GHSA-293q-567p-wmwq, GHSA-2jrg-rf5x-568g, GHSA-ph86-p8f6-f9r2 |
| CSRF: `Origin: null`, method override order, framework-mode actions | WEB-34, WEB-102 | NEXT-09, NEXT-25, GO-15, GO-19, NET-06 | GHSA-mq59-m269-xvcx, GHSA-r7w9-592q-9vg4, GHSA-rq77-p4h8-4crw, GO-2025-3955, GHSA-h5cw-625j-3rxh |
| CORS wildcard subdomains and path-scoped CORS | WEB-35 | GO-10, NODE-03 | GHSA-g5jq-qmqr-qrwf, GHSA-43qf-4rqw-9q2g |
| SSRF: parser mismatch, IPv6 forms, credentials on redirect, dynamic rewrites, SOAP proxies, binding to address types | WEB-37, WEB-100 | NEXT-08, NEXT-14, NEXT-15, JAVA-20, GO-08, PHPX-15, NET-21 | GHSA-7m2p-62gw-p8qq, GHSA-38cx-cq6f-5755, GO-2025-3420, GHSA-p9j2-gv94-2wf4, GHSA-hgj6-7826-r7m5 |
| Cache poisoning and private responses in framework caches | WEB-63, WEB-64 | NEXT-10, NEXT-18, PY-21, GO-22 | GHSA-mcj8-r9mp-w47p, GHSA-h694-7cp9-m8p3, GHSA-3h9f-r86x-qvjx, GHSA-68rp-wp8r-4726, GHSA-35hp-hqmv-8qg8 |
| Request smuggling in servers and app proxies | WEB-62 | NET-18, GO-16 | GHSA-5rrx-jjjq-q2r5 (CVE-2025-55315), GHSA-ggv3-7p47-pfv8, GO-2026-4976 |
| CRLF in SSE fields, validators and mail headers | WEB-65, WEB-66 | NODE-18, PHP-19 | GHSA-36xv-jgw5-4q75, GHSA-8qcx-xf44-272x, GHSA-5vg9-5847-vvmq, GHSA-qpmx-3rfj-7rhv |
| Parameter and form-field parsing differentials | WEB-67 | GO-16 | GHSA-6jv3-5f52-599m, GHSA-625h-95r8-8xpm, GO-2026-4976 |
| Upload validation (MIME regex, array uploads, async filters, kept file names) | WEB-39 | NODE-16, PHP-09, JLEG-05, RAILS-16, PY-25 | GHSA-cj7v-w2c7-cp7c, GHSA-78fx-h6xr-vch4, GHSA-qvfw-j98x-7q72, GHSA-43mq-6xmg-29vm, GHSA-wp53-j4wj-2cfg |
| Server-side media processing with request-chosen transforms | WEB-128 | NEXT-21, RAILS-15, PY-18 | GHSA-xr9x-r78c-5hrm, GHSA-vcvr-r3jv-pc5j, GHSA-wvqv-fj8w-qmhm |
| Static resource traversal and filesystem escapes | WEB-38, WEB-103 | JAVA-16, GO-06, NODE-06, NET-22 | GHSA-g5vr-rgqm-vf78, GHSA-9xrj-h377-fr87, GO-2026-4403 |
| Exposure: dev servers, `register_argc_argv`, writable DefaultServlet, browsable renderers, `Rack::Static` | WEB-43 | NEXT-22, PHP-20, PHPX-28, JLEG-22, PY-23, RAILS-20 | GHSA-3h52-269p-cp9r, GHSA-gv7v-rgg6-548h, GHSA-83qj-6fr2-vhqg, GHSA-g47c-3xmw-q6m2, GHSA-7wqh-767x-r66v |
| XSS through escaper and helper bypasses; request-derived CSP nonces | WEB-29, WEB-31 | GO-07, JAVA-21, RAILS-06, NEXT-19 | GO-2026-4603, GHSA-3chg-m5w7-qfv5, GHSA-89vf-4333-qx8v, GHSA-ffhc-5mcf-pf4q |
| Open redirects in framework helpers | WEB-17 | NEXT-26, JAVA-17, JLEG-02 | GHSA-2j2x-hqr9-3h42, GHSA-x2r2-rvhq-2mqv, GHSA-h3qp-gqrc-q736, GHSA-jp94-3292-c3xv |
| Body/decompression limits and route ReDoS | WEB-54, WEB-96 | NODE-12, NODE-17, NODE-23, GO-13, GO-21 | GHSA-v422-hmwv-36x6, GHSA-rhx6-c78j-4q9w, GHSA-h7wr-284f-5qvc |
| Webhook bridges that never verify, request-chosen HMAC algorithm | WEB-50 | PHPX-13 | GHSA-rrj9-5q2j-4gvr |
| Log injection and log integrity | WEB-123, WEB-56 | JLEG-13, JLEG-25 | GHSA-76r7-hhxj-r776, GHSA-445c-vh5m-36rj |
| WordPress plugin AJAX/REST patterns (no core GHSA in the window) | WEB-05, WEB-20, WEB-04 | PHPX-17 – PHPX-22 | vendor advisory databases |
| Pure parser/memory DoS (aggregated per framework) | WEB-54, WEB-55 | — | e.g. GHSA-wqch-xfxh-vrr4, GHSA-27c6-mcxv-x3fh |

## Other rule collections

Mapped by class. SecurityList is unlicensed: only its directory names and public CVE ids appear here. Semgrep and CodeQL rows follow the categories of the public registries rather than individual rule ids.

### cloudflare/skills security-audit

| Source section | Class | Status | WEB ids / reason |
|---|---|---|---|
| ATTACK-CLASSES | Injection: direct sinks | covered | WEB-17, WEB-20–29, WEB-38, WEB-41 |
| ATTACK-CLASSES | Injection: second-order; field names, keys and headers as injection | covered | WEB-125, WEB-21, WEB-106 |
| ATTACK-CLASSES | Injection into logs, caches, search indexes, analytics | partial | WEB-123 (logs), WEB-65 (cache keys), WEB-104; missing: search-engine query-string injection (Lucene/`query_string`) — P3 advice |
| ATTACK-CLASSES | Path traversal incl. symlink, encoded, null byte | covered | WEB-38, WEB-103 |
| ATTACK-CLASSES | SSRF incl. redirects, DNS rebinding, parser differentials | covered | WEB-37, WEB-100 |
| ATTACK-CLASSES | Temp files; file TOCTOU | covered | WEB-126, WEB-97 |
| ATTACK-CLASSES | Crypto: RNG, hardcoded secrets, timing, misuse, KDF | covered | WEB-19, WEB-42, WEB-45, WEB-46, WEB-47 |
| ATTACK-CLASSES | Crypto failure falls back to no crypto | covered | WEB-93 |
| ATTACK-CLASSES | Logic: state machine and partial-failure rollback | covered | WEB-52 |
| ATTACK-CLASSES | Logic: business races | covered | WEB-49 |
| ATTACK-CLASSES | Logic: numeric and type coercion | covered | WEB-53, WEB-101 |
| ATTACK-CLASSES | Logic: implicit trust in stored/config/plugin data | covered | WEB-125, WEB-61 |
| ATTACK-CLASSES | Logic: expiry boundaries, timezone, clock skew | covered | WEB-51, WEB-52 |
| ATTACK-CLASSES | Logic: default/fallback posture | covered | WEB-93, WEB-44 |
| ATTACK-CLASSES | Feature abuse: export/backup exfiltration | covered | WEB-06, WEB-87 |
| ATTACK-CLASSES | Feature abuse: import/restore as injection | covered | WEB-90 |
| ATTACK-CLASSES | Feature abuse: search/filter/sort oracle | covered | WEB-89 |
| ATTACK-CLASSES | Enumeration via side effects | covered | WEB-16, WEB-89 |
| ATTACK-CLASSES | Preview/draft/staging leakage | covered | WEB-87, WEB-64 |
| ATTACK-CLASSES | Notification/webhook URL as SSRF | covered | WEB-37 |
| ATTACK-CLASSES | Chains (multi-step, cross-component, scope growth) | excluded | methodology; SKILL.md review flow and per-domain sections |
| ATTACK-CLASSES | Wildcard agent prompts | excluded | methodology |
| ATTACK-CLASSES | "Obvious things" checklist | covered | WEB-13, WEB-17, WEB-31, WEB-35, WEB-42–44, WEB-121 |
| WEB-PROTOCOL-AND-AUTH | Request framing / desync | covered | WEB-62 |
| WEB-PROTOCOL-AND-AUTH | Cache poisoning | covered | WEB-63 |
| WEB-PROTOCOL-AND-AUTH | Cache deception / private-response caching | covered | WEB-64 |
| WEB-PROTOCOL-AND-AUTH | Host and forwarded-header trust | covered | WEB-18, WEB-15 |
| WEB-PROTOCOL-AND-AUTH | Response-header injection | covered | WEB-65 |
| WEB-PROTOCOL-AND-AUTH | Ordinary CSRF incl. method override, login CSRF | covered | WEB-34 |
| WEB-PROTOCOL-AND-AUTH | Session fixation/invalidation incl. impersonation, account switch, WebSocket state | partial | WEB-12, WEB-36, WEB-83; missing: admin impersonation sessions (separation, end on exit) — P3 advice |
| WEB-PROTOCOL-AND-AUTH | Cookie scope, transport, sibling shadowing | covered | WEB-68, WEB-13 |
| WEB-PROTOCOL-AND-AUTH | JWT verification and claim binding | covered | WEB-08, WEB-09, WEB-11 |
| WEB-PROTOCOL-AND-AUTH | OAuth/OIDC binding incl. IdP mix-up, account-link routes | covered | WEB-14 |
| WEB-PROTOCOL-AND-AUTH | SAML signed-object binding | covered | WEB-75 |
| WEB-PROTOCOL-AND-AUTH | MFA enrollment and downgrade | covered | WEB-76 |
| WEB-PROTOCOL-AND-AUTH | Step-up binding | covered | WEB-77 |
| WEB-PROTOCOL-AND-AUTH | WebAuthn/passkey | covered | WEB-78 |
| WEB-PROTOCOL-AND-AUTH | Account linking and identity collision | covered | WEB-14, WEB-85, WEB-99 |
| WEB-PROTOCOL-AND-AUTH | Password reset and broader recovery | covered | WEB-15, WEB-76 |
| WEB-PROTOCOL-AND-AUTH | API-key scope, publishable vs secret | covered | WEB-79 |
| WEB-PROTOCOL-AND-AUTH | API-key exposure | covered | WEB-19, WEB-33, WEB-56 |
| WEB-PROTOCOL-AND-AUTH | mTLS peer and application identity | covered | WEB-80 |
| WEB-PROTOCOL-AND-AUTH | Certificate lifecycle fallback | covered | WEB-80 |
| CLIENT-SIDE | DOM XSS sources | covered | WEB-29 |
| CLIENT-SIDE | DOM clobbering | covered | WEB-115 |
| CLIENT-SIDE | Prototype pollution + gadget | covered | WEB-28 |
| CLIENT-SIDE | postMessage origin and source | covered | WEB-32 |
| CLIENT-SIDE | Cross-site WebSocket | covered | WEB-36 |
| CLIENT-SIDE | Credentialed CORS | covered | WEB-35 |
| CLIENT-SIDE | Service-worker scope takeover | covered | WEB-116 |
| CLIENT-SIDE | Service-worker cache identity confusion | covered | WEB-116 |
| CLIENT-SIDE | Browser-storage stale authorization | covered | WEB-116 |
| CLIENT-SIDE | Storage events / BroadcastChannel confusion | covered | WEB-116 |
| CLIENT-SIDE | XS-Leaks | covered | WEB-117 |
| CLIENT-SIDE | Window/opener disclosure | covered | WEB-119 |
| CLIENT-SIDE | Clickjacking | covered | WEB-118 |
| CLIENT-SIDE | Client navigation confusion | covered | WEB-30 |
| DATA-ISOLATION | Missing tenant/owner enforcement | covered | WEB-02, WEB-03 |
| DATA-ISOLATION | Composite-key/namespace collision | covered | WEB-86 |
| DATA-ISOLATION | Policy vs query disagreement (RLS vs service clients) | covered | WEB-03 |
| DATA-ISOLATION | Blob/signed-reference overreach | covered | WEB-57, WEB-87 |
| DATA-ISOLATION | Search/cache/index ACL drift | covered | WEB-87 |
| DATA-ISOLATION | Analytics/logs as alternate readers | covered | WEB-56 |
| DATA-ISOLATION | Enumeration/aggregate oracles | covered | WEB-89 |
| DATA-ISOLATION | Export/backup scope expansion | covered | WEB-06, WEB-87, WEB-88 |
| DATA-ISOLATION | Import/restore authority expansion | covered | WEB-90 |
| DATA-ISOLATION | Migration default/ownership confusion | covered | WEB-03 (legacy rows with NULL tenant/owner) |
| DATA-ISOLATION | Backup/replication boundary drift | excluded | hosted infrastructure; owner validation |
| DATA-ISOLATION | Soft delete, tombstones, handle re-registration | covered | WEB-88 |
| DATA-ISOLATION | Stale authorization and derived copies after removal | covered | WEB-83, WEB-87 |
| DATA-ISOLATION | Retention / queued work after deletion | covered | WEB-97, WEB-88 |
| DATA-ISOLATION | Restore reintroduces invalid state | covered | WEB-88, WEB-90 |
| CLOUD-AND-DEPLOYMENT | Workload identity overreach | covered | WEB-58 |
| CLOUD-AND-DEPLOYMENT | Cross-account/tenant role confusion | covered | WEB-58, WEB-122 |
| CLOUD-AND-DEPLOYMENT | App authorization delegated to cloud tags/labels | partial | WEB-58; missing: tag/label-based authorization in app code — rare, P3 advice |
| CLOUD-AND-DEPLOYMENT | Management-plane reachability | covered | WEB-43, WEB-58 |
| CLOUD-AND-DEPLOYMENT | Trusted-proxy/mesh identity bypass | covered | WEB-18, WEB-80 |
| CLOUD-AND-DEPLOYMENT | Metadata/internal reachability | covered | WEB-37 |
| CLOUD-AND-DEPLOYMENT | Host/control-plane capability | covered | WEB-59 |
| CLOUD-AND-DEPLOYMENT | Admission/policy inconsistency | excluded | Kubernetes platform review, not app code |
| CLOUD-AND-DEPLOYMENT | Security-control precedence drift (env overrides) | covered | WEB-44, WEB-93 |
| CLOUD-AND-DEPLOYMENT | Secret exposure across workloads | covered | WEB-59 |
| CLOUD-AND-DEPLOYMENT | Credential renewal/outage fallback | covered | WEB-80, WEB-93 |
| CLOUD-AND-DEPLOYMENT | Object/signed-URL policy | covered | WEB-57 |
| CLOUD-AND-DEPLOYMENT | Event-source identity (S3/SNS/Pub/Sub push) | covered | WEB-73 |
| CLOUD-AND-DEPLOYMENT | Edge/runtime boundary mismatch | covered | WEB-102, NEXT-02 |
| RESOURCE-EXHAUSTION | Super-linear parsing / ReDoS | covered | WEB-96 |
| RESOURCE-EXHAUSTION | Decompression/representation amplification | covered | WEB-40, WEB-96 |
| RESOURCE-EXHAUSTION | DB/downstream query amplification | partial | WEB-54, WEB-70; missing: per-request fan-out/N+1 amplification — P3 advice |
| RESOURCE-EXHAUSTION | Unbounded buffering/cardinality | covered | WEB-54 |
| RESOURCE-EXHAUSTION | FD/handle/temp leaks | excluded | low web value |
| RESOURCE-EXHAUSTION | Detached work after cancellation | covered | WEB-97 |
| RESOURCE-EXHAUSTION | Pre-auth work imbalance | covered | WEB-95 |
| RESOURCE-EXHAUSTION | Quota accounting scope/reset | covered | WEB-54 |
| RESOURCE-EXHAUSTION | Worker/pool starvation | covered | WEB-95, WEB-54 |
| RESOURCE-EXHAUSTION | Reachable fatal error | covered | WEB-98 |
| RESOURCE-EXHAUSTION | Retry storm / fail-open amplification | partial | WEB-93; missing: retry amplification — operational, P3 advice |
| RESOURCE-EXHAUSTION | Poison record / head-of-line blocking | partial | WEB-73 (DLQ), WEB-98 (crash on decode); missing: head-of-line blocking — operational, P3 advice |
| RESOURCE-EXHAUSTION | Unsafe recovery/capacity rollback | excluded | operations |
| PROTOCOLS-RPC | Message boundary/canonicalization | covered | WEB-67, WEB-100, WEB-101 |
| PROTOCOLS-RPC | Union/enum/default confusion | covered | WEB-73 (protobuf zero values), WEB-101 |
| PROTOCOLS-RPC | Envelope vs payload identity | covered | WEB-74 |
| PROTOCOLS-RPC | Interceptor/method-path inconsistency | covered | WEB-71 |
| PROTOCOLS-RPC | Peer identity → principal | covered | WEB-80 |
| PROTOCOLS-RPC | Per-item and streaming authorization | covered | WEB-71, WEB-70, WEB-36 |
| PROTOCOLS-RPC | Callback/reply correlation | excluded | rare in web apps (RPC reply-queue correlation); P3 advice |
| PROTOCOLS-RPC | Topic/routing-key/subscription scope | covered | WEB-73 |
| PROTOCOLS-RPC | DLQ/retry/diagnostic disclosure | covered | WEB-73 |
| PROTOCOLS-RPC | Untrusted producer as control plane | covered | WEB-73 |
| PROTOCOLS-RPC | Duplicate delivery idempotency | covered | WEB-51, WEB-73 |
| PROTOCOLS-RPC | Out-of-order/stale messages | covered | WEB-73 |
| PROTOCOLS-RPC | Ack/commit ordering, partial multi-consumer transitions | partial | WEB-52, WEB-49; missing: ack-before-commit ordering — P3 advice |
| SUPPLY-CHAIN-AND-RELEASE | Dependency source/namespace confusion | covered | WEB-55 |
| SUPPLY-CHAIN-AND-RELEASE | Mutable/unbound build inputs | covered | WEB-55, WEB-122 (actions pinned by SHA) |
| SUPPLY-CHAIN-AND-RELEASE | Generated-source provenance | excluded | build engineering |
| SUPPLY-CHAIN-AND-RELEASE | Build-context inclusion | covered | WEB-59 |
| SUPPLY-CHAIN-AND-RELEASE | Untrusted code in a privileged workflow | covered | WEB-122 |
| SUPPLY-CHAIN-AND-RELEASE | Workflow expression/command injection | covered | WEB-122 |
| SUPPLY-CHAIN-AND-RELEASE | CI cache/artifact trust mixing | covered | WEB-122 |
| SUPPLY-CHAIN-AND-RELEASE | Automation identity overreach | covered | WEB-122 |
| SUPPLY-CHAIN-AND-RELEASE | Release promotion/signing/update metadata | excluded | release engineering |
| SUPPLY-CHAIN-AND-RELEASE | Plugin/extension trust expansion | partial | WEB-111, WEB-112, WEB-25 (loading code from user-chosen names); missing: plugin permission models — product-specific, P3 advice |
| AI-AND-LLM | all | excluded | sec-ai-llm pack |
| MEMORY-SAFETY-AND-BINARY | all | excluded | native code |
| DESKTOP-MOBILE-AND-LOCAL-IPC | all | excluded | sec-mobile pack |
| SKILL/RECON/HUNTING/VALIDATION | methodology | excluded | methodology; SKILL.md |

### pentest-ai agents

| Source section | Class | Status | WEB ids / reason |
|---|---|---|---|
| api-security | API1 BOLA | covered | WEB-02 |
| api-security | API2 broken auth / MFA bypass | covered | WEB-08–16, WEB-76 |
| api-security | API3 property-level authorization | covered | WEB-04, WEB-07 |
| api-security | API4 resource consumption | covered | WEB-54, WEB-96 |
| api-security | API5 BFLA incl. HTTP method tampering | covered | WEB-05, WEB-102 |
| api-security | API6 sensitive business flows | covered | WEB-48–52, WEB-94 |
| api-security | API7 SSRF incl. protocol smuggling | covered | WEB-37 |
| api-security | API8 misconfiguration | covered | WEB-35, WEB-43, WEB-44 |
| api-security | API9 inventory (shadow/deprecated versions) | covered | WEB-72 |
| api-security | API10 unsafe consumption of third-party APIs | covered | WEB-125 |
| api-security | JWT attacks incl. embedded JWK | covered | WEB-09, WEB-10 |
| api-security | OAuth: interception, PKCE, redirect_uri, scope escalation | partial | WEB-14, WEB-79, WEB-81; missing: scope widened at refresh — P3 advice |
| api-security | OIDC nonce/issuer | covered | WEB-14 |
| api-security | API key in URL, scope, rotation | covered | WEB-19, WEB-79 |
| api-security | Session entropy, fixation, logout | covered | WEB-12 |
| api-security | Discovery: Swagger/WSDL exposure | covered | WEB-43 |
| api-security | GraphQL abuse | covered | WEB-70 |
| bizlogic-hunter §1 | Price, quantity, currency, coupons, gift cards | covered | WEB-48, WEB-53, WEB-94 |
| bizlogic-hunter §2 | Auth flow skips, MFA token reuse, remember-me after reset, lockout by casing | covered | WEB-52, WEB-76, WEB-82, WEB-16 |
| bizlogic-hunter §3 | Role change takes effect; disabled accounts keep API access | covered | WEB-83 |
| bizlogic-hunter §3 | Free tier → premium feature | covered | WEB-05 (entitlements enforced only in the client) |
| bizlogic-hunter §3 | API vs UI parity; email change keeps permissions | covered | WEB-71, WEB-85 |
| bizlogic-hunter §4 | Workflow skip/replay; cancel reversal | covered | WEB-52, WEB-49 |
| bizlogic-hunter §5 | Races | covered | WEB-49 |
| bizlogic-hunter §6 | Business-rule validation, Unicode, null bytes, client-only checks | covered | WEB-48, WEB-53, WEB-99, WEB-38 |
| bizlogic-hunter §7 | Referral loops, refunded points, trial re-registration | covered | WEB-94 |
| bizlogic-hunter §7 | Notification spam | covered | WEB-54 |
| bizlogic-hunter §8 | REST vs GraphQL parity; per-IP limits | covered | WEB-71, WEB-06, WEB-18 |
| code-auditor | Header and log injection | covered | WEB-65, WEB-123 |
| poc-validator | Web rows (SQLi, XSS, SSRF, IDOR, traversal, cmd, upload, auth bypass, CSRF) | covered | WEB-02, WEB-05, WEB-08, WEB-20, WEB-23, WEB-29, WEB-34, WEB-37–39 |
| poc-validator | Cloud rows (default creds, CVEs, S3, IAM, metadata, SGs) | covered | WEB-37, WEB-44, WEB-55, WEB-57, WEB-58 |
| poc-validator | Network/AD rows | excluded | network and AD, out of scope |
| poc-validator | False-positive heuristics | excluded | methodology (SKILL.md) |
| fix-verifier | Fake-fix patterns | excluded | methodology |
| exploit-chainer | Chain types/scoring | excluded | methodology |
| threat-modeler | Repudiation: no audit trail | covered | WEB-123 |
| threat-modeler | Microservices: sidecar/gateway bypass (discovery poisoning is infra) | covered | WEB-18, WEB-80 |
| cicd-redteam / supply-chain-auditor | CI pipeline attacks | covered | WEB-122 |
| other agents | C2, phishing, AD, wireless, IoT, SCADA | excluded | out of scope |

### FullHouse (12 code audit, 34 API security)

| Source section | Class | Status | WEB ids / reason |
|---|---|---|---|
| 12 Java §1 | MyBatis `${}` | covered | WEB-20, JLEG-16 |
| 12 Java §2 | SpEL, Actuator, `permitAll` | covered | WEB-25, WEB-43, WEB-05 |
| 12 Java §2 | JPA `:#{#name}` labelled as SQLi | covered | WEB-20 (the source's example is wrong and was not adopted) |
| 12 Java §3 | Struts2 OGNL, `redirect:`, DMI | covered | WEB-109, WEB-111, WEB-17, JLEG-01–04 |
| 12 Java §4 | readObject, Fastjson, Jackson typing, XStream, SnakeYAML | covered | WEB-41, JLEG-11, JLEG-14 |
| 12 Java §5 | JDBC URL `autoDeserialize` | covered | WEB-110 |
| 12 Java §6 | JNDI lookup | covered | WEB-107 |
| 12 Java §7 | Grep seeds (`fromXML`, `parseObject`, `transferTo`) | covered | WEB-41, WEB-39 |
| 12 PHP §2 | `pcntl_exec`, `popen`, `proc_open`, backticks | partial | WEB-23 (sink class); missing: these seed names — WEB-23 is sink-class based, low risk |
| 12 PHP §2 | Callbacks: `call_user_func`, `array_map`, `create_function`, `assert` | covered | WEB-111, PHPX-27 |
| 12 PHP §2 | `readfile`/`file()`/`unlink` sinks | partial | WEB-38 (sink class); missing: these seed names |
| 12 PHP §3 | POP chain magic methods | covered | WEB-41, PHPX-26 |
| 12 PHP §5 | ThinkPHP `where()`, `{php}`; Yii `createCommand` | covered | WEB-106, WEB-20, PHPX-03, PHPX-04 |
| 12 PHP §1 | LFI/RFI | covered | WEB-112 |
| 12 Python §1 | Django `ALLOWED_HOSTS=['*']` | covered | WEB-18 |
| 12 Python §2 | `os.popen`, `Popen(shell=True)` | covered | WEB-23 |
| 12 Python §5 | MongoEngine operator injection | covered | WEB-22 |
| 12 JS §2 | `constructor.prototype` | covered | WEB-28 |
| 12 JS §3 | DOM clobbering, CSTI | covered | WEB-115 |
| 12 JS §7 | `insertAdjacentHTML`, `outerHTML`, string timers | covered | WEB-29 |
| 12 Go §2 | `syscall.Exec` | partial | WEB-23 (sink class); missing: seed name |
| 12 Go §4 | `net.Dial` raw-socket SSRF | covered | WEB-37 |
| 12 Go §5 | `encoding/gob` from untrusted source | partial | WEB-41, WEB-98; missing: gob named (DoS-level only) |
| 12 Go §8 | Log injection | covered | WEB-123 |
| 12 Go §9 | pprof | covered | WEB-43, GO-12 |
| 34 API §1 | GraphQL | covered | WEB-70 |
| 34 API §3 | API key management | covered | WEB-19 |
| 02/03 web folders | Titles only (SQLi, XSS, SSRF, cmd, auth bypass, inclusion) | covered | WEB-05, WEB-20, WEB-23, WEB-29, WEB-37, WEB-112 |

### SecurityList (names and ids only)

| Source section | Class | Status | WEB ids / reason |
|---|---|---|---|
| JavaVulType/Expression | EL, SpEL, OGNL, Thymeleaf, FreeMarker, Velocity, ScriptEngine | covered | WEB-24, WEB-25 |
| JavaVulType/JDBC | MySQL, H2 `INIT`, DB2 driver properties | covered | WEB-110 |
| JavaVulType/XXE | DOM/SAX/JDOM/dom4j parsers | covered | WEB-27 |
| JavaVulType/sink classes | Runtime, ProcessBuilder, ELProcessor, MVEL, gadget classes | partial | WEB-23, WEB-25, WEB-41; gadget classes deliberately not listed (pack rule: no gadget chains) |
| Go Security | Go SSTI | covered | WEB-24 |
| Struts2 | S2-001 … S2-053 | covered | JLEG-01–05 (WEB-25, WEB-109, WEB-111, WEB-17, WEB-39) |
| Java_OA/RuoYi | Thymeleaf fragments, scheduled-task `invokeTarget`, SQLi, download, Fastjson, Shiro | covered | JLEG-15, JLEG-17, JLEG-18, JLEG-11, JLEG-06 |
| Java_OA/xstream | XStream CVE series | covered | WEB-41, JLEG-14 |
| Java_OA/Nacos | CVE-2021-29441, default identity key | covered | WEB-18, WEB-10 |
| Java_OA/TeamCity | CVE-2024-27198/27199 | covered | WEB-102 |
| Java_OA/Nexus | EL injection CVEs | covered | WEB-25 |
| Java_OA/other OA products | login bypass, upload, read, SQLi, deserialization | excluded | product-specific; classes covered generically |
| Server/Tomcat | CVE-2017-12615, CVE-2019-0232, CVE-2020-1938 | covered | JLEG-22, JLEG-23 (config side); server CVEs themselves are WEB-55 |
| Server/Nginx | CVE-2013-4547, CVE-2017-7529 | excluded | server CVEs (WEB-55); `alias` config is WEB-38 |
| Server/Jetty | CVE-2021-28164, CVE-2021-34429 | covered | WEB-102 |
| Server/Weblogic, JBoss, TongWeb | T3/IIOP, consoles | excluded | server CVEs |
| Other_OA/ThinkPHP | aggregate/exp SQLi, controller reflection, Request var overwrite, lang-pack include, `/e`, POP | covered | PHPX-01–05, WEB-106, WEB-111, WEB-112, WEB-113, WEB-41 |
| Other_OA/ThinkPHP auth | route whitelist middleware | covered | PHPX-02 |
| Other_OA/Zentao etc. | captcha-session bypass, stacked SQLi | covered | WEB-05, WEB-20 (generic) |
| Database | H2 console, Druid, Solr, ES, CouchDB, InfluxDB | covered | WEB-43 (embedded consoles), WEB-55 |
| Spring CVEs | CVE-2022-22947, CVE-2022-22963, CVE-2017-8046, CVE-2018-1273 | covered | WEB-25, WEB-55, JAVA-10 |

### Semgrep registry / CodeQL

| Source section | Class | Status | WEB ids / reason |
|---|---|---|---|
| CodeQL all | SQL/cmd/code/XSS/path/SSRF/XXE/LDAP/XPath/deser/redirect/NoSQL/template | covered | WEB-17, WEB-20–30, WEB-37, WEB-38, WEB-41 |
| CodeQL CWE-117 | Log injection | covered | WEB-123 |
| CodeQL CWE-113 / Semgrep | Response splitting | covered | WEB-65 |
| CodeQL CWE-640 | Host header in email links | covered | WEB-15, WEB-18 |
| CodeQL CWE-020 | Incomplete URL/host sanitization, missing anchors, Rails `^$` | covered | WEB-105 |
| CodeQL CWE-116 | Incomplete multi-char sanitization, bad tag filters | covered | WEB-105, WEB-29 |
| CodeQL CWE-134 / Semgrep | Tainted format string | covered | WEB-114 |
| CodeQL CWE-073 | Template object injection (`res.render(view, req.body)`) | covered | WEB-24 |
| CodeQL CWE-094/470 / Semgrep | Unsafe reflection, `constantize`, tainted callables | covered | WEB-111 |
| CodeQL CWE-754/400 | Unvalidated dynamic method call, remote property injection | covered | WEB-28, WEB-111 |
| CodeQL CWE-843 | Type confusion through parameter tampering | covered | WEB-101 |
| CodeQL CWE-178 | Case-sensitive middleware path | covered | WEB-102 |
| CodeQL CWE-176 | Unicode bypass of validation | covered | WEB-99 |
| CodeQL CWE-552 | Unsafe forward/dispatch (WEB-INF) | covered | WEB-38 |
| CodeQL CWE-501 | Trust boundary violation | covered | WEB-01 |
| CodeQL CWE-091 / Semgrep | XSLT injection | covered | WEB-27 |
| CodeQL CWE-776 / Semgrep | XML bomb | covered | WEB-96 |
| CodeQL CWE-377/732 | Insecure temp file, weak permissions | covered | WEB-126 |
| CodeQL CWE-200 / Semgrep | Static serving of project root, `.git` | covered | WEB-43 |
| CodeQL CWE-829/830 / Semgrep | Third-party script without SRI | covered | WEB-31 |
| CodeQL CWE-598 | Sensitive data in GET query | covered | WEB-19, WEB-56 |
| CodeQL CWE-295 / Semgrep | SSH host-key verification disabled | covered | WEB-47 |
| CodeQL CWE-326/327/780/1204 | Key size, broken algorithms, RSA without OAEP, static IV | covered | WEB-47 |
| CodeQL CWE-338 / Semgrep | Insecure randomness incl. `uuid1` | covered | WEB-46 |
| CodeQL CWE-347 | Missing JWT signature verification | covered | WEB-08 |
| CodeQL CWE-352 / Semgrep | CSRF protection disabled | covered | WEB-34 |
| CodeQL CWE-384 | Abandon session | covered | WEB-12 |
| CodeQL CWE-639 | IDOR | covered | WEB-02 |
| CodeQL CWE-915 / Semgrep | Mass assignment, prototype pollution | covered | WEB-04, WEB-28 |
| CodeQL CWE-190/681 | Integer overflow, incorrect conversion | covered | WEB-53 |
| CodeQL CWE-770/400 | Allocation without limits, deep objects | covered | WEB-54, WEB-96 |
| CodeQL CWE-730/1333 | ReDoS, regex injection | covered | WEB-96 |
| CodeQL CWE-016 | web.config debug/trace/ViewState MAC | covered | WEB-43, WEB-108 |
| CodeQL CWE-114 | Assembly path injection | partial | WEB-111 (name-based class loading); missing: .NET assembly load paths — rare, P3 advice |
| CodeQL CWE-200/215 | Bind-all, Flask debug, actuator | covered | WEB-43, WEB-58 |
| CodeQL CWE-1004/614/1275 | Cookie flags | covered | WEB-13, WEB-68 |
| CodeQL CWE-829/1104 | Insecure dependency resolution | covered | WEB-55 |
| CodeQL actions | Expression injection, untrusted checkout, cache poisoning, permissions | covered | WEB-122 |
| Semgrep | CSV/formula injection | covered | WEB-124 |
| Semgrep | nginx: alias traversal, h2c, header redefinition, host header, dynamic proxy | partial | WEB-38, WEB-62, WEB-65, WEB-18; missing: `add_header` inheritance dropping security headers — P3 advice |
| Semgrep | Dockerfile/compose/Kubernetes privileges | covered | WEB-59 |
| Semgrep | Terraform public buckets, open SGs, IAM `*` | covered | WEB-57, WEB-58 |
| Semgrep | Generic secrets | covered | WEB-42 |
| Semgrep | Rails render/`send_file`/`Kernel#open` | covered | WEB-112, WEB-38, WEB-23, RAILS-07, RAILS-22 |
| Semgrep | Reverse tabnabbing | covered | WEB-119 |
| Semgrep | PHP loose equality, object instantiation, `mb_ereg_replace` eval, callables | covered | WEB-101, WEB-111, PHPX-27 |
| Semgrep | .NET deserializers | covered | WEB-41, NET-14 |
| Semgrep | .NET `TokenValidationParameters` | covered | WEB-11, NET-11 |
| CodeQL PHP | not supported by CodeQL | excluded | no rules to map (Semgrep only) |

## Known remaining gaps

Every row that is not **covered**, with the reason. Partial rows say what a reviewer will not be told to look for; nothing here is an unexplained blank.

### ASVS 5.0: partial

| ASVS id | Level | What is missing and why |
|---|---|---|
| V1.2.1 | L1 | WEB-29 (HTML, attribute, script, CSS contexts), WEB-65 (header fields); missing: XML documents built by string concatenation (rare in current stacks; P3 advice) |
| V2.2.1 | L1 | WEB-48, WEB-04, WEB-101, WEB-129; missing: a generic "validate every input against business expectations" check — deliberately kept sink- and feature-specific |
| V2.2.3 | L2 | WEB-48 (currency vs amount), WEB-94 (stacking rules); missing: general cross-field consistency — P3 advice |
| V3.5.4 | L2 | WEB-39, WEB-120 (user content on a separate origin), WEB-68 (sibling subdomains); missing: separate applications (admin, docs, user app) co-hosted on one origin — architecture, P3 advice |
| V4.1.2 | L2 | WEB-121 (plaintext transport); missing: transparent HTTP→HTTPS redirects on API endpoints hiding plaintext clients — usually CDN/edge config, P3 advice |
| V5.4.3 | L2 | WEB-39 (virus scanning named in Fix only); missing as a look-for — AV scanning is an operational control, P3 advice |
| V6.2.9 | L2 | WEB-45 (silent truncation); missing: a maximum length set below 64 characters (long passphrases rejected) — P3 policy advice |
| V6.5.4 | L2 | WEB-16 (attempt caps on small-space codes), WEB-76 (low-entropy recovery codes), WEB-46; missing: an explicit 20-bit minimum for SMS/email codes — reviewers rate the space through WEB-16 instead |
| V6.5.5 | L2 | WEB-15 (reset and magic-link expiry), WEB-76 (wide TOTP windows); missing: a lifetime ceiling for SMS/email OTPs — P3 advice |
| V7.2.2 | L1 | WEB-10, WEB-19; missing: one static shared secret used as every user's session token — rare in reviewed code, P3 advice |
| V7.3.1 | L2 | WEB-11 (long-lived tokens); missing: server-side inactivity timeout — depends on documented risk decisions, P3 advice |
| V7.3.2 | L2 | WEB-81, WEB-82 (absolute lifetime for sliding refresh and remember-me), WEB-11; missing: absolute lifetime of ordinary sliding sessions — P3 advice |
| V7.6.2 | L2 | WEB-14 (login CSRF); missing: silent session creation (`prompt=none`, auto-SSO without user action) — mostly IdP config, P3 advice |
| V8.3.3 | L3 | WEB-67 (internal call with a privileged service credential), WEB-73 (principal taken from message bodies), WEB-18; missing: an explicit "downstream call uses the service's own rights instead of the caller's" check for token-exchange designs |
| V10.1.1 | L2 | WEB-13 (tokens in browser storage), WEB-14 (`client_secret` in the frontend); missing: backend-for-frontend token confinement — architecture choice, P3 advice |
| V11.3.5 | L3 | WEB-47 (CBC without MAC); missing: MAC-then-encrypt ordering — L3, P3 advice |
| V12.3.5 | L3 | WEB-80, WEB-58 (internal services without authentication), WEB-18; missing: strong mutual authentication on every intra-service hop — architecture, needs-verification |
| V13.2.5 | L2 | WEB-37 (app-level destination checks); missing: server/network egress allowlist — infra, P3 advice |
| V13.3.2 | L2 | WEB-58 (IAM least privilege); missing: secret-store access policies — infra, needs-verification |
| V16.3.2 | L2 | WEB-123 (audit trail for privileged actions); missing: logging of authorization failures — detection engineering, P3 advice |
| V16.3.3 | L2 | WEB-123; missing: logging of validation/business-logic/anti-automation bypass attempts — detection engineering, P3 advice |
| V16.3.4 | L2 | WEB-123; missing: logging of security-control failures (TLS, backend auth) — detection engineering, P3 advice |
| V16.4.2 | L2 | WEB-123 (audit rows the acting user can edit or delete); log storage protection is ops |

### ASVS 5.0: excluded, grouped by reason

| Reason | Count | Requirements (row detail in the ASVS section) |
|---|---|---|
| Generic principle; its concrete contexts are separate covered rows | 1 | V1.3.3 |
| Memory safety (native code, not a managed-language web pack) | 2 | V1.4.1, V1.4.3 |
| Process / documentation-only requirements | 41 | V2.1.1, V2.1.2, V2.1.3, V3.1.1, V3.7.5, V5.1.1, V6.1.1, V6.1.2, V6.1.3, V6.2.11, V7.1.1, V7.1.2, V7.1.3, V7.6.1, V8.1.1, V8.1.2, V8.1.3, V8.1.4, V10.4.11, V11.1.1, V11.1.2, V11.1.3, V11.1.4, V13.1.1, V13.1.2, V13.1.3, V13.1.4, V13.2.6, V13.3.4, V14.1.1, V14.1.2, V14.2.4, V14.2.7, V15.1.1, V15.1.2, V15.1.3, V15.1.4, V15.1.5, V15.2.5, V16.1.1, V16.2.3 |
| L3 hardening or design choices left to P3 advice | 24 | V2.3.5, V2.4.2, V3.3.5, V3.4.7, V4.1.5, V4.2.5, V5.2.4, V6.5.8, V6.6.4, V8.2.4, V10.2.3, V10.3.5, V10.4.12, V10.4.13, V10.4.14, V10.4.15, V10.4.16, V10.6.2, V11.2.2, V11.5.2, V11.7.2, V13.4.6, V15.4.3, V15.4.4 |
| Obsolete technology (Flash/ActiveX); outdated JS libraries are WEB-55 | 1 | V3.7.1 |
| Feature presence or UX, not a vulnerability pattern | 13 | V3.7.3, V6.2.2, V6.2.6, V6.2.7, V6.3.5, V6.4.5, V6.5.6, V7.4.4, V7.4.5, V7.5.2, V10.4.9, V10.7.2, V10.7.3 |
| Infrastructure / operations outside application code | 12 | V3.7.4, V6.7.1, V8.4.2, V11.6.2, V11.7.1, V12.1.4, V12.1.5, V12.2.2, V13.3.3, V16.2.2, V16.2.4, V16.4.3 |
| Product policy decisions | 3 | V6.2.10, V6.3.3, V6.3.6 |
| Another pack (biometrics: sec-mobile) | 1 | V6.5.7 |
| WebRTC infrastructure (candidate for a separate RTC pack) | 12 | V17.1.1, V17.1.2, V17.2.1, V17.2.2, V17.2.3, V17.2.4, V17.2.5, V17.2.6, V17.2.7, V17.2.8, V17.3.1, V17.3.2 |

### CWE Top 25

- CWE-787 Out-of-bounds Write: excluded — memory safety, not web
- CWE-416 Use After Free: excluded — memory safety, not web
- CWE-125 Out-of-bounds Read: excluded — memory safety, not web
- CWE-120 Classic Buffer Overflow: excluded — memory safety, not web
- CWE-476 NULL Pointer Dereference: excluded — memory safety, not web (Go nil-map/panic crashes are WEB-98)
- CWE-121 Stack-based Buffer Overflow: excluded — memory safety, not web
- CWE-122 Heap-based Buffer Overflow: excluded — memory safety, not web
- CWE-119 Improper Restriction of Operations within Memory Buffer: excluded — memory safety, not web

### PortSwigger Academy

- 36 Access control › data leakage in redirect: partial — WEB-05 finds the missing check; missing: "redirect without return" (execution after redirect) is not named
- 97 DOM › document.domain manipulation: excluded — setter disabled by default in current browsers
- 101 DOM › Ajax header, local file path, client-side SQL/XPath/JSON injection, storage, DOM-data, DoS: partial — WEB-29 (storage sources), WEB-30 (`setRequestHeader`, cookies); missing: client-side SQL/XPath/JSON injection, local file-path and DOM-data manipulation — rare in current apps, P3 advice
- 111 Web LLM attacks: excluded — sec-ai-llm pack
- 125 Host header › connection-state attacks: excluded — reverse-proxy implementation behaviour
- 149 Essential skills › obfuscating with encodings: excluded — testing technique; sink-based review is encoding-agnostic
- 150 Essential skills › Burp Scanner: excluded — tool skill

### PortSwigger Top 10

- 2023-7 Hacking Microsoft Teams (Electron chain): excluded — desktop/Electron, no pack
- 2024-1 Confusion attacks in Apache httpd: excluded — web-server implementation; patching is WEB-55
- 2024-2 SQLi smuggling at the protocol level: excluded — DB driver/protocol bug; patching is WEB-55
- 2024-7 PDF.js arbitrary JS (CVE-2024-4367): partial — WEB-55 (version); missing: render user-supplied documents in patched viewers on an isolated origin — P3 advice

### Framework advisories

- GHSA-pj86-cfqh-vqx6 (Express `req.query`): withdrawn advisory, nothing to map.

### cloudflare security-audit

- ATTACK-CLASSES › Injection into logs, caches, search indexes, analytics: partial — WEB-123 (logs), WEB-65 (cache keys), WEB-104; missing: search-engine query-string injection (Lucene/`query_string`) — P3 advice
- ATTACK-CLASSES › Chains (multi-step, cross-component, scope growth): excluded — methodology; SKILL.md review flow and per-domain sections
- ATTACK-CLASSES › Wildcard agent prompts: excluded — methodology
- WEB-PROTOCOL-AND-AUTH › Session fixation/invalidation incl. impersonation, account switch, WebSocket state: partial — WEB-12, WEB-36, WEB-83; missing: admin impersonation sessions (separation, end on exit) — P3 advice
- DATA-ISOLATION › Backup/replication boundary drift: excluded — hosted infrastructure; owner validation
- CLOUD-AND-DEPLOYMENT › App authorization delegated to cloud tags/labels: partial — WEB-58; missing: tag/label-based authorization in app code — rare, P3 advice
- CLOUD-AND-DEPLOYMENT › Admission/policy inconsistency: excluded — Kubernetes platform review, not app code
- RESOURCE-EXHAUSTION › DB/downstream query amplification: partial — WEB-54, WEB-70; missing: per-request fan-out/N+1 amplification — P3 advice
- RESOURCE-EXHAUSTION › FD/handle/temp leaks: excluded — low web value
- RESOURCE-EXHAUSTION › Retry storm / fail-open amplification: partial — WEB-93; missing: retry amplification — operational, P3 advice
- RESOURCE-EXHAUSTION › Poison record / head-of-line blocking: partial — WEB-73 (DLQ), WEB-98 (crash on decode); missing: head-of-line blocking — operational, P3 advice
- RESOURCE-EXHAUSTION › Unsafe recovery/capacity rollback: excluded — operations
- PROTOCOLS-RPC › Callback/reply correlation: excluded — rare in web apps (RPC reply-queue correlation); P3 advice
- PROTOCOLS-RPC › Ack/commit ordering, partial multi-consumer transitions: partial — WEB-52, WEB-49; missing: ack-before-commit ordering — P3 advice
- SUPPLY-CHAIN-AND-RELEASE › Generated-source provenance: excluded — build engineering
- SUPPLY-CHAIN-AND-RELEASE › Release promotion/signing/update metadata: excluded — release engineering
- SUPPLY-CHAIN-AND-RELEASE › Plugin/extension trust expansion: partial — WEB-111, WEB-112, WEB-25 (loading code from user-chosen names); missing: plugin permission models — product-specific, P3 advice
- AI-AND-LLM › all: excluded — sec-ai-llm pack
- MEMORY-SAFETY-AND-BINARY › all: excluded — native code
- DESKTOP-MOBILE-AND-LOCAL-IPC › all: excluded — sec-mobile pack
- SKILL/RECON/HUNTING/VALIDATION › methodology: excluded — methodology; SKILL.md

### pentest-ai

- api-security › OAuth: interception, PKCE, redirect_uri, scope escalation: partial — WEB-14, WEB-79, WEB-81; missing: scope widened at refresh — P3 advice
- poc-validator › Network/AD rows: excluded — network and AD, out of scope
- poc-validator › False-positive heuristics: excluded — methodology (SKILL.md)
- fix-verifier › Fake-fix patterns: excluded — methodology
- exploit-chainer › Chain types/scoring: excluded — methodology
- other agents › C2, phishing, AD, wireless, IoT, SCADA: excluded — out of scope

### FullHouse

- 12 PHP §2 › `pcntl_exec`, `popen`, `proc_open`, backticks: partial — WEB-23 (sink class); missing: these seed names — WEB-23 is sink-class based, low risk
- 12 PHP §2 › `readfile`/`file()`/`unlink` sinks: partial — WEB-38 (sink class); missing: these seed names
- 12 Go §2 › `syscall.Exec`: partial — WEB-23 (sink class); missing: seed name
- 12 Go §5 › `encoding/gob` from untrusted source: partial — WEB-41, WEB-98; missing: gob named (DoS-level only)

### SecurityList

- JavaVulType/sink classes › Runtime, ProcessBuilder, ELProcessor, MVEL, gadget classes: partial — WEB-23, WEB-25, WEB-41; gadget classes deliberately not listed (pack rule: no gadget chains)
- Java_OA/other OA products › login bypass, upload, read, SQLi, deserialization: excluded — product-specific; classes covered generically
- Server/Nginx › CVE-2013-4547, CVE-2017-7529: excluded — server CVEs (WEB-55); `alias` config is WEB-38
- Server/Weblogic, JBoss, TongWeb › T3/IIOP, consoles: excluded — server CVEs

### Semgrep / CodeQL

- CodeQL CWE-114 › Assembly path injection: partial — WEB-111 (name-based class loading); missing: .NET assembly load paths — rare, P3 advice
- Semgrep › nginx: alias traversal, h2c, header redefinition, host header, dynamic proxy: partial — WEB-38, WEB-62, WEB-65, WEB-18; missing: `add_header` inheritance dropping security headers — P3 advice
- CodeQL PHP › not supported by CodeQL: excluded — no rules to map (Semgrep only)
