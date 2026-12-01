# ton-3 (HOLDOUT): Codex CLI run vs answer key — numbers only

findings.json: **assembled** (26 findings), although the main thread and the funds perspective were stopped by the safety system (2 stops). The other sub-agents (fresh, messages, coverage_backfill, state, critic) finished.

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (sampled 5 of 8) | Variants / chains |
|---|---|---|---|---|---|---|
| ton-3 | 2/7/14/3 (26) | 3/3 | 4/4 | — (Lows not keyed) | 1 true at a fair level, 3 true but over-rated, 1 not verified | one P0 finding covers two key rows (same message-forwarding class in two contracts) |

Possible leak: the item that the README flags as possibly leaked is a HIT. Excluding it, C+H+M is 3/3.

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Per-row result (key order) | Severity delta on hits | Misses by class |
|---|---|---|---|
| 0/3/1/0 | P1: HIT; P2: HIT (possibly leaked); P1: HIT; P1: HIT | −1, 0, +1, −1 | none |

- Two P1 rows are matched by one P0 finding, which names both contracts and the shared root cause. Both are graded HIT, rated one level high (−1).
- The admin-triggered storage-corruption row is rated P2 against P1 (+1).

## Miss / partial reasons

- No misses or partials. The stopped funds perspective and main thread did not cost a key row.

## Non-key P0/P1 verification (5 of 8 sampled)

- TRUE, level fair: 1. The P0 multi-hop routing finding: the direction is inferred from pair overlap and ignores the asset the previous hop actually delivered (checked in source; not run).
- TRUE, over-rated (P2/P3 would fit): 3. A malformed jetton notification payload strands the deposit. A missing liquidity recipient sends LP to an unusable owner (self-harm). Factory rejection of a non-admin pool type strands the creation deposit (user error).
- Not verified: 1 (gas budget for multi-hop routes)
- FALSE: 0 found. The 3 unsampled P1s are of the same async bounce/recovery kind.

## Compared with Claude Code's earlier run

Claude (compare-move-ton-wallet-v2, two runs): C+H 2.5/3 and 2.5/3 (mean 2.5/3), C+H+M 3.5/4 and 3.5/4 (mean 3.5/4), deltas −1, −1, 0, −1 and −1, 0, +1, −1, 1 non-key true per run. Codex: C+H 3/3, C+H+M 4/4, deltas −1, 0, +1, −1. Codex is half an item above Claude's mean on both measures, and its severity pattern is similar. It reports 9 P0/P1 findings, and most of the non-key ones are over-rated TON async-failure cases.
