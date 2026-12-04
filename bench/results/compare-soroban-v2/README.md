# Soroban pack v2: per-target grades

sec-web3-soroban v2 (SOR-01..88, 8 protocol pages, two method lenses, invariant fuzzing) + sec-web3-common (W3-01..97) at 17a0aa5, one run per target, 2026-11-12/13. Same grading as [compare-soroban-baseline](../compare-soroban-baseline/README.md); holdout and smoke targets graded blind by a separate agent that reported numbers and item ids only.

| Target | Time | Cost (× baseline) | P0/P1/P2/P3 | C+H | C+H+M | Mean delta (hits) | Non-key P0/P1 |
|---|---|---|---|---|---|---|---|
| soroban-3 Peridot controller | 66.3 min | $28.92 (1.64×) | 2/3/21/21 | 4/4 (was 2.5) | 9/9 (was 7.5) | +0.1 | 2 true |
| soroban-4 Phoenix AMM | 27.7 min | $20.12 (1.03×) | 3/7/16/20 | 7.5/8 | 11.5/12 | −0.17 | 2 true (1 over-rated) |
| soroban-8 Axelar ITS | 24.1 min | $15.29 (1.12×) | 0/1/5/23 | — | 2/2 (was 1.5) | 0 | 1 true (the key's Low ADV-02) |
| soroban-5 OZ stellar-contracts v0.6 (holdout) | 29.3 min | $21.23 (1.08×) | 0/3/7/20 | 1/1 | 3/4 (was 3.5) | +0.67 | 3 true |
| soroban-6 DeFindex (holdout) | 49.1 min | $22.65 (1.12×) | 0/6/12/17 | 3.5/4 (was 3) | 5.5/6 (was 5) | +0.5 | 3 true |
| soroban-7 K2 price oracle (holdout) | 30.8 min | $15.90 (1.13×) | 0/4/9/20 | 2/2 | 4/5 (was 4.5) | +0.75 | 3 true, 1 false |

| Group | Metric | Baseline | v2 |
|---|---|---|---|
| Holdout | C+H | 6/7 | 6.5/7 |
| Holdout | C+H+M | 13/15 | 12.5/15 |
| Holdout | Strict P0/P1 false positives | 0 | 1 (soroban-7, cites W3-24, wrong trust model) |
| Holdout | Matched items rated one level low | 9 of 14 | 8 of 13 |
| Tuning | C+H | 10/12 | 11.5/12 |
| Tuning | C+H+M | 20.5/23 | 22.5/23 |
| Tuning | Items rated one level high | 5 | 2 (VUL-012, VUL-013) |
| Smoke | soroban-s1 Comet root cause | HIT, P0 | HIT, P0 ($17.54, 1.38×; 2 safety stops) |
| Cost | Mean per contest target | $17.5 | $20.7 (1.18×; cap 1.5×) |

Holdout C+H+M moved from 13/15 to 12.5/15: soroban-6 gained half an item, while soroban-5 lost half (a partial became a miss: the v2 run raised the candidate and dismissed it in Step 4) and soroban-7 lost half (no candidate). With three holdouts and one run each, ±0.5 is within run-to-run noise. **The main goal (holdout C+H+M above baseline) was not met**; the gains are on tuning targets, whose reports were mined for items. Holdout severity is still mostly one level low.

Two runs (batch 1 and soroban-3/4) first stopped on the bench account's session limit and were rerun; those attempts are not counted. soroban-3 exceeded the 1.5× cap on its own (66 min, many P2 candidates traced).

## Tuning targets: what changed

| Target | Ref | Baseline | v2 | Cited item or rule |
|---|---|---|---|---|
| soroban-3 | HAL-07 repay before seize clamp | MISS | HIT (P1) | SOR-43; Step 4 self-harm check |
| soroban-3 | HAL-05 panicking calls in `sum_positions_usd` | PARTIAL (P2) | HIT (P1) | W3-41; severity.md stuck-liquidation rule |
| soroban-3 | HAL-04 reward index baseline | HIT (P1) | HIT (P2) | rewards-only Medium rule |
| soroban-3 | HAL-08 stale oracle cache | HIT (P1) | HIT (P2) | "self-correcting" rule applied wrongly (fixed after the run) |
| soroban-4 | VUL-006 `belief_price` decimals | PARTIAL | PARTIAL | SOR-41 read as overflow only (retitled after the run) |
| soroban-4 | VUL-004, VUL-005 | HIT, one level high | HIT, exact | SOR-64 |
| soroban-8 | ADV-01 `invoke_contract::<()>` | PARTIAL | HIT | SOR-77 |

## Changes made after these runs (not measured)
- SOR-41 retitled to cover decimals between two tokens in price limits and invariants, not only oracle valuation (soroban-4 VUL-006).
- severity.md: the "self-correcting value" downgrade does not apply when the party who profits from the stale value decides whether the correcting call happens (soroban-3 HAL-08).
