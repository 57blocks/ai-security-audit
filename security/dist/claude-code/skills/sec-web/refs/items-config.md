# sec-web items: secrets, configuration, cryptography, dependencies, logging and cloud

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### G. Secrets and configuration


### WEB-42 Hardcoded secrets / committed `.env` · default P0 (production secrets)
- **What to look for**: `sk_live_`, `AKIA`, `ghp_`, `xox`, `-----BEGIN`, database URLs with passwords in source, `docker-compose.yml`, `application.yml`, Terraform, test snapshots, comments; `.env` not in `.gitignore`; secrets deleted from git history.
- **How to confirm**: `gitleaks git -v .` (including history).
- **False positives**: Placeholders, fake values in `.env.example`, default passwords for local docker test databases (which still must not match production).
- **Fix**: Move to environment variables/a secrets manager; **treat committed secrets as leaked and rotate them**; deleting the commit is not enough.
- **Source**: CWE-798; OWASP Top 10 2025 A04; affaan-m/ECC@b38be6a7 skills/security-review "Secrets Management"; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### WEB-43 Debug mode, error details and exposed admin endpoints · default P1 (P0 when heapdump/env/console are exposed)
- **What to look for**: Django `DEBUG=True`, Flask `debug=True` (Werkzeug console = RCE), Laravel `APP_DEBUG=true`, Spring Actuator `management.endpoints.web.exposure.include=*`, Express default error page returning stacks; Swagger/GraphQL introspection/Playground, `/debug/pprof`, `/metrics`, phpMyAdmin, Adminer open in production; error responses containing SQL, paths, internal IDs.
- **How to confirm**: Trigger a 500 and visit the paths above.
- **False positives**: Enabled only in local/development config, with evidence that the production config disables it.
- **Fix**: Explicitly disable in production config; make errors a generic message + correlation ID, with details only in logs; admin endpoints internal-only + authenticated.
- **Source**: CWE-489, CWE-209, CWE-215; OWASP Top 10 2025 A02, A10; affaan-m/ECC@b38be6a7 skills/django-security "Production Settings"

### WEB-44 Default credentials, seeded admins and dev backdoors · default P0
- **What to look for**: Seed scripts that create `admin/admin123` and also run in production; `if (process.env.NODE_ENV !== 'production') skipAuth()` (a misconfigured env var opens everything); `?debug=1` or an `X-Debug-User` header switching identity; `// TODO: add auth`; a magic test OTP `000000`; temporary `@PermitAll`.
- **How to confirm**: grep `TODO.*auth|skipAuth|bypass|backdoor|magic|000000|admin123`.
- **False positives**: Only in test code and not referenced by the production build.
- **Fix**: Backdoor switches off by default and effective only with an explicit `ALLOW_INSECURE_DEV=1` + a non-production domain; force a password change on first production start.
- **Source**: CWE-1392, CWE-489; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### WEB-61 Config-file write injection (.env/ini/yaml) and unauthenticated install wizards · default P1 (P0 when the install/first-setup endpoint is reachable anonymously, including the window after deployment before installation completes, and can be chained into execution)
- **What to look for**: `preg_replace`/string concatenation/`str_replace` writing request values into `.env`, `config.ini`, `settings.yaml`, `.properties`, `config.php` without rejecting newlines (CR/LF), quotes, `#`, `${...}` interpolation; `/setup`, `/install` and first-setup endpoints reachable anonymously in the "not initialized" state, or an "already installed" check that passes when the database errors (fail-open).
- **How to confirm**: Submit a value containing a newline, testing LF and CR separately (e.g. `db_name=x%0AMAIL_SENDMAIL_PATH=...`, then `%0D`), and check whether the file gains a new key after it is read back. A format-aware writer such as `configparser` is not safe by assumption: run the write-then-read round trip on the runtime the project uses; then find where the injected key is read (executing commands such as sendmail paths and `*_BINARY`/`*_PATH`, loading classes/drivers, `include`-ing files, deserializing) and confirm it chains into RCE or an authentication bypass; write out the full chain in the conclusion.
  - **Reachability**: Between a fresh deployment and the admin completing installation/first setup, the install endpoint itself is anonymously reachable (no extra condition such as a database failure is needed). Rate this window as **anonymously reachable**; do not downgrade on the grounds of "not reachable after installation". "Still reachable after installation because of fail-open" is a different root cause and gets its own item.
  - **Common execution chains**: Any config key of the "executable path/command line" kind can be the end point. Laravel: inject `MAIL_MAILER=sendmail` + `MAIL_SENDMAIL_PATH=<cmd>`, then trigger any outgoing mail (password reset, invite, notification) to execute the command; similar keys include `*_BINARY`, `*_PATH`, image/PDF converter paths, backup commands, switching `DB_CONNECTION` drivers to load classes, etc. `APP_DEBUG=true` is only information disclosure and cannot be the end of the chain.
  - **Severity**: Config writable and an execution chain found → RCE: P0 when anonymously reachable (including the install window), P1 when admin login is required; no execution/bypass chain found and only harmless keys can be changed → P2.
