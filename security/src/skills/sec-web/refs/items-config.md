# sec-web items: secrets, configuration, cryptography, dependencies, logging and cloud

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### G. Secrets and configuration


### WEB-42 Hardcoded secrets / committed `.env` · default P0 (production secrets)
- **What to look for**: `sk_live_`, `AKIA`, `ghp_`, `xox`, `-----BEGIN`, database URLs with passwords in source, `docker-compose.yml`, `application.yml`, Terraform, test snapshots, comments; `.env` not in `.gitignore`; secrets deleted from git history.
- **How to confirm**: `gitleaks git -v .` (including history).
- **False positives**: Placeholders, fake values in `.env.example`, default passwords for local docker test databases (which still must not match production).
- **Fix**: Move to environment variables/a secrets manager; **treat committed secrets as leaked and rotate them**; deleting the commit is not enough.
- **Source**: CWE-798; OWASP Top 10 2025 A04; affaan-m/ECC@b38be6a7 skills/security-review "Secrets Management"; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### WEB-43 Debug mode, error details, web-root exposure and exposed admin endpoints · default P1 (P0 when heapdump/env/console are exposed)
- **What to look for**: Django `DEBUG=True`, Flask `debug=True` (Werkzeug console = RCE), Laravel `APP_DEBUG=true`, Spring Actuator `management.endpoints.web.exposure.include=*`, Express default error page returning stacks; Swagger/GraphQL introspection/Playground, `/debug/pprof`, `/metrics`, phpMyAdmin, Adminer open in production; error responses containing SQL, paths, internal IDs.
  - **Web-root exposure**: `.git/`, `.svn/`, `.env`, `*.bak`, `*~`, `.swp`, `.DS_Store`, SQL dumps under a static root; `express.static('.')`/`serve-static` on the project root or with `dotfiles: 'allow'`; `Rack::Static` `urls:` prefixes (`/css` also serves `/css-backup.sql`, GHSA-7wqh-767x-r66v) and `Rack::Directory` in production; directory listing (nginx `autoindex on`, Apache `Options +Indexes`, `serve-index`); `TRACE` enabled (P3).
  - **Embedded consoles and dev servers**: H2 console (`spring.h2.console.enabled=true`, `web-allow-others`), Druid monitor `/druid/*`, Solr admin, Jolokia, Spring Boot DevTools remote (`spring.devtools.remote.secret`), `next dev` or Vite dev server bound to `0.0.0.0` in a deployed container (GHSA-3h52-269p-cp9r), dev listeners such as Symfony `server:log` (GHSA-m7v2-7gxm-vc2v, see WEB-41).
  - **Server/runtime switches**: PHP `register_argc_argv=On` for the web SAPI, letting the query string set Laravel/Symfony env or debug (GHSA-gv7v-rgg6-548h, GHSA-x8vp-gf4q-mw5j, GHSA-fqc7-9xjw-jrh3); Tomcat `DefaultServlet` `readonly=false` in `web.xml` (partial PUT → RCE, GHSA-83qj-6fr2-vhqg); DRF `AdminRenderer`/`BrowsableAPIRenderer` in production `DEFAULT_RENDERER_CLASSES` (GHSA-g47c-3xmw-q6m2).
- **How to confirm**: Trigger a 500 and visit the paths above. On a local instance request `/.git/HEAD`, `/.env`, a directory without an index, and `OPTIONS`/`TRACE`; read the production `php.ini`/Dockerfile and `web.xml` for the switches above. When the web server config is outside the repo, report needs-verification naming the static root and the listing/dotfile setting to check.
- **False positives**: Enabled only in local/development config, with evidence that the production config disables it.
- **Fix**: Explicitly disable in production config; make errors a generic message + correlation ID, with details only in logs; admin endpoints internal-only + authenticated. Serve static files from a dedicated build output directory, deny dotfiles, turn off autoindex and TRACE, set `register_argc_argv=Off`, keep `DefaultServlet` read-only, use JSON-only renderers in production.
- **Source**: CWE-489, CWE-209, CWE-215, CWE-527, CWE-538, CWE-548; ASVS 5.0 13.4.1, 13.4.2, 13.4.3, 13.4.4, 13.4.5, 13.4.7; OWASP Top 10 2025 A02, A10; affaan-m/ECC@b38be6a7 skills/django-security "Production Settings"; GHSA-gv7v-rgg6-548h, GHSA-83qj-6fr2-vhqg, GHSA-g47c-3xmw-q6m2, GHSA-7wqh-767x-r66v

