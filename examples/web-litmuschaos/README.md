# Example: LitmusChaos ChaosCenter (Web (Go backend, Kubernetes manifests), 7ASecurity pentest (OSTIF / CNCF), 2024)

A full `/security:sec-audit` run on the public [LitmusChaos ChaosCenter repository](https://github.com/litmuschaos/litmus) at the audited commit `c82f7ac`, compared with the [official report](https://7asecurity.com/reports/pentest-report-litmuschaos.pdf) (7ASecurity pentest (OSTIF / CNCF), 2024). The run was not commissioned, reviewed or endorsed by the project, and describes that commit only, not any later release or deployment.

- Report: [HTML](report.html) · [Markdown](report.md)
- Run: Claude Code with Claude Opus 5.5 and a 0.2.4 pre-release build of the plugin (commit `74da922`; rules identical to `3c8c449`); 37 minutes, about $34 of model usage; two safety-system stops, after which part of the run continued on Claude Opus 4.8.
- Published findings: 39 (4 P0, 5 P1, 12 P2, 18 P3).
- Result against the official Critical/High/Medium findings: 7/7 in this run and 7/7 in a second independent run (full match 1, partial 0.5). Critical and High only: 4/4 and 4/4.

## Official findings and the plugin's matches

Official scale: Critical / High / Medium. Plugin levels: P0 Critical, P1 High, P2 Medium, P3 Low.

| Official finding | Official severity | Plugin finding (this run) |
|---|---|---|
| LIT-01-011 Arbitrary access via crafted JWT tokens (predefined signing secret) | Critical | SEC-001 · P0 |
| LIT-01-008 Admin API token and user data access via IDOR | High | SEC-004 · P0 (one level higher) |
| LIT-01-012 DoS of auth server via JWT without `uid` claim | High | SEC-011 · P1 |
| LIT-01-016 Account takeover by creating an API token for another user | High | SEC-003 · P0 (one level higher) |
| LIT-01-007 Internal network probing (SSRF) via GitOps repository URL | Medium | SEC-024 · P2 |
| LIT-01-013 Project members and user PII via IDOR | Medium | SEC-016 · P2 |
| LIT-01-003 Services without transport encryption (HTTP server, gRPC client) | Medium | SEC-027 · P2 |

## Findings beyond the official report

The run also reported issues the official report does not list. Those still present in the project's current code are withheld from this copy while they are coordinated privately with the maintainers (5 High and 7 Medium); they will be added once fixed or after the disclosure window. The published ones were checked against the current code and are fixed there or already public.

## Reading the report

Each Critical and High finding has its location, root cause, impact, exploit scenario, verification and fix. Medium findings are summarized in a paragraph each and Low findings in a table. The audit's working records (coverage tables, dismissed candidates) are not published with this example.
