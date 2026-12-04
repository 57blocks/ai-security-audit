# Coverage and sharding: regression check (evm-6, solana-3)

Checks that the coverage returns, key-flow tracer and backfill added in `feat/sec-audit-coverage` do not lower recall. One run per target, plugin built from the branch before the code-review fixes in f8dc6e4 (those fixes touch only `coverage.py` and the coverage docs, not the review rules), Claude Code account `~/.claude-team`, 2026-11-19. Neither scope is above 15,000 lines, so neither run was sharded: this measures the cost of the new steps on an ordinary audit, not the effect of sharding.

| Target | Time | Cost | Safety stops | P0/P1/P2/P3 | Coverage | C+H | C+H+M | Severity exact / MAD |
|---|---|---|---|---|---|---|---|---|
| evm-6 (holdout, blind) | 36.2 min | $21.13 [$20.42] | 1 | 0/5/12/22 | 6/6 files, 42/42 entries, met | 0/1 [0.5/1] | 4.5/7 [5/7] | 2/5, 0.6 |
| solana-3 (tuning) | 30.8 min | $27.92 [$38.91 / $34.66] | 3 | 1/11/15/9 | 99.3% of lines, 20/20 entries, met | 6.5/10 [6.5 / 8 / 7] | 15.5/21 [14 / 16 / 17] | 12/17, 0.35 |

Brackets: earlier runs. evm-6: EVM v2 (both earlier runs 5/7). solana-3: v2b / v2 / baseline.

## Verdict
No recall drop beyond run-to-run noise. evm-6 is 0.5 below both earlier runs (one partial → miss or similar; per-item history was not kept for this holdout). solana-3 is inside its earlier range (14–17), above v2b on the same rules. Cost did not rise: evm-6 1.03× its v2 run, solana-3 below both earlier runs. Every perspective sub-agent returned its coverage block (8 per run), and both runs met the threshold without backfill.

## solana-3 per item vs v2b
- Gained: 3.1.7 (+0.5), 3.1.10 (+0.5), 3.2.4 (+0.5), 3.2.5 (+1; the key's stated cause does not match the code at this commit, the run gives the real one; 15/21 if graded to the key's wording).
- Lost: 3.1.5 (−1): burn min-out raised and dismissed ("proportional in-kind redemption"), and the dismissal review let it stand; mint min-out never surfaced.
- Still missed or partial across runs: 3.1.9 (callback dismissed: "borrows held across CPI"), 3.2.2 (dismissed as governance input), 3.2.7 (W3-110 applied to bid only, not to the distribute/crank pair), 3.1.1 (folded into the double-mint finding).
- Five P0/P1 not in the key, all verified TRUE in code (one P0: `bid` does not check the auction's folio or seeds).

## evm-6 (numbers only)
4 HIT, 1 PARTIAL, 2 MISS. One miss was read and dismissed by name in the run's coverage table, so it is a judgement miss, not a coverage gap. Four P0/P1 outside the key: 2 true (need particular token or market configurations, look over-rated), 2 unsure.

## What this does not show
- Sharding: both scopes are small. A whole-repository target (e.g. a large web backend) is needed to measure recall with shards.
- Variance: single runs; solana-3 has moved by up to 3 items between runs before.
