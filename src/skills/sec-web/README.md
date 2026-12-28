# sec-web

Security knowledge pack for web backends, frontends and APIs. The AI loads it when writing or reviewing web code, to avoid high-frequency P0/P1 issues while coding and to check against a single checklist and four perspectives during audits.

**Coverage** (135 items in `refs/items-*.md`; SKILL.md holds the index, the self-check flow and six audit perspectives)
- Access control and data isolation: client-supplied identity, IDOR/BOLA, tenant isolation, mass assignment, function-level and declarative authorization, bulk/export/GraphQL paths, data exposure, ownership/ACL fields (WEB-01–07, 60, 127); delegation ceilings and stored automations running with another identity (WEB-134, 135); key collisions, derived copies (indexes, feeds, caches, share links), soft delete and lifecycle, query oracles, import/restore, request data in shared state, attribution fields (WEB-86–92)
- Authentication and sessions: JWT, sessions, cookies, OAuth/OIDC client, password reset, brute force, open redirect, forgeable headers, API keys (WEB-08–19); SAML, MFA downgrade, re-authentication, WebAuthn, token scope and type, mTLS, self-built authorization servers, remember-me, stale authorization, auto-provisioned accounts, mutable attributes (WEB-75–85); flow-artefact binding, empty or placeholder values passing checks (WEB-132, 133)
- Injection: SQL and query languages, NoSQL, commands and arguments, SSTI (sandboxes are not a boundary), dynamic code, LDAP/XPath, XXE/XSLT, prototype pollution (WEB-20–28)
- Parsing and normalization: Unicode and truncation collisions, URL and route/path matching differentials, type confusion, filesystem name semantics, user query languages (jq, XPath 3), incomplete validators, ORM operator injection, format strings, schema-only constraints (WEB-99–106, 114, 129)
- Legacy sinks: JNDI, framework secret keys, data binding into the object graph, JDBC URL injection, reflective invocation, file inclusion, variable overwrite (WEB-107–113)
- Browser and client: XSS sinks and output contexts, `javascript:` URLs, CSP and headers, postMessage, frontend secrets, CSRF, CORS, WebSocket (WEB-29–36); DOM clobbering and client-side templates, service worker and storage residue, XS-Leaks, clickjacking, opener, content types/JSONP/XSSI (WEB-115–120); desktop wrappers (Electron, Tauri): renderer hardening, navigation, `openExternal`, IPC (WEB-130)
- HTTP protocol and API transports: request smuggling, cache poisoning and deception, CRLF and SMTP injection, parameter pollution and CSPT, cookie scope, dangling DNS, GraphQL abuse, cross-transport checks, version drift, message queues, signed-envelope identity (WEB-62–74)
- SSRF, path traversal, uploads, archives, deserialization, media processing (WEB-37–41, 128)
- Secrets, configuration and cryptography (WEB-42–47, 61); transport, CI/CD workflows, log forging and audit trail, CSV injection, third-party API consumption, temp files (WEB-121–126)
- Business logic and resources: amounts, races and multi-step writes, payment callbacks, replay, state machines, precision (WEB-48–53); rate limits (WEB-54); fail-open, promotion abuse, pre-auth work, ReDoS, work after cancel, process crashes (WEB-93–98)
- Dependencies, logging, cloud/IaC basics (WEB-55–59); user-supplied container/deployment specs run with host privileges (WEB-131)
- Framework pages under `refs/`: Node/Express/NestJS/Fastify, Next.js/React (incl. React Router), Django/FastAPI/Flask, Java/Spring (incl. Quarkus), Java legacy (Struts2, Shiro, Fastjson, Log4j, XStream, Tomcat/Jetty, RuoYi-style scaffolds), .NET/ASP.NET Core, Ruby on Rails, Go (incl. Echo/Fiber), PHP/Laravel (incl. Livewire), PHP others (ThinkPHP, Yii, Symfony, WordPress plugins)
- Coverage against OWASP ASVS 5.0, CWE Top 25, PortSwigger Academy and Top 10 techniques, recent framework advisories and other rule collections: [docs/sec-web-coverage.md](../../../docs/sec-web-coverage.md)

