# sec-web

Security knowledge pack for web backends, frontends and APIs. The AI loads it when writing or reviewing web code, to avoid high-frequency P0/P1 issues while coding and to check against a single checklist and four perspectives during audits.

**Coverage**
- Access control: trusting client-supplied identity fields, IDOR/BOLA, multi-tenant isolation, mass assignment, function-level authorization, bulk/export/GraphQL bypasses, excessive data exposure (WEB-01–07); who may modify ownership/sharing/ACL fields and "visible means writable" (WEB-60)
- Authentication and sessions: JWT signature/algorithm/key/claims, session fixation, cookie and token storage, OAuth/OIDC, password reset, brute force and enumeration, open redirect, forgeable request headers, API keys (WEB-08–19)
- Injection: SQL (including ORM raw APIs and dynamic identifiers), NoSQL, command, SSTI, dynamic code execution, LDAP/XPath, XXE, prototype pollution (WEB-20–28)
- XSS and frontend: raw HTML sinks, `javascript:` URLs, CSP/security headers, postMessage, secrets leaked in frontend bundles (WEB-29–33)
- CSRF / CORS / WebSocket (WEB-34–36)
- SSRF, path traversal, file upload, Zip Slip, insecure deserialization (WEB-37–41)
- Secrets and configuration: hardcoded secrets, debug and admin endpoints, default credentials and backdoors (WEB-42–44); config-file write injection and unauthenticated install wizards (WEB-61)
- Cryptography: password hashing, randomness, encryption misuse and disabled TLS verification (WEB-45–47)
- Business logic and funds: amount tampering, race conditions, payment callbacks, replay and idempotency, state machines, precision (WEB-48–53)
- Rate limiting and resources (WEB-54), dependencies and supply chain (WEB-55), logging and PII (WEB-56), cloud/IaC basics (WEB-57–59)
- Framework specifics: under `refs/` for Node/Express/NestJS, Next.js/React, Python (Django/FastAPI/Flask), Java/Spring (including Quarkus), Go, PHP/Laravel

**Not covered**
- LLM / Agent / RAG security → `sec-ai-llm`
- Wallets, signing, DApp frontends → `sec-wallet-dapp`; smart contracts → `sec-web3-*`
- Native mobile → `sec-mobile`
- Deep cloud security (Kubernetes admission policies, org-level IAM, network architecture), HTTP request smuggling and cache poisoning, SAML details, WebAuthn/Passkey implementation details: only the basics are mentioned; when needed, see the corresponding pages of cloudflare/security-audit-skill
- Compliance (GDPR, PCI DSS, MLPS) clause mapping

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) | `c1c8a8c1` | MIT | In `skills/security-audit/`: SKILL.md (audit phases and anti-patterns), ATTACK-CLASSES.md (access control, business logic, Obvious things), WEB-PROTOCOL-AND-AUTH.md (JWT/OAuth/CSRF/reset/Host header), CLIENT-SIDE.md (DOM XSS, postMessage, CORS, WebSocket), DATA-ISOLATION-AND-LIFECYCLE.md (tenant isolation), CLOUD-AND-DEPLOYMENT.md (IAM, signed URLs, secrets) |
| [anthropics/claude-code-security-review](https://github.com/anthropics/claude-code-security-review) | `0c6a49f1` | MIT | `.claude/commands/security-review.md`, `claudecode/prompts.py`: vulnerability categories, phased analysis method, false-positive filtering (hard exclusions / precedents), rewritten as this pack's "noise reduction" subsection |
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | `b38be6a7` | MIT | `skills/security-review/SKILL.md` and `cloud-infrastructure-security.md`, `skills/django-security`, `skills/laravel-security`, `skills/springboot-security`, `skills/quarkus-security` |
| [mukul975/Anthropic-Cybersecurity-Skills](https://github.com/mukul975/Anthropic-Cybersecurity-Skills) | `54a79883` | Apache-2.0 | Under `skills/`: exploiting-idor-vulnerabilities, exploiting-jwt-algorithm-confusion-attack, performing-jwt-none-algorithm-attack, exploiting-mass-assignment-in-rest-apis, exploiting-oauth-misconfiguration, exploiting-race-condition-vulnerabilities, performing-blind-ssrf-exploitation, exploiting-insecure-deserialization, exploiting-nosql-injection-vulnerabilities, exploiting-template-injection-vulnerabilities, exploiting-excessive-data-exposure-in-api, exploiting-websocket-vulnerabilities, performing-csrf-attack-simulation, performing-directory-traversal-testing, performing-second-order-sql-injection (only the "how to confirm" approach) |
| OWASP Top 10 2025 | — | CC-BY-SA-4.0 (referenced by name/number only) | A01–A10 categories |
| OWASP API Security Top 10 2023 | — | CC-BY-SA-4.0 (reference only) | API1–API10 |
| OWASP ASVS 5.0 | — | CC-BY-SA-4.0 (reference only) | Chapter numbers V1–V16 |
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
