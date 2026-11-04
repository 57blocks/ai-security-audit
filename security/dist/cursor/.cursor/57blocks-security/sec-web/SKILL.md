---
name: sec-web
description: >-
  Security knowledge pack for web backends/frontends/APIs. Load when writing or reviewing HTTP endpoints,
  authentication/sessions/JWT/OAuth, permissions and multi-tenancy, database queries, templates and frontend
  rendering, file uploads, outbound URL requests, payments and orders, secrets and deployment config
  (Docker/Terraform/cloud storage). Covers high-frequency P0s in AI-generated code such as IDOR, injection,
  XSS, CSRF, CORS, SSRF, deserialization, race conditions and amount tampering.
globs: ["**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte}", "**/*.py", "**/*.java", "**/*.kt", "**/*.go", "**/*.php", "**/*.blade.php", "**/*.tf", "**/Dockerfile", "**/docker-compose*.yml", "**/.env*", "**/next.config.*", "**/application*.{yml,yaml,properties}", "**/settings*.py"]
user-invocable: false
---

# sec-web: Web / API security checklist

## Scope
Any web server, API, BFF, SSR/frontend code, plus the deployment and cloud configuration delivered with it.

## Read first
- `sec-core` (baseline rules and P0–P3 definitions).
- For LLM/Agent code also load `sec-ai-llm`; for wallet signing/DApp frontends also load `sec-wallet-dapp`.
- Framework pitfalls (must read when writing code for that framework):
  [Node/Express/NestJS](refs/node-express-nestjs.md) ·
  [Next.js/React](refs/nextjs-react.md) ·
  [Django/FastAPI/Flask](refs/python-django-fastapi.md) ·
  [Java/Spring](refs/java-spring.md) ·
  [Go](refs/go.md) ·
  [PHP/Laravel](refs/php-laravel.md)

## Three general principles
1. **Identity comes only from server-verified credentials** (session / signature-verified JWT), never from `userId`, `role`, `tenantId` in the body, query or headers.
2. **Every fetch by ID includes the ownership condition** (`WHERE id = ? AND owner_id = ?`), not "fetch first and forget to compare".
3. **Before user input reaches any interpreter (SQL, shell, template, HTML, URL, file path, deserializer), use parameterization/allowlists; never concatenate.**

---

## Checklist

The 61 items live in `refs/items-*.md`, so a task reads only the part it needs. This index gives each item's ID, title and default level.

- Writing or changing code, or `sec-check`: read the files covering what the change touches.
- Full audit: sec-audit assigns item IDs to each perspective; read only those items.
- Looking up one item: open the file named here and read from its `### WEB-NN` heading to the next `###` heading.