**Not covered**
- LLM / Agent / RAG security → `sec-ai-llm`
- Wallets, signing, DApp frontends → `sec-wallet-dapp`; smart contracts → `sec-web3-*`
- Native mobile → `sec-mobile`; native desktop apps beyond the web-wrapper settings in WEB-130 (code signing, auto-update, installers)
- Deep cloud security (Kubernetes admission policies, org-level IAM, network architecture); web-server and proxy product CVEs themselves (Apache, nginx, Tomcat internals) beyond the app's own configuration
- WebRTC (ASVS V17)
- Compliance (GDPR, PCI DSS, MLPS) clause mapping

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) | `c1c8a8c1` | MIT | In `skills/security-audit/`: SKILL.md (audit phases and anti-patterns), ATTACK-CLASSES.md, WEB-PROTOCOL-AND-AUTH.md, CLIENT-SIDE.md, DATA-ISOLATION-AND-LIFECYCLE.md, CLOUD-AND-DEPLOYMENT.md, PROTOCOLS-RPC-AND-MESSAGING.md, RESOURCE-EXHAUSTION-AND-AVAILABILITY.md, SUPPLY-CHAIN-AND-RELEASE.md (attack classes rewritten as items; cited per item) |
| [anthropics/claude-code-security-review](https://github.com/anthropics/claude-code-security-review) | `0c6a49f1` | MIT | `.claude/commands/security-review.md`, `claudecode/prompts.py`: vulnerability categories, phased analysis method, false-positive filtering (hard exclusions / precedents), rewritten as this pack's "noise reduction" subsection |
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | `b38be6a7` | MIT | `skills/security-review/SKILL.md` and `cloud-infrastructure-security.md`, `skills/django-security`, `skills/laravel-security`, `skills/springboot-security`, `skills/quarkus-security` |
| [mukul975/Anthropic-Cybersecurity-Skills](https://github.com/mukul975/Anthropic-Cybersecurity-Skills) | `54a79883` | Apache-2.0 | Under `skills/`: exploiting-idor-vulnerabilities, exploiting-jwt-algorithm-confusion-attack, performing-jwt-none-algorithm-attack, exploiting-mass-assignment-in-rest-apis, exploiting-oauth-misconfiguration, exploiting-race-condition-vulnerabilities, performing-blind-ssrf-exploitation, exploiting-insecure-deserialization, exploiting-nosql-injection-vulnerabilities, exploiting-template-injection-vulnerabilities, exploiting-excessive-data-exposure-in-api, exploiting-websocket-vulnerabilities, performing-csrf-attack-simulation, performing-directory-traversal-testing, performing-second-order-sql-injection (only the "how to confirm" approach) |
| [0xSteph/pentest-ai-agents](https://github.com/0xSteph/pentest-ai-agents) | `e5d7aa02` | MIT | Web testing agents and checklists: business-logic hunting, API Top 10 coverage, safe-PoC rules; C2, phishing, evasion and persistence content is not used |
| [Hi-FullHouse/CyberSecurity-Skills](https://github.com/Hi-FullHouse/CyberSecurity-Skills) | `67d35c0c` | MIT | `12-代码审计-CodeAudit`, `34-API安全-APISecurity`: sink and keyword seeds only; AI-generated with factual errors, so every fact was verified independently |
| [ax1sX/SecurityList](https://github.com/ax1sX/SecurityList) | `5a99da1a` | none | **Not rewritten**: only CVE ids and pattern names for legacy Java/PHP frameworks are cited |
| PortSwigger Web Security Academy, Top 10 web hacking techniques 2023–2025 | — | reference only | Topic and technique names |
| GitHub Advisory Database | — | CC-BY-4.0 | Framework advisory ids (2024-11 to 2026-11) cited in items and framework pages |
| OWASP Top 10 2025 | — | CC-BY-SA-4.0 (referenced by name/number only) | A01–A10 categories |
| OWASP API Security Top 10 2023 | — | CC-BY-SA-4.0 (reference only) | API1–API10 |
| OWASP ASVS 5.0 | — | CC-BY-SA-4.0 (reference only) | Chapter and requirement numbers |
| CWE / CWE Top 25 | — | MITRE terms of use (IDs referenced only) | CWE IDs for each item |
| [trailofbits/skills](https://github.com/trailofbits/skills) | — | CC-BY-SA-4.0 | **Not rewritten into this pack**; only linked in Further reading |

Rewriting principle: all items were rewritten by this pack's authors; no large passages of upstream text were pasted. Apache-2.0 sources are attributed here as that license requires.

## Required audit tools

| Tool | Purpose | macOS | Linux |
|---|---|---|---|
| semgrep | Static rule scanning (injection, XSS, dangerous APIs, framework misconfiguration) | `brew install semgrep` | `pipx install semgrep` (or `python3 -m pip install --user semgrep`) |
| gitleaks | Secrets in source and git history | `brew install gitleaks` | Download the binary for your architecture from [GitHub Releases](https://github.com/gitleaks/gitleaks/releases) and put it on `PATH`; or `docker run --rm -v "$PWD:/repo" zricethezav/gitleaks:latest git -v /repo` |
| osv-scanner | Known vulnerabilities in dependencies (reads lockfiles) | `brew install osv-scanner` | `go install github.com/google/osv-scanner/v2/cmd/osv-scanner@latest`, or download from [GitHub Releases](https://github.com/google/osv-scanner/releases) |

Common commands (run from the project root):

```bash
# semgrep: default rules + language/framework packs for the stack
semgrep scan --config p/default --config p/owasp-top-ten --config p/secrets \
  --config p/javascript --config p/typescript --config p/react      # Node / Next.js
#   Python:  --config p/python --config p/django --config p/flask
#   Java:    --config p/java --config p/findsecbugs
#   Go:      --config p/golang --config p/gosec
#   PHP:     --config p/php
#   IaC:     --config p/terraform --config p/dockerfile
#   Optionally add --sarif -o semgrep.sarif for the report; check pack names at https://semgrep.dev/explore

# gitleaks: scan the repo including history (v8.19+ subcommands; older versions use `gitleaks detect --source . -v`)
gitleaks git -v .
gitleaks dir -v .            # non-git directories or build output (e.g. .next/, dist/)

# osv-scanner (v2; v1 uses `osv-scanner -r .`)
osv-scanner scan source -r .
```

Optional: `trivy config .` or `checkov -d .` for Terraform / Kubernetes / Dockerfile (WEB-57–59); `npm audit` / `pip-audit` / `govulncheck ./...` as language-native supplements (`govulncheck` can tell whether the vulnerable function is reachable).

Tool output is only a lead: confirm reachability and the exploit path for every hit by hand, then rate it per `severity.md`.

## Known limitations
- The checklist leans toward high-frequency mistakes in AI-generated code and is not exhaustive; HTTP request smuggling, cache poisoning, SAML, WebAuthn, XS-Leaks and similar are only touched on in the Audit perspectives.
- Framework specifics are based on the mainstream versions at the time of writing (Next.js 14/15, Spring Boot 3 / Spring Security 6, Django 5, Laravel 11, Go 1.22+); confirm version differences yourself, e.g. the fixed version for the Next.js middleware CVE, and Go `os.OpenRoot` requiring 1.24+.
- The real configuration of gateways, WAFs, CDNs, IdPs and cloud accounts often lives outside the repo, so related items (rate limiting, CORS, headers, IAM) can only be marked "needs-verification" when reading code alone.
- semgrep community rules have limited coverage of cross-file data flow (especially missing authorization and business logic in TS/Python); WEB-01–07 and WEB-48–53 rely mainly on human/AI reasoning.
- This pack's reporting threshold for rate limiting, race conditions and dependency vulnerabilities is lower than anthropics/claude-code-security-review (that upstream excludes these categories by default), because outsourced delivery needs the coverage; state the reason for any downgrade in the report when needed.