- **False positives**: Written values go through a strict allowlist (e.g. `^[A-Za-z0-9_.-]+$`) or a format-aware serializer (automatic escaping/quoting); installation requires a one-time token generated at startup.
- **Fix**: Reject CR/LF/quotes/`#`/`$`, or use a format-aware writer (the dump function of a dotenv/ini/yaml library) instead of regex replacement; protect the install wizard with a one-time token generated at startup and printed to the console, write a lock file and disable the route after installation, and fail closed when the install state check fails.
- **Source**: bench web-2 GHSA-37m5-936h-w455; CWE-93, CWE-15; CWE-306

### H. Cryptography


### WEB-45 Weak password storage algorithms · default P1
- **What to look for**: Plaintext, `md5`/`sha1`/`sha256(password)` (salted or not), reversible encryption of passwords, hand-rolled iterations; bcrypt cost < 10; comparing hashes with `===`.
- **How to confirm**: Look at the hash functions used at sign-up and login.
- **False positives**: Framework defaults (Django PBKDF2/Argon2, Laravel `Hash::make`, Spring `DelegatingPasswordEncoder`).
- **Fix**: Argon2id or bcrypt (cost ≥ 12): `await argon2.hash(pw)` / `bcrypt.hash(pw, 12)`; beware bcrypt's 72-byte truncation.
- **Source**: CWE-916, CWE-328; OWASP ASVS 5.0 V11; affaan-m/ECC@b38be6a7 skills/springboot-security "Password Encoding"

### WEB-46 Non-cryptographic randomness in security contexts · default P1
- **What to look for**: `Math.random()`, Python `random`, Java `java.util.Random`, Go `math/rand`, PHP `rand/mt_rand/uniqid` generating tokens, OTPs, reset codes, invite codes, session ids, file names, order numbers (when used as access credentials).
- **How to confirm**: Trace what the generated value is used for.
- **False positives**: Used only for UI, sampling, non-security IDs.
- **Fix**: `crypto.randomBytes` / `crypto.randomInt`, `secrets.token_urlsafe`, `SecureRandom`, `crypto/rand`, `random_bytes`.
- **Source**: CWE-338; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Cryptographic randomness issues"

### WEB-47 Encryption misuse and disabled TLS verification · default P1
- **What to look for**: AES-ECB, fixed/zero IVs, reused GCM nonces, encryption without authentication (CBC without MAC), home-made encryption; `rejectUnauthorized: false`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `verify=False`, `InsecureSkipVerify: true`, a `TrustManager` that trusts all certificates, often added to "fix an error".
- **How to confirm**: grep for the keywords above; look at where keys/IVs come from.
- **False positives**: Only connects to a local test container and never reaches production config.
- **Fix**: Use AES-256-GCM with a random 12-byte nonce or libsodium `secretbox`; restore certificate verification, and for an internal CA use a custom CA bundle instead of disabling verification.
- **Source**: CWE-327, CWE-295; OWASP ASVS 5.0 V11, V12; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Cryptography and secrets"

### K. Dependencies and supply chain


