# Examples

Reports produced by the plugin on public code that already has a published professional audit, so you can compare the output with a human audit.

| Example | Domain | Official audit | Result |
|---|---|---|---|
| [Pump Science](solana-pump-science/README.md) | Solana (Anchor) | [Code4rena 2025-01](https://code4rena.com/reports/2025-01-pump-science) | 5 of 5 official High/Medium found (4 at the official severity, 1 rated one level higher), plus a committed authority key |
| [LitmusChaos ChaosCenter](web-litmuschaos/README.md) | Web (Go backend, Kubernetes manifests) | [7ASecurity pentest (OSTIF / CNCF), 2024](https://7asecurity.com/reports/pentest-report-litmuschaos.pdf) | 7/7 official Critical/High/Medium found (7/7 in a second run) |
| [Phi protocol](evm-phi/README.md) | EVM (Solidity) | [Code4rena contest, 2024-08](https://code4rena.com/reports/2024-08-phi) | 14.5/15 official Critical/High/Medium found (14/15 in a second run) |
| [Walrus Move contracts](sui-walrus/README.md) | Sui Move | [OtterSec, 2025-03](https://github.com/sui-foundation/security-audits/blob/main/docs/mysten_walrus_contracts_audit_final.pdf) | 8/9 official Critical/High/Medium found (9/9 in a second run) |
| [Solana Record Service](solana-record-service/README.md) | Solana (pinocchio, Token-2022) | [Zenith, 2025-09](https://github.com/solana-foundation/solana-record-service/blob/master/audits/2025-zenith-solana-foundation-solana-record-service-audit.pdf) | 8.5/10 official Critical/High/Medium found (8.5/10 in a second run) |

Examples are runs of benchmark targets from [bench/](../bench/README.md). They describe the audited snapshot only and are not affiliated with the projects.