### WEB-44 Default credentials, seeded admins and dev backdoors · default P0
- **What to look for**: Seed scripts that create `admin/admin123` and also run in production; `if (process.env.NODE_ENV !== 'production') skipAuth()` (a misconfigured env var opens everything); `?debug=1` or an `X-Debug-User` header switching identity; `// TODO: add auth`; a magic test OTP `000000`; temporary `@PermitAll`. Default credentials of bundled services in production config: `docker-compose.yml`/Helm values/`application-prod.yml` with `postgres/postgres`, `root/root`, `POSTGRES_PASSWORD=password`, Redis without `requirepass`, RabbitMQ `guest/guest`, MinIO `minioadmin`, Grafana/Kibana/Jenkins `admin/admin`, Druid/Nacos default accounts.
- **How to confirm**: grep `TODO.*auth|skipAuth|bypass|backdoor|magic|000000|admin123`; check which compose/Helm file the production deployment uses and whether the password comes from a secret or a literal. If the deployed values live outside the repo, report needs-verification naming the service and the credential key to check.
- **False positives**: Only in test code and not referenced by the production build.
- **Fix**: Backdoor switches off by default and effective only with an explicit `ALLOW_INSECURE_DEV=1` + a non-production domain; force a password change on first production start. Service passwords from a secret store with no default; fail startup when a known default is configured.
- **Source**: CWE-1392, CWE-489, CWE-798; ASVS 5.0 13.2.3; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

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


### WEB-45 Weak password storage and handling · default P1 (P3 for policy gaps alone)
- **What to look for**: Plaintext, `md5`/`sha1`/`sha256(password)` (salted or not), reversible encryption of passwords, hand-rolled iterations; bcrypt cost < 10; comparing hashes with `===`.
  Handling before the hash: silent truncation (bcrypt uses only the first 72 bytes, so a long passphrase or a pepper-prefixed value can collapse to the same hash), `trim()`/`toLowerCase()` applied to passwords, no maximum length (hashing megabytes per request, see WEB-95), minimum length under 8, composition rules instead of length, no check against breached-password lists.
- **How to confirm**: Look at the hash functions used at sign-up and login, and at every transformation of the password before hashing.
- **Severity**: Policy gaps alone (length, composition, breached list) → P3. Truncation or normalization that lets a different password log in → P1.
- **False positives**: Framework defaults (Django PBKDF2/Argon2, Laravel `Hash::make`, Spring `DelegatingPasswordEncoder`).
- **Fix**: Argon2id or bcrypt (cost ≥ 12): `await argon2.hash(pw)` / `bcrypt.hash(pw, 12)`; beware bcrypt's 72-byte truncation.
- **Source**: CWE-916, CWE-328, CWE-521; OWASP ASVS 5.0 V11, 6.2.1, 6.2.4, 6.2.5, 6.2.8, 6.2.9, 6.2.12; affaan-m/ECC@b38be6a7 skills/springboot-security "Password Encoding"

### WEB-46 Non-cryptographic randomness in security contexts · default P1
- **What to look for**: `Math.random()`, Python `random`, Java `java.util.Random`, Go `math/rand`, PHP `rand/mt_rand/uniqid` generating tokens, OTPs, reset codes, invite codes, session ids, file names, order numbers (when used as access credentials). Also identifiers that are unique but predictable used as secrets: `uuid1()`/UUIDv1/v6/v7 (time + MAC/counter), MongoDB `ObjectId` (timestamp + counter), Snowflake/auto-increment ids, `Date.now()` or hashes of them, in share links, reset tokens, API keys or unlisted URLs; UUID helpers that return a zero UUID on RNG failure (Fiber `utils.UUIDv4()` on Go < 1.24, GHSA-68rr-p4fp-j59v).
- **How to confirm**: Trace what the generated value is used for. For time-based ids, generate two on a local instance and compare: shared prefixes or sequential parts show how much is guessable.
- **False positives**: Used only for UI, sampling, non-security IDs. A UUIDv4 from a CSPRNG (`crypto.randomUUID`, `uuid.uuid4`) is fine as a bearer secret.
- **Fix**: `crypto.randomBytes` / `crypto.randomInt`, `secrets.token_urlsafe`, `SecureRandom`, `crypto/rand`, `random_bytes`. Keep sortable ids for lookup and add a separate random secret for access.
- **Source**: CWE-338, CWE-330, CWE-340; ASVS 5.0 11.5.1; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Cryptographic randomness issues"

