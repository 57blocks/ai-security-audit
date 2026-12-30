# Example: Solana Record Service (Solana (pinocchio, Token-2022), Zenith, 2025-09)

A full `/security:sec-audit` run on the public [Solana Record Service repository](https://github.com/solana-foundation/solana-record-service) at the audited commit `d98ba1e`, compared with the [official report](https://github.com/solana-foundation/solana-record-service/blob/master/audits/2025-zenith-solana-foundation-solana-record-service-audit.pdf) (Zenith, 2025-09). The run was not commissioned, reviewed or endorsed by the project, and describes that commit only, not any later release or deployment.

- Report: [HTML](report.html) · [Markdown](report.md)
- Run: Claude Code with Claude Opus 5.5 and a 0.2.4 pre-release build of the plugin (commit `74da922`; rules identical to `3c8c449`); 31 minutes, about $22 of model usage; no safety-system stops.
- Published findings: 21 (1 P0, 1 P1, 6 P2, 13 P3).
- Result against the official Critical/High/Medium findings: 8.5/10 in this run and 8.5/10 in a second independent run (full match 1, partial 0.5). Critical and High only: 3/4 and 3/4.

## Official findings and the plugin's matches

Official scale: Critical / High / Medium. Plugin levels: P0 Critical, P1 High, P2 Medium, P3 Low.

| Official finding | Official severity | Plugin finding (this run) |
|---|---|---|
| C-1 `check_owner_or_delegate_tokenized()` does not validate the token account's mint | Critical | not found |
| C-2 `validate_delegate()` does not check that the delegate's class is the record's class | Critical | SEC-001 · P0 |
| C-3 Permissioned class access control bypassed via MintTokenizedRecord | Critical | SEC-003 · P1 (one level lower) |
| H-1 UpdateRecord does not check that the record is frozen | High | SEC-007 · P2 (one level lower) |
| M-1 Records frozen before tokenization become unfrozen when the token is burned | Medium | SEC-006 · P2 |
| M-2 No way to change a class's authority | Medium | SEC-011 · P3 (one level lower) |
| M-3 Record tokenization can be DoSed (group capped at 100 members) | Medium | SEC-004 · P2 |
| M-4 Tokenization loses the original record owner | Medium | SEC-006 · P2 — partial match |
| M-5 PDA creation can be blocked by lamport donations | Medium | SEC-005 · P2 |
| M-6 No role separation for freezing records | Medium | SEC-006 · P2 |

## Findings beyond the official report

The run also reported issues the official report does not list. Those still present in the project's current code are withheld from this copy while they are coordinated privately with the maintainers (1 High and 1 Medium); they will be added once fixed or after the disclosure window. The published ones were checked against the current code and are fixed there or already public.

## Reading the report

Each Critical and High finding has its location, root cause, impact, exploit scenario, verification and fix. Medium findings are summarized in a paragraph each and Low findings in a table. The audit's working records (coverage tables, dismissed candidates) are not published with this example.
