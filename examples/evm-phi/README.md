# Example: Phi protocol (EVM (Solidity), Code4rena contest, 2024-08)

A full `/security:sec-audit` run on the public [Phi protocol repository](https://github.com/code-423n4/2024-08-phi) at the audited commit `8c0985f`, compared with the [official report](https://code4rena.com/reports/2024-08-phi) (Code4rena contest, 2024-08). The run was not commissioned, reviewed or endorsed by the project, and describes that commit only, not any later release or deployment.

- Report: [HTML](report.html) · [Markdown](report.md)
- Run: Claude Code with Claude Opus 5.5 and a 0.2.4 pre-release build of the plugin (commit `74da922`; rules identical to `3c8c449`); 43 minutes, about $27 of model usage; one safety-system stop (one verification step not retried).
- Published findings: 43 (0 P0, 5 P1, 9 P2, 29 P3).
- Result against the official Critical/High/Medium findings: 14.5/15 in this run and 14/15 in a second independent run (full match 1, partial 0.5). Critical and High only: 6.5/7 and 6/7.

## Official findings and the plugin's matches

Official scale: High / Medium (Code4rena has no Critical level, so a P0 or P1 matches a High). Plugin levels: P0 Critical, P1 High, P2 Medium, P3 Low.

| Official finding | Official severity | Plugin finding (this run) |
|---|---|---|
| H-01 Signature replay in `signatureClaim` across chains | High | SEC-003 · P1 |
| H-02 Signature replay / front-run in `createArt` lets anyone impersonate the artist | High | SEC-002 · P1 |
| H-03 `shareBalance` never shrinks, eventually blocking curator reward distribution | High | SEC-011 · P2 (one level lower) |
| H-04 Forced `endTime` extension in `updateArtSettings` reopens minting | High | SEC-016 · P2 (one level lower) — partial match |
| H-05 `_addCredIdPerAddress` / `_removeCredIdPerAddress` are public | High | SEC-008 · P2 (one level lower) |
| H-06 Reentrancy in cred creation lets an attacker drain the Cred contract | High | SEC-005 · P1 |
| H-07 Artists can change critical token settings at any time | High | SEC-016 · P2 (one level lower) |
| M-01 `PhiNFT1155` cannot actually be paused | Medium | SEC-030 · P3 (one level lower) |
| M-02 Fee setters cap absolute wei fees as if they were basis points | Medium | SEC-019 · P3 (one level lower) |
| M-03 `claim` forwards `mintFee` instead of `msg.value` | Medium | SEC-001 · P1 (one level higher) |
| M-04 Cred creator can raise sell royalty on existing holders | Medium | SEC-004 · P1 (one level higher) |
| M-05 Claim data not bound to proof/signature (`ref_`, `artId_`, `imageURI`) | Medium | SEC-015 · P2 |
| M-06 Art contracts keep paying the old protocol fee destination | Medium | SEC-013 · P2 |
| M-07 Anyone can block a curator from selling via `buyShareCredFor` | Medium | SEC-012 · P2 |
| M-08 Refunds sent to the wrong address on internal/proxy claim paths | Medium | SEC-007 · P2 |

## Findings beyond the official report

The run also reported issues the official report does not list. Those still present in the project's current code are withheld from this copy while they are coordinated privately with the maintainers (1 High and 2 Medium); they will be added once fixed or after the disclosure window. The published ones were checked against the current code and are fixed there or already public.

## Reading the report

Each Critical and High finding has its location, root cause, impact, exploit scenario, verification and fix. Medium findings are summarized in a paragraph each and Low findings in a table. The audit's working records (coverage tables, dismissed candidates) are not published with this example.