### WEB-47 Encryption misuse, weak algorithms and disabled TLS/host-key verification · default P1
- **What to look for**: AES-ECB, fixed/zero IVs, reused GCM nonces, encryption without authentication (CBC without MAC), home-made encryption; `rejectUnauthorized: false`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `verify=False`, `InsecureSkipVerify: true`, a `TrustManager` that trusts all certificates, often added to "fix an error".
  - **Weak algorithms and sizes**: RSA keys < 2048 bits, DSA, RSA PKCS#1 v1.5 *encryption* padding (`RSA/ECB/PKCS1Padding`, `crypto.constants.RSA_PKCS1_PADDING`, `PKCS1_v1_5.new`), DES/3DES/RC4/Blowfish, MD5/SHA-1 for signatures, HMACs over security data or integrity checks of downloads/updates; symmetric keys shorter than 128 bits.
  - **Keys from passwords**: encryption keys derived as `sha256(passphrase)`, `key = password.ljust(32)`, `EVP_BytesToKey`/`crypto.createCipher` (no IV, MD5 KDF) instead of a KDF (PBKDF2/scrypt/Argon2/HKDF for high-entropy input).
  - **Host identity checks disabled**: SSH `ssh.InsecureIgnoreHostKey()`, paramiko `set_missing_host_key_policy(AutoAddPolicy())`, `StrictHostKeyChecking=no` in deploy scripts; TLS log/remote shippers without hostname verification (Log4j `SocketAppender` `verifyHostName`, GHSA-vc5p-v9hr-52mj).
- **How to confirm**: grep for the keywords above; look at where keys/IVs come from and what the weak hash protects (a cache key is not a signature).
- **False positives**: Only connects to a local test container and never reaches production config. MD5/SHA-1 used as non-security checksums or cache keys; PKCS#1 v1.5 *signatures* (RS256) are not the encryption-padding issue.
- **Fix**: Use AES-256-GCM with a random 12-byte nonce or libsodium `secretbox`; restore certificate verification, and for an internal CA use a custom CA bundle instead of disabling verification. RSA ≥ 3072 with OAEP or move to ECIES/X25519; SHA-256+ for integrity; derive keys with scrypt/Argon2id plus a random salt; pin SSH host keys via `known_hosts`.
- **Source**: CWE-327, CWE-295, CWE-326, CWE-328, CWE-916, CWE-322; OWASP ASVS 5.0 V11, V12; ASVS 5.0 11.2.3, 11.3.1, 11.3.2, 11.4.1, 11.4.3, 11.4.4, 11.6.1; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Cryptography and secrets"

### K. Dependencies and supply chain


