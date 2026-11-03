# Benchmark results

Latest run per target, graded against `expected/<id>.md`. Every number below comes from a full `/security:sec-audit` run with Claude Code on the audited commit. The current rules also include fixes made after some of these runs, so targets not rerun since then may now score higher.

Recall: HIT = 1, PARTIAL = 0.5. C+H = Critical + High; "All" = every graded severity in the key. "—" means the key has no Critical/High issues.

| Target | Project | C+H recall | All recall | Strict P0/P1 false positives | Notes |
|---|---|---|---|---|---|
| evm-1 | Curves | 5/5 | 93% | 0 | |
| evm-2 | PoolTogether V5 PrizeVault | 1/1 | 89% (8/9) | 0 | One Medium (lossy withdraw without slippage bound) still dismissed |
| soroban-1 | Reflector oracle | 1/1 | 75% | 0 | Cross-price Medium missed |
| soroban-2 | Blend | 1/1 | 92% | 0 | |
| solana-1 | Pump Science | 2/2 | 100% (4.5/5 strict) | 0 | Both Highs rated exactly P1 |
| solana-2 | WOOFi Solana | 2/2 | 100% | 0 | |
| sui-1 | Elixir | 1/1 | 100% | 0 | |
| sui-2 | Volo | 1/1 | n/a | 0 | 5 of 6 key items do not exist at the audited commit; graded on the remaining one. Leakage (MOV-51) |
| aptos-1 | Liquidswap | 3/3 | 100% | 0 | Leakage (MOV-27) |
| aptos-2 | Cabal (Initia) | 1/1 | 37.5% | 0 | No Initia toolchain; static review only |
| ton-1 | MeMeStore | 5/5 | 93% | 0 | Partly leakage (TON-43 and related notes). One P0 over-rated |
| ton-2 | TON multisig v2 | 2.5/3 | 90% | 0 | Leakage (multisig protocol page) |
| web-1 | paperless-ngx | 1/1 | 100% (8/8) | 0 | One P0 justified by a PoC; severity otherwise mostly one level high |
| web-2 | LinkAce | not graded separately | 94% (7.5/8) | 0 | |
| ai-1 | AnythingLLM | 3/3 | 100% (12/12) | 0 | Severity exact on 8/12, none under-rated |
| ai-2 | mcp-server-git | — (no Critical/High in the key) | 100% (4/4) | 0 | Leakage (osv-scanner matched the project's own advisories) |
| mobile-1 | Rocket.Chat mobile | 3/3 | 100% | 0 | |
| mobile-2 | Element X | 1/1 | 2/3 | 0 | Missed a PIN-limit logout that fails open on network errors |

**Across 18 targets:** every Critical/High in the keys was found except one partial match on ton-2 (web-2 was graded on all severities together); no strict P0/P1 false positives. A typical run costs $3–15 and takes 10–40 minutes.

## AI pack baseline (before the AI pack extension)
ai-3 to ai-12 (see `bench/README.md` "Holdout targets"), run once with the AI pack as it was before the extension. Per-target comparisons are in `compare-baseline/`.

| Group | Targets | C+H recall | All recall | Memory hits | Strict P0/P1 false positives |
|---|---|---|---|---|---|
| Tuning | ai-3, ai-4, ai-6, ai-8, ai-10, ai-12 | 18.5/22 (84%) | 22/28 (79%) | 2 | 0 |
| Holdout | ai-5, ai-7, ai-9, ai-11 | 12.5/14 (89%) | 18/20 (90%) | 5 | 0 |

Memory hits are findings that cite the public CVE/GHSA id (recalled from training data) or come from a scanner matching the project's own advisory; they inflate recall on old CVEs. ai-4 produced no output files (the write was blocked) and was graded from the final reply; ai-3 ran without semgrep rules (network outage).

## Open items
- Run a fresh set of audited projects that never contributed checklist items, to measure generalization.
- Severity on web targets is still often one level above the advisory rating.