### WEB-55 Vulnerable dependencies, hallucinated package names and unpinned versions · default P2 (P0 when a reachable known RCE/auth-bypass CVE exists)
- **What to look for**: No lockfile, or CI using `npm install` instead of `npm ci`; AI-recommended package names that do not exist or were just registered (slopsquatting); typosquatted packages; `postinstall` scripts; dependencies with known high-severity CVEs; `curl | bash` installs; Docker base images on `latest`.
- **How to confirm**: `osv-scanner scan source -r .`; for new dependencies, check npm/PyPI publish date, download count, repository.
- **False positives**: The vulnerable function is unreachable in the project (state the reason).
- **Fix**: Commit lockfiles, use `npm ci`/`pip install --require-hashes` in CI; review new dependencies by hand; upgrade or replace vulnerable versions.
- **Source**: OWASP Top 10 2025 A03; CWE-1395, CWE-1357; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### L. Logging and privacy


### WEB-56 Secrets/PII leaked via logs and third-party reporting · default P2 (P1 when passwords, tokens or full card numbers reach logs)
- **What to look for**: `console.log(req.body)`, `logger.info(user)`, logging the `Authorization` header, middleware logging full requests/responses, Sentry without scrubbing; national ID/phone/email written into analytics events; tokens carried in URLs.
- **How to confirm**: Check the logging middleware and error-reporting config.
- **False positives**: Logging non-sensitive fields, or the URL itself (without tokens).
- **Fix**: Allowlist log fields + redaction (pino `redact`, structlog processor, Logback mask); scrub in Sentry `beforeSend`.
- **Source**: CWE-532; OWASP Top 10 2025 A09; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "precedents: logging"

### M. Cloud and IaC basics


### WEB-57 Public storage buckets and overly broad presigned URLs · default P0 (when user data is included)
- **What to look for**: Terraform `acl = "public-read"`, `block_public_policy = false`, Bucket Policy `Principal: "*"`; GCS `allUsers`; public Azure Blob containers; presigned URLs valid for days, generated from a user-supplied key (other users' files), upload presigned URLs without Content-Type/size limits.
- **How to confirm**: Access object URLs anonymously; request a presigned URL for another user's key.
- **False positives**: A dedicated static-asset bucket whose content is public by design.
- **Fix**: Enable Block Public Access; private bucket + CloudFront OAC; presigned keys generated by the server based on ownership, valid for minutes.
- **Source**: affaan-m/ECC@b38be6a7 skills/security-review/cloud-infrastructure-security.md; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md "Object and signed-URL policy confusion"

### WEB-58 Overly broad IAM and network exposure · default P1
- **What to look for**: `"Action": "*", "Resource": "*"`; apps using long-lived AccessKeys instead of roles; database/Redis/Elasticsearch security groups open to `0.0.0.0/0`; SSH 22 open to the internet; Kubernetes `LoadBalancer` Services exposing internal services; Lambda function URLs with `AuthType: NONE`.
- **How to confirm**: `trivy config .` / `checkov -d .`; review security groups and IAM policies.
- **False positives**: Development sandbox accounts only (requires evidence).
- **Fix**: Least-privilege policies (scoped Actions and ARNs); workload identity (IRSA, Workload Identity); databases on private networks only.
- **Source**: affaan-m/ECC@b38be6a7 skills/security-review/cloud-infrastructure-security.md "IAM" "Network Security"; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md "Workload identity overreach"

### WEB-59 Secrets in containers and build artifacts · default P1
- **What to look for**: Secrets written via Dockerfile `ARG/ENV` (left in image layers); `COPY . .` putting `.env` and `.git` into the image (no `.dockerignore`); running as root; CI logs printing secrets; frontend source maps deployed to production.
- **How to confirm**: `docker history --no-trunc`; check `.dockerignore`.
- **False positives**: Multi-stage builds where the secret is only used in a discarded stage (BuildKit `--secret` is still recommended).
- **Fix**: BuildKit `RUN --mount=type=secret`; exclude `.env*` and `.git` in `.dockerignore`; `USER node`/non-root.
- **Source**: CWE-538; OWASP Top 10 2025 A02; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md "Secret exposure across workload boundaries"