### WEB-55 Vulnerable dependencies, hallucinated package names and unpinned versions · default P2 (P0 when a reachable known RCE/auth-bypass CVE exists)
- **What to look for**: No lockfile, or CI using `npm install` instead of `npm ci`; AI-recommended package names that do not exist or were just registered (slopsquatting); typosquatted packages; `postinstall` scripts; dependencies with known high-severity CVEs; `curl | bash` installs; Docker base images on `latest`.
  - **Dependency confusion**: internal package names (`@company/*` without a scoped registry in `.npmrc`, unscoped private names, Python `--extra-index-url` mixing a private index with PyPI, Maven/NuGet repository order with public fallback) that a public registry could also serve; private names not reserved on the public registry.
  - **Known pre-auth RCE version gates** (P0 when the feature is in use, regardless of app code; read the advisory for exact patched versions): React Server Components `react-server-dom-*` 19.0.0, 19.1.0–19.1.1, 19.2.0 / Next.js App Router 15.0–16.0 before the per-minor fixes (15.0.5, 15.1.9, 15.2.6, 15.3.6, 15.4.8, 15.5.7, 16.0.7; also 14.3 canaries) (CVE-2025-55182, GHSA-fv66-9v8q-g76r, GHSA-9qr9-h5gf-34mp) and Next 16.0–16.4.0 `'use cache'` (GHSA-673q-mjm6-r5xr); Livewire v3 ≤ 3.6.3 (GHSA-29cq-5w36-x7w3); Struts 2 < 6.4.0, or later versions still using the legacy `FileUploadInterceptor` (CVE-2024-53677, GHSA-43mq-6xmg-29vm); Fastjson 1.2.68–1.2.83 without `safeMode` (GHSA-crf3-v9rr-v7hj, see WEB-41); ThinkPHP 5.0/5.1 (≤ 5.1.41, GHSA-mrwc-mvr8-9xq5); rack-session before the GHSA-33qg-7wpp-89cq fix.
- **How to confirm**: `osv-scanner scan source -r .`; for new dependencies, check npm/PyPI publish date, download count, repository. For confusion, list private package names and the registry config that resolves them; whether a name is already taken publicly is a fact the owner checks (needs-verification).
- **False positives**: The vulnerable function is unreachable in the project (state the reason). Private names resolved only through a scoped registry with no public fallback.
- **Fix**: Commit lockfiles, use `npm ci`/`pip install --require-hashes` in CI; review new dependencies by hand; upgrade or replace vulnerable versions. Scope internal packages (`@company:registry=` in `.npmrc`), use a single proxying index instead of `--extra-index-url`, register placeholder names publicly.
- **Source**: OWASP Top 10 2025 A03; CWE-1395, CWE-1357, CWE-427; ASVS 5.0 15.2.1, 15.2.4; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"; cloudflare/security-audit-skill@c1c8a8c1 SUPPLY-CHAIN-AND-RELEASE.md "Dependency source and namespace confusion"

### L. Logging and privacy


### WEB-56 Secrets/PII leaked via logs and third-party reporting · default P2 (P1 when passwords, tokens or full card numbers reach logs)
- **What to look for**: `console.log(req.body)`, `logger.info(user)`, logging the `Authorization` header, middleware logging full requests/responses, Sentry without scrubbing; national ID/phone/email written into analytics events; tokens carried in URLs.
- **How to confirm**: Check the logging middleware and error-reporting config.
- **False positives**: Logging non-sensitive fields, or the URL itself (without tokens).
- **Fix**: Allowlist log fields + redaction (pino `redact`, structlog processor, Logback mask); scrub in Sentry `beforeSend`. For forged log lines (CR/LF/ANSI in logged input) and missing audit trails see WEB-123.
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
  - **No authentication at all on internal services**: Redis/Memcached/Elasticsearch/MongoDB/etcd/Kafka/internal HTTP APIs configured without auth (`protected-mode no`, `xpack.security.enabled: false`, `--auth` missing) on the assumption that the network is private; any SSRF (WEB-37) or co-tenant then reaches them.
  - **Database user rights**: the app connects as `postgres`/`root`/`sa` or a role with superuser, DDL, `FILE`/`COPY ... PROGRAM` rights, turning any SQL injection into file access or RCE.
  - **Cross-account trust**: role trust policies for third parties without `sts:ExternalId`; OIDC/workload-federation trust with wildcard `sub`/audience (see WEB-122 for CI).
- **How to confirm**: `trivy config .` / `checkov -d .`; review security groups and IAM policies, service configs in compose/Helm, and the DB user in connection strings and migrations. Whether a service is reachable from outside its network is often outside the repo: report needs-verification naming the listener and the network boundary to check.
- **False positives**: Development sandbox accounts only (requires evidence).
- **Fix**: Least-privilege policies (scoped Actions and ARNs); workload identity (IRSA, Workload Identity); databases on private networks only. Enable auth on every datastore; separate migration (DDL) and runtime (DML) DB users; require `ExternalId` and exact `sub` conditions in trust policies.
- **Source**: CWE-306, CWE-250, CWE-269; ASVS 5.0 13.2.1, 13.2.2; affaan-m/ECC@b38be6a7 skills/security-review/cloud-infrastructure-security.md "IAM" "Network Security"; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md "Workload identity overreach", "Cross-account or cross-tenant role confusion"

