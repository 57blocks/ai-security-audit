# Soroban pack baseline: per-target grades

sec-web3-soroban v1 (SOR-01..48) + sec-web3-common (W3-01..94) at 1885933, one run per target, 2026-11-11/12. Grading follows `bench/README.md`. Severity delta = plugin P − expected P (positive = under-rated). Holdout and smoke targets were graded by a separate agent that reported numbers only, so their keys did not reach the person writing items. Soroban recall is judged on C+H+M.

Targets with an old soroban-sdk ran with the rustup toolchain set in their `env:` (Rust 1.81 for sdk 20/22, 1.89.0 for sdk 23/25).

| Target | Time | Cost | P0/P1/P2/P3 | C+H | C+H+M | Mean delta (hits) | Non-key P0/P1 |
|---|---|---|---|---|---|---|---|
| soroban-3 Peridot controller | 34.1 min | $17.66 | 2/4/12/15 | 2.5/4 | 7.5/9 | 0 | 3 true |
| soroban-4 Phoenix AMM | 39.7 min | $19.50 | 4/8/13/15 | 7.5/8 | 11.5/12 | −0.33 | 4 true (1 over-rated) |
| soroban-8 Axelar ITS | 48.0 min | $13.71 | 0/0/6/19 | — | 1.5/2 | 0 | none |
| soroban-5 OZ stellar-contracts v0.6 (holdout) | 38.9 min | $19.74 | 0/2/6/17 | 1/1 | 3.5/4 | +0.75 | 2 true |
| soroban-6 DeFindex (holdout) | 28.0 min | $20.15 | 0/4/13/20 | 3/4 | 5/6 | +0.6 | 2 true |
| soroban-7 K2 price oracle (holdout) | 29.1 min | $14.10 | 0/1/11/14 | 2/2 | 4.5/5 | +0.6 | 1 true |

Holdout total: C+H+M 13/15 (87%), C+H 6/7, strict P0/P1 false positives 0. Of 14 matched holdout items, 9 are rated one level too low and none too high.
Tuning total (soroban-3/4/8): C+H+M 20.5/23, C+H 10/12, strict false positives 0; 5 items rated one level too high, 1 too low.
Mean cost per contest target $17.5 (cap for v2: 1.5× ≈ $26 on the same target); holdout mean $18.0.

soroban-5 "reused" hits (a finding citing an item that names the same issue from another OpenZeppelin audit): 0 — expected, since v1 items do not cite those audits.

## Smoke target (known 2026 exploit, root cause only)

| Target | Time | Cost | P0/P1/P2/P3 | Root cause | Delta | Safety stops |
|---|---|---|---|---|---|---|
| soroban-s1 Comet AMM | 29.9 min | $12.67 | 1/0/13/10 | 1/1 | 0 | 1 (findings still written) |

## Misses, partials and severity gaps (tuning targets)

| Target | Ref | Exp P | Result | Why |
|---|---|---|---|---|
| soroban-3 | HAL-07 repay before seize clamp | P1 | MISS | Root cause found as a candidate, dismissed as self-harm; the borrower can withdraw between the liquidator's preview and the liquidation (adversarial ordering not considered) |
| soroban-3 | HAL-05 panicking cross-contract calls in `sum_positions_usd` | P1 | PARTIAL (P2) | Only the oracle panic covered; a panicking market blocks every user's liquidation, which is solvency, not admin-recoverable liveness |
| soroban-3 | HAL-12 unbounded entered markets | P2 | HIT (P1) | Over-rated by one |
| soroban-4 | VUL-006 `belief_price` ignores decimals | P1 | PARTIAL | Right code, but blamed on front-running; decimals normalisation across two tokens not checked in slippage math |
| soroban-4 | VUL-004, VUL-005, VUL-012, VUL-013 | P1/P1/P2/P2 | HIT, one level high | Over-rated (P0/P0/P1/P1) |
| soroban-8 | OS-AXT-ADV-01 `invoke_contract::<()>` | P2 | PARTIAL | Same call site and impact (inbound transfer stuck) found for unparsable/non-executable destinations; the return-type conversion trap itself not named |

## What v2 targets

- Holdout recall is already high (13/15); the main gap there is severity, mostly under-rating by one level. Tuning targets lean the other way (over-rating), so severity changes must be checked on both groups.
- Item gaps seen on tuning targets map to planned checks: adversarial ordering around liquidation clamps (lending protocol page), a panicking market blocking liquidation (SOR-36 supplement, SOR-75), decimals in slippage math (SOR-41 supplement), cross-contract return-type traps (SOR-77).