**[refs/items-access.md](refs/items-access.md)**
- WEB-01 Trusting client-supplied identity fields · default P0
- WEB-02 IDOR / BOLA: fetching objects by ID without checking ownership · default P1 (P0 when reachable anonymously, or when a newly registered user can bulk-obtain this application's credentials/password hashes/session tokens; P2 when only names/counts/config metadata leak)
- WEB-03 Missing multi-tenant isolation · default P0
- WEB-04 Mass assignment: writing the whole request body into a model · default P1 (P0 when role/balance/tenant/verified status can be changed)
- WEB-05 Missing function-level authorization / permissions only in the frontend · default P1 (P0 when anonymous users or any newly registered user can perform admin operations or escalate to admin; P2 when a delegated admin oversteps into destructive operations without privilege escalation)
- WEB-06 Bulk, export and nested resolution bypass per-item authorization · default P1
- WEB-07 Excessive data exposure: returning whole ORM rows · default P1
- WEB-60 Who may modify ownership/sharing/ACL fields, and "visible means writable" · default P1

**[refs/items-auth.md](refs/items-auth.md)**
- WEB-08 JWT decoded but not verified · default P0
- WEB-09 JWT algorithm not pinned: `none` / RS-HS confusion / trusting `jku`/`kid` · default P0
- WEB-10 Weak or default JWT/session secrets · default P0
- WEB-11 Token claims and lifecycle: missing exp/aud/iss, no revocation · default P2 (P1 when replayable across services)
- WEB-12 Session fixation and invalidation · default P2
- WEB-13 Token storage and cookie attributes · default P2 (P1 when combined with XSS)
- WEB-14 Missing OAuth/OIDC/SSO binding · default P1 (P0 when accounts can be taken over)
- WEB-15 Password reset / email verification flows · default P0
- WEB-16 Login / OTP without brute-force protection, and user enumeration · default P2 (P1 when small-space codes can be brute-forced or enumeration forms part of a takeover chain)
- WEB-17 Open redirect · default P2 (P1 when used to steal codes via OAuth callbacks)
- WEB-18 Trusting forgeable request headers · default P1
- WEB-19 API keys stored in plaintext and non-constant-time comparison · default P2

**[refs/items-injection.md](refs/items-injection.md)**
- WEB-20 SQL injection: string concatenation in ORM raw APIs · default P0
- WEB-21 Dynamic identifiers: controllable ORDER BY / column / table names · default P1
- WEB-22 NoSQL injection: operator injection / `$where` · default P0
- WEB-23 OS command injection · default P0
- WEB-24 Server-side template injection (SSTI) · default P0
- WEB-25 Dynamic code execution · default P0
- WEB-26 LDAP / XPath injection · default P1
- WEB-27 XXE: XML parser allows external entities · default P1
- WEB-28 Prototype pollution (JS) · default P2 (P1 when a reachable gadget exists, such as template engine options/an `isAdmin` check)

**[refs/items-client.md](refs/items-client.md)**
- WEB-29 XSS: raw HTML sinks · default P1 (stored XSS that can hijack sessions; reflected P2)
- WEB-30 URL-context XSS: `javascript:` links · default P1
- WEB-31 Missing CSP and security response headers · default P3 (P2 when the app renders user HTML)
- WEB-32 `postMessage` without origin checks · default P1
- WEB-33 Secrets in the frontend bundle · default P0
- WEB-34 CSRF: cookie-authenticated state-changing endpoints · default P1 (P2 for low-value operations)
- WEB-35 CORS reflecting any origin / trusting too broadly · default P1 (without credentials, P1/P2 depending on readable content)
- WEB-36 WebSocket handshake without Origin check / authentication · default P1

**[refs/items-files.md](refs/items-files.md)**
- WEB-37 SSRF: server requests user-supplied URLs · default P1 (P0 when cloud metadata/internal admin planes are reachable)
- WEB-38 Path traversal: user input concatenated into file paths · default P0 (arbitrary read/write)
- WEB-39 File upload · default P1 (P0 when executable scripts can be uploaded into the web directory)
- WEB-40 Extraction and archives: Zip Slip / decompression bombs · default P1
- WEB-41 Insecure deserialization · default P0

**[refs/items-config.md](refs/items-config.md)**
- WEB-42 Hardcoded secrets / committed `.env` · default P0 (production secrets)
- WEB-43 Debug mode, error details and exposed admin endpoints · default P1 (P0 when heapdump/env/console are exposed)
- WEB-44 Default credentials, seeded admins and dev backdoors · default P0
- WEB-61 Config-file write injection (.env/ini/yaml) and unauthenticated install wizards · default P1 (P0 when the install/first-setup endpoint is reachable anonymously, including the window after deployment before installation completes, and can be chained into execution)
- WEB-45 Weak password storage algorithms · default P1
- WEB-46 Non-cryptographic randomness in security contexts · default P1
- WEB-47 Encryption misuse and disabled TLS verification · default P1
- WEB-55 Vulnerable dependencies, hallucinated package names and unpinned versions · default P2 (P0 when a reachable known RCE/auth-bypass CVE exists)
- WEB-56 Secrets/PII leaked via logs and third-party reporting · default P2 (P1 when passwords, tokens or full card numbers reach logs)
- WEB-57 Public storage buckets and overly broad presigned URLs · default P0 (when user data is included)
- WEB-58 Overly broad IAM and network exposure · default P1
- WEB-59 Secrets in containers and build artifacts · default P1

**[refs/items-logic.md](refs/items-logic.md)**
- WEB-48 Trusting client-supplied amounts, prices and quantities · default P0
- WEB-49 Race conditions: non-atomic check-then-update · default P0 (for balances/inventory/coupons/withdrawals)
- WEB-50 Payment callbacks / webhooks not verified or reconciled · default P0
- WEB-51 Missing replay protection and idempotency · default P1
- WEB-52 Skipping state machine steps · default P1
- WEB-53 Amount precision and numeric overflow · default P2 (P1 when reliably arbitrageable)
- WEB-54 No rate limiting and unbounded resource consumption · default P2 (P1 when paid endpoints such as SMS/email/LLM can be abused)

---

## Self-check flow (after writing or changing web code, before committing)

Run these in order against **this diff**, looking at only the relevant changes at each step:

1. **List entry points**: List the routes, controllers, server actions, GraphQL resolvers, webhooks, scheduled jobs and message consumers the diff adds or changes. For each entry point, write down "who can call it (anonymous/user/admin/internal)".
2. **Authentication**: Does every entry point go through authentication middleware? Are public ones intentionally public? Does identity come from signature-verified credentials (WEB-01, 08, 09)?
3. **Authorization**: Does every query that accesses data by ID/tenant have the owner/tenant condition in its `WHERE` (WEB-02, 03, 06)? Do admin functions have role checks (WEB-05)? Do ownership/sharing field changes and update/delete have checks independent of view (WEB-60)? Are the guards on new actions consistent with the other actions on the same resource (including inherited destroy/partial_update)?
4. **Input → sink**: For every request field, trace where it finally ends up: SQL/ORM raw, shell, template, HTML, URL request, file path, deserialization, `eval`, redirect, logs. Any hit → check against the items in groups C/D/F.
5. **Writing models**: Are DB writes done through a DTO/schema allowlist (WEB-04)? Do responses return only the needed fields (WEB-07)?
6. **Money and state**: Anything involving amounts, inventory, points, coupons, withdrawals or state changes → server-side recomputation (WEB-48), atomic updates (WEB-49), idempotency (WEB-51), prerequisite state checks (WEB-52), callback signature verification (WEB-50).
7. **Config and secrets**: Does the diff introduce secrets, new `NEXT_PUBLIC_` variables, `DEBUG`, CORS, CSRF exempt, `verify=False`, new IaC resources, request values written into config files, or install wizards (WEB-33, 35, 42–47, 57–59, 61)?
8. **Dependencies**: Do new dependencies really exist, are they well maintained, and are versions locked (WEB-55)?
9. **Run tools**: `semgrep scan --config p/default` + language packs, `gitleaks git -v .`, `osv-scanner scan source -r .` (installation in README). Tool results need manual confirmation of reachability and cannot be used as conclusions directly.
10. **Conclusion**: P0/P1 must be fixed before delivery; for anything that cannot be fixed, record the location, exploit path and impact, and have a human sign off on accepting the risk.

### Noise reduction: usually do **not** report the following (unless there is a concrete exploit path)
- Only a missing security header/cookie attribute, missing audit logs or missing hardening, with no reachable privilege escalation or leak (file as a P3 recommendation).
- "XSS" in ordinary React/Vue/Angular interpolation; missing permission checks in frontend code (the frontend is untrusted; report the issue on the backend).
- "SSRF" where only the URL path is controlled, not the host/scheme.
- Attacks that depend on the attacker controlling environment variables/CLI arguments; issues only in test files or docs.
- UUID-guessing issues (UUIDs are treated as unguessable, but they cannot replace authorization checks; see WEB-02).
- Theoretical race conditions: report only races involving funds, quotas or uniqueness constraints.

(The noise-reduction rules are adapted from the false-positive filtering guidance in anthropics/claude-code-security-review@0c6a49f1; this pack is stricter than upstream on rate limiting, race conditions and dependency vulnerabilities, because outsourced delivery requires the coverage.)

---

## Audit perspectives

For a full audit, go through the four perspectives separately (they can be split across four sub-agents in parallel); each perspective reports "the list of entry points checked + findings", so you do not see only the most obvious issues. Every P0/P1 finding must include `file:line`, the exploit path and the impact (see severity.md).

### 1. Access control
- Build a route × role matrix: the identity each route requires, the middleware actually attached, and whether the owner/tenant condition is present.
- Build an **authorization matrix (entry point × action)** (put it in an appendix of the internal report): for every action of every route/ViewSet/Controller (including inherited list/retrieve/create/update/partial_update/destroy, custom `@action`, bulk/test/preview/upload), list the caller identity, the permission/policy actually in effect, and the object-level condition. **One row per action**: list/retrieve/create/update/partial_update/destroy, every `@action`/custom route and every bulk endpoint each get their own row; do not write merged rows such as "CRUD", "create/update" or "rest same as above". Each row also answers "should this action be exposed from a business point of view" (a share-link ViewSet that only needs create but inherits list/retrieve/destroy is a finding by itself). **Check both halves of compound permission checks**: for conditions like `owner == user or user.is_staff`, `has_perm(...) or obj.is_public`, "non-superusers cannot set is_superuser", ask for each branch "who controls this half, and can a regular user satisfy or bypass it". For example, a guard that blocks only `is_superuser` but lets the equally privileged `is_staff`/`role` through, or that compares only a boolean in `request.data` (the string `"true"` bypasses `is True`) instead of `validated_data`. Look especially for three asymmetries: (1) create/update are guarded but destroy/bulk/custom actions are not; (2) an endpoint overrides `permission_classes`, skips `authorize()` or only attaches `IsAuthenticated`; (3) write actions reuse the read check (WEB-60).
- Find "multiple paths to the same resource": REST + GraphQL + export + bulk + admin panel + webhook; the weakest one is the effective policy.
- Test every ID parameter (path, query, body, header, nested objects) with the mental model of two regular accounts + two tenants.
- Items: WEB-01–07, WEB-18, WEB-36, WEB-57, WEB-58, WEB-60.

### 2. Injection and input
- Trace source → sink from every entry point (HTTP, queue messages, uploaded file contents, third-party callbacks, user data in the database), including second-order (stored then used) and field-name/key-name injection.
- Search especially for: `$queryRawUnsafe|\.raw\(|whereRaw|text\(f|execute\(f|Sprintf.*SELECT|exec\(|shell=True|eval\(|new Function|render_template_string|innerHTML|dangerouslySetInnerHTML|v-html|\|safe|\{!!|pickle|yaml\.load|unserialize|readObject|fetch\(|requests\.get|sendFile|path\.join`.
- Items: WEB-20–30, WEB-37–41, WEB-61 (request values written into config files and then executed).

### 3. Authentication and sessions
- For each credential type (password, session, JWT, refresh token, API key, OAuth code, reset token, OTP), walk through: issue → store → transmit → verify → refresh → revoke.
- Enumerate every door into the same account (login, SSO, magic link, reset, email rebinding, admin impersonation); the effective strength is that of the weakest door.
- Items: WEB-08–19, WEB-34, WEB-35, WEB-42–47.

### 4. Business logic and funds
- Draw a state machine for every flow involving money, points, inventory, quotas or entitlements: which steps can be skipped, replayed, run concurrently or rolled back.
- Check whether the server recomputes all amounts, treats the payment platform's verified callback/active query as authoritative, and is idempotent.
- Try negative numbers, zero, huge values, decimals, currency units, 20 concurrent requests, duplicate callbacks.
- Items: WEB-48–54, plus the related WEB-02, WEB-04.

---

## Further reading
- OWASP Top 10 2025: https://owasp.org/Top10/
- OWASP API Security Top 10 2023: https://owasp.org/API-Security/editions/2023/en/0x11-t10/
- OWASP ASVS 5.0: https://github.com/OWASP/ASVS
- OWASP Cheat Sheet Series: https://cheatsheetseries.owasp.org/
- CWE Top 25: https://cwe.mitre.org/top25/
- PortSwigger Web Security Academy: https://portswigger.net/web-security
- trailofbits/skills (CC-BY-SA-4.0, link only): https://github.com/trailofbits/skills