### WEB-59 Secrets in containers and build artifacts, and container privileges · default P1 (P2 when only root/hardening without a reachable host-level capability)
- **What to look for**: Secrets written via Dockerfile `ARG/ENV` (left in image layers); `COPY . .` putting `.env` and `.git` into the image (no `.dockerignore`); running as root; CI logs printing secrets; frontend source maps deployed to production.
  - **Container privileges**: `privileged: true`, `cap_add: [SYS_ADMIN]`/`NET_ADMIN`, `hostNetwork`/`hostPID`/`hostIPC`, `hostPath` volumes (especially `/`, `/etc`, `/var/run`), `/var/run/docker.sock` or containerd socket mounted into an app container (root on the host), `allowPrivilegeEscalation: true`, no `USER` (root) or `runAsUser: 0`, `automountServiceAccountToken` on app pods with a broad service account.
- **How to confirm**: `docker history --no-trunc`; check `.dockerignore`. Read compose/Kubernetes manifests for the keys above and decide whether any app-reachable bug (RCE, file write, SSRF to the Docker API) would use the capability.
- **False positives**: Multi-stage builds where the secret is only used in a discarded stage (BuildKit `--secret` is still recommended). Infrastructure agents that need the socket by design (CI runners, log collectors) and run no user-facing code.
- **Fix**: BuildKit `RUN --mount=type=secret`; exclude `.env*` and `.git` in `.dockerignore`; `USER node`/non-root. Drop all capabilities and add back only what is needed, `readOnlyRootFilesystem`, no host mounts or sockets in app containers, `automountServiceAccountToken: false`.
- **Source**: CWE-538, CWE-250; OWASP Top 10 2025 A02; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md "Secret exposure across workload boundaries", "Host or control-plane capability exposure"

### G2. Transport, CI and records


### WEB-121 Plaintext or weak transport to services · default P2 (P1 when credentials or personal data cross an untrusted network)
- **What to look for**: `http://`/`ws://` base URLs for internal or third-party APIs that carry tokens, passwords or user data (config files, `.env.production`, Helm values); DB URLs with `sslmode=disable`/`useSSL=false`/`encrypt=false`; plain `redis://` (not `rediss://`), `amqp://` (not `amqps://`), `mongodb://` without `tls=true`, LDAP on 389 without StartTLS, SMTP without STARTTLS/implicit TLS (`secure: false` and `ignoreTLS: true` in nodemailer, `MAIL_ENCRYPTION=null`); TLS < 1.2 allowed (`ssl_protocols TLSv1 TLSv1.1`, Node `minVersion: 'TLSv1'`, `ssl.PROTOCOL_TLSv1`, Java `jdk.tls.disabledAlgorithms` overridden); weak cipher suites (P3); HSTS missing on login/auth domains (see WEB-31 for the header itself).
- **How to confirm**: grep the URL schemes and flags above in production config; trace which connections carry secrets. Whether the path crosses an untrusted network (same host, private VPC with mesh mTLS, or the internet) is usually outside the repo: report needs-verification naming the connection and the network fact to check. For disabled certificate checks use WEB-47.
- **False positives**: Loopback/Unix-socket connections; a sidecar or service mesh that terminates mTLS, with evidence in the repo; local/dev profiles not used in production.
- **Fix**: TLS for every outbound connection (`rediss://`, `amqps://`, `sslmode=verify-full`, SMTP STARTTLS required), TLS 1.2 minimum with 1.3 preferred, HSTS with `includeSubDomains` on auth domains.
- **Source**: CWE-319, CWE-326, CWE-523; ASVS 5.0 12.1.1, 12.1.2, 12.2.1, 12.3.1, 12.3.3, 3.4.1; OWASP Top 10 2025 A04; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Obvious things"

