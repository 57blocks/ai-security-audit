# Example: Walrus Move contracts (Sui Move, OtterSec, 2025-03)

A full `/security:sec-audit` run on the public [Walrus Move contracts repository](https://github.com/MystenLabs/walrus) at the audited commit `a45e012`, compared with the [official report](https://github.com/sui-foundation/security-audits/blob/main/docs/mysten_walrus_contracts_audit_final.pdf) (OtterSec, 2025-03). The run was not commissioned, reviewed or endorsed by the project, and describes that commit only, not any later release or deployment.

- Report: [HTML](report.html) · [Markdown](report.md)
- Run: Claude Code with Claude Opus 5.5 and a 0.2.4 pre-release build of the plugin (commit `74da922`; rules identical to `3c8c449`); 52 minutes, about $33 of model usage; no safety-system stops.
- Published findings: 20 (1 P0, 6 P1, 8 P2, 5 P3).
- Result against the official Critical/High/Medium findings: 8/9 in this run and 9/9 in a second independent run (full match 1, partial 0.5). Critical and High only: 2/2 and 2/2.

## Official findings and the plugin's matches

Official scale: Critical / High / Medium. Plugin levels: P0 Critical, P1 High, P2 Medium, P3 Low.

| Official finding | Official severity | Plugin finding (this run) |
|---|---|---|
| OS-MSW-ADV-00 Missing activation-epoch check when joining withdrawing StakedWal | Critical | SEC-002 · P1 (one level lower) |
| OS-MSW-ADV-01 Zero share amount: exchange-rate manipulation and division by zero | High | SEC-014 · P2 (one level lower) |
| OS-MSW-ADV-02 Abort via large node capacity value | Medium | SEC-005 · P1 (one level higher) |
| OS-MSW-ADV-03 Epoch mismatch in storage reclamation after split_by_epoch | Medium | SEC-011 · P2 |
| OS-MSW-ADV-04 Division by zero in committee vote calculation | Medium | SEC-009 · P2 |
| OS-MSW-ADV-05 StakingPool can exceed max object size via long name/network address | Medium | not found |
| OS-MSW-ADV-06 Missing commission-rate bound at registration | Medium | SEC-004 · P1 (one level higher) |
| OS-MSW-ADV-07 Event-blob certification does not bind the ending checkpoint sequence number | Medium | SEC-010 · P2 |
| OS-MSW-ADV-08 New commission rate applied to the epoch that just ended | Medium | SEC-008 · P1 (one level higher) |

## Findings beyond the official report

The run also reported issues the official report does not list. Those still present in the project's current code are withheld from this copy while they are coordinated privately with the maintainers (1 High and 4 Medium); they will be added once fixed or after the disclosure window. The published ones were checked against the current code and are fixed there or already public.

## Reading the report

Each Critical and High finding has its location, root cause, impact, exploit scenario, verification and fix. Medium findings are summarized in a paragraph each and Low findings in a table. The audit's working records (coverage tables, dismissed candidates) are not published with this example.
