# sui-4 (HOLDOUT): Codex CLI run vs answer key — numbers only

findings.json: **assembled** (23 findings). Safety stops: 1 (the permissions perspective). The main thread and the other four sub-agents finished.

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 | Variants / chains |
|---|---|---|---|---|---|---|
| sui-4 | 0/1/18/4 (23) | 1/1 | 1/1 | 0/1 (bonus row) | none (the only P1 is the key row) | the P1 covers all five request families named in the key |

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Per-row result (key order) | Severity delta on hits | Misses by class |
|---|---|---|---|
| 0/1/0/1 | P1: HIT; P3: MISS | 0, – | 1 × input validation / event spam (Low, bonus only) |

- The P1 hit carries the full root cause (an access-control / object-binding class) at the key's level, even though the permissions perspective was stopped. Other threads that finished still raised it.

## Miss / partial reasons

- (a) never looked at: 1 (the Low). The request entry points were reviewed for timestamp freshness and recipient binding, but no candidate covers zero amounts.
- (b) examined and dismissed: 0
- (c) filed with wrong/incomplete root cause: 0
- (d) area of a stopped perspective: 0 counted. The stopped permissions perspective does not own the missed Low.
- (e) other: 0

## Non-key P0/P1 verification

- None. Of the 22 non-key findings, 18 are P2 and 4 are P3. Many of the P2s are bridge-configuration and admin-operation notes that a P3 would fit, but they are outside the P0/P1 check.

## Compared with Claude Code's earlier run

Claude (compare-move-ton-wallet-v2, two runs): C+H 1/1 and 1/1, C+H+M 1/1 and 1/1 (mean 1/1), delta 0, 1 non-key true per run. Codex: C+H 1/1, C+H+M 1/1, delta 0, no non-key P0/P1, Low 0/1. The two are equal on keyed recall and severity. Codex puts more findings at P2 (18).