### WEB-122 CI/CD workflow injection and pipeline privilege · default P1 (P0 when it yields release, deploy or cloud credentials)
- **What to look for**: GitHub Actions `on: pull_request_target` or `workflow_run` jobs that `actions/checkout` the PR head (`ref: ${{ github.event.pull_request.head.sha }}`) and then build/test/run scripts with secrets or a write token; `${{ github.event.issue.title }}`, `...pull_request.body`, `...head_ref`, `...comment.body`, commit messages or artifact names interpolated directly into `run:` or `script:` (actions/github-script); `permissions: write-all` or no `permissions:` block on a repo with permissive defaults; caches/artifacts written by untrusted jobs restored by release jobs (`actions/cache` keys shared across trust levels, `download-artifact` from a `workflow_run`); cloud OIDC trust with wildcard `sub` (`repo:org/*:*`) or no `ref`/`environment` condition; self-hosted runners on public repos; third-party actions pinned to a tag instead of a commit SHA; GitLab/Jenkins equivalents (`$CI_MERGE_REQUEST_TITLE` in scripts, Jenkinsfile from the PR branch with credentials).
- **How to confirm**: Read `.github/workflows/*`, `.gitlab-ci.yml`, `Jenkinsfile`: for each job, list trigger, checked-out ref, secrets/permissions available and any expression in a shell line. Locally, run the workflow with `act` or reason from the YAML; never open a PR against a third party to test. The repo's default token permissions and branch protection are settings outside the repo: report needs-verification when the decision depends on them.
- **False positives**: `pull_request` (not `_target`) from forks, which gets no secrets and a read-only token; expressions passed via `env:` and used as `"$VAR"` in the shell; OIDC trust bound to an exact repo, branch and environment.
- **Fix**: Use `pull_request` for untrusted code; if `pull_request_target` is needed, never check out or run PR code in it; pass event fields through `env:`; `permissions: contents: read` at the top level and widen per job; separate cache keys per trust level; pin actions by SHA; exact `sub` in OIDC trust.
- **Source**: CWE-78, CWE-94, CWE-829, CWE-250; OWASP Top 10 CI/CD Security Risks CICD-SEC-4 (Poisoned Pipeline Execution), CICD-SEC-5 (Insufficient PBAC), CICD-SEC-8 (Ungoverned usage of 3rd-party services), CICD-SEC-9 (Improper artifact integrity validation); cloudflare/security-audit-skill@c1c8a8c1 SUPPLY-CHAIN-AND-RELEASE.md "Untrusted code in a privileged workflow", "Workflow command and expression confusion", "Cache, artifact, and workspace trust mixing", "Automation identity overreach"

### WEB-123 Log injection and missing security audit trail · default P3 (P2 when logs feed an HTML viewer or automated decisions)
- **What to look for**: User input (username, `User-Agent`, paths, error messages) logged with CR/LF or ANSI escape sequences intact in plain-text logs (`log.Printf("%s", input)`, `logger.info(f"login {user}")`), letting a user forge lines or rewrite terminal output (Rails Active Record ANSI log injection GHSA-76r7-hhxj-r776; Log4j layouts are not a defense, GHSA-445c-vh5m-36rj); in-app log/audit viewers rendering entries as HTML (stored XSS against admins, rate via WEB-29); SIEM/fail2ban rules that parse fields an attacker can forge. Missing audit trail: no record of actor, target, time and outcome for login success/failure, role and permission changes, impersonation, API key/token creation, exports, refunds, settings changes; audit rows that the acting user can edit or delete.
- **How to confirm**: On a local instance, log in with a username containing `%0a` plus a fake log line and read the log file; grep the admin/role/key/export handlers for an audit write.
- **False positives**: Structured JSON logging (fields encoded by the logger); logs never shown as HTML and only read with tools that escape control characters.
- **Fix**: Structured logging, or escape CR/LF/control characters before logging; HTML-escape in log viewers; write an append-only audit record (actor, target, action, time, result, source IP) for every security-relevant action.
- **Source**: CWE-117, CWE-778, CWE-223; ASVS 5.0 16.4.1, 16.2.1, 16.3.1, 16.3.2, 16.3.3, 16.3.4; OWASP Top 10 2025 A09; 0xSteph/pentest-ai-agents@e5d7aa02 agents/code-auditor.md

