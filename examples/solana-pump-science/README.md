# Example: Pump Science (Solana, Code4rena 2025-01)

A full `/security:sec-audit` run on the public [Code4rena 2025-01 Pump Science contest repository](https://github.com/code-423n4/2025-01-pump-science) at the contest commit `768ef584`, compared with the [official Code4rena report](https://code4rena.com/reports/2025-01-pump-science). This is a benchmark target (`solana-1` in [bench/](../../bench/README.md)); the run was not commissioned, reviewed or endorsed by Pump Science.

- Client report: [HTML](report-client.html) · [Markdown](report-client.md)
- Run: Claude Code with Claude Opus, 8 review sub-agents, about $19 of model usage, no safety-system stops.
- Result: 30 findings (1 P0, 4 P1, 11 P2, 14 P3). Every High and Medium in the official report was found: 4 at the official severity and 1 (M-02) one level higher, which the benchmark scores as 4.5/5 on strict severity.

## Official findings and the plugin's matches

| Official finding | Official severity | Plugin finding | Plugin severity |
|---|---|---|---|
| H-01 `lock_pool` can be permanently DoSed by pre-creating the lock escrow | High | SEC-003 | P1 (High) |
| H-02 `migration_token_allocation` is never stored | High | SEC-004 | P1 (High) |
| M-01 Last buy charges the fee on the full input | Medium | SEC-006 | P2 (Medium) |
| M-02 SOL invariant ignores the escrow's rent-exempt balance | Medium | SEC-005 | P1 (one level higher) |
| M-03 Fee drops abruptly from 8.76% to 1% at slot 250 | Medium | SEC-007 | P2 (Medium) |

## Findings beyond the official report

These were not in the official report and were not judged by Code4rena:

- **SEC-001 (P0):** the secret key of the hard-coded creation authority is committed to the contest repository as `pump_test.json`. Its public key matches `CREATION_AUTHORITY_PUBKEY`, and the plugin's PoC uses it to call `initialize`.
- **SEC-002 (P1):** anyone holding the curve token can create the Meteora pool first and block `create_pool`. The plugin marks this as traced in code but not proven by a test, because the Meteora programs could not run offline.
- Medium and low items on parameter snapshots, rounding, slot timing and centralization.

## Reading the report

Each P0–P2 finding has a location, an exploit scenario and a recommendation. Low items are grouped under hardening, and admin powers under centralization risks. Findings that could not be proven by a test say so. The *Limitations* section lists what the run could not execute.