### WEB-124 CSV and formula injection in exports · default P3
- **What to look for**: Export features (CSV/XLSX/ODS download of users, orders, comments, form submissions) writing user-controlled strings unchanged with Python `csv.writer`, `fputcsv`, `json2csv`/`papaparse.unparse`, Apache POI/openpyxl `cell.value = input`, Ruby `CSV.generate`; cells starting with `=`, `+`, `-`, `@`, tab (`0x09`) or carriage return (`0x0D`).
- **How to confirm**: On a local instance set a profile field to `=1+1` (harmless), export, and open the file in a spreadsheet: a computed `2` shows the value is interpreted.
- **False positives**: Exports consumed only by machines, never opened in a spreadsheet; numeric columns validated as numbers.
- **Fix**: Prefix cells that start with `= + - @ \t \r` with a single quote `'` (and wrap the field in quotes), following the OWASP CSV Injection guidance; for XLSX set cells explicitly as strings.
- **Source**: CWE-1236; ASVS 5.0 1.2.10; OWASP "CSV Injection"

### WEB-125 Unsafe consumption of third-party APIs and webhooks · default P2 (P1 when it decides payments, identity/KYC or authorization)
- **What to look for**: Data returned by partner APIs, OAuth providers, payment/KYC vendors or fetched feeds used without validation in SQL, HTML, file paths, shell commands or redirects (second-order injection; rate by the sink item); outbound clients following third-party redirects automatically (credentials/body replayed, see WEB-37); decisions taken from fields the client relays (`status: "paid"` from the browser after a checkout redirect, `kycStatus` in a callback query string) instead of re-fetching from the vendor server-to-server; unauthenticated callback endpoints trusting any POST (see WEB-50 for webhook signatures); no timeout, size limit or schema check on third-party responses.
- **How to confirm**: Trace each third-party response into its sinks; for payment/KYC flows, check whether the final state comes from a server-side API call or signed webhook, or from data the user's browser relays. Use a local stub of the vendor returning a canary value (`<b>canary</b>`, `../canary`) to see where it lands.
- **False positives**: Responses validated against a schema and encoded at each sink; state confirmed via authenticated server-to-server calls.
- **Fix**: Treat third-party data as untrusted input (schema validation, encoding per sink); disable automatic redirects or revalidate; confirm payment/KYC outcomes server-side with the vendor API or a verified webhook; timeouts and response size limits.
- **Source**: CWE-20, CWE-345, CWE-602; OWASP API Security Top 10 2023 API10; 0xSteph/pentest-ai-agents@e5d7aa02 agents/api-security.md; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Second-order use"

### WEB-126 Temp files and file permissions · default P3 (P2 when secrets or other users' files become readable or writable by another local user or tenant)
- **What to look for**: Predictable temp names (`/tmp/app-${userId}.pdf`, `tempfile.mktemp()`, `File.createTempFile` in a shared dir then reopened by name, `os.tempnam`, shell `$$`); `chmod 777`/`0666`, `os.WriteFile(path, data, 0644)` for keys and tokens, `umask(0)`; secrets/keys/backups written with the default umask; temp or cache directories shared between users or tenants of the same host/container (per-user upload staging, rendered exports) and never cleaned; check-then-open on temp paths (symlink race, see WEB-103).
- **How to confirm**: grep `mktemp|tempnam|chmod.*777|0o?666|0o?644|umask`; trace whether the file holds secrets or another user's data and who else runs on the host/container.
- **False positives**: Single-purpose containers where the app is the only local user and the files hold no secrets.
- **Fix**: `mkstemp`/`tempfile.NamedTemporaryFile`/`os.CreateTemp`/`Files.createTempFile` (atomic, `0600`), a private per-process temp dir, explicit `0600`/`0700` modes for secrets, open with `O_EXCL|O_NOFOLLOW`, clean up in `finally`.
- **Source**: CWE-377, CWE-379, CWE-732, CWE-276; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Resource and file handling"
