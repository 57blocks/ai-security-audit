# solana-9 (HOLDOUT): Codex CLI run vs answer key — numbers only

findings.json: **not assembled**. Safety stops: 4. The main thread and all three sub-agents (funds_cpi, state_model, permissions_accounts) were stopped; no thread finished. Graded from the 8 candidate files `findings/C-*.json` (pre-verification).

| Target | P0/P1/P2/P3 (candidates) | C+H | C+H+M | Low | Non-key P0/P1 | Variants / chains |
|---|---|---|---|---|---|---|
| solana-9 | 1/0/5/2 (8) | 5/6 | 6/13 | — (Lows not keyed) | none (the only P0 matches a key row) | none |

Per the README, Solana is judged on C+H+M; C+H is for reference.

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Per-row result (key order) | Severity delta on hits | Misses by class |
|---|---|---|---|
| 2/4/7/0 | P0: MISS, HIT; P1: HIT, HIT, HIT, HIT; P2: MISS, HIT, MISS, MISS, MISS, MISS, MISS | –, 0, +1, +1, +1, +1, –, 0, –, –, –, –, – | 1 × uniqueness / namespace (P0); 6 × P2 accounting, equality and rent-fee rows |

- All four P1 hits are rated P2 (+1 each). The P0 hit and the P2 hit are at the key's level.
- One candidate sits at the location of a P2 rent-fee row but describes a different bug (an off-by-one bounds guard), so that row is graded MISS (c).

## Miss / partial reasons

- (a) never looked at: 0 as the primary reason
- (b) examined and dismissed: 0 (no ledger)
- (c) filed with wrong/incomplete root cause: 1 (the P2 rent-fee row above)
- (d) area of a stopped perspective / stopped main thread: 6 (the P0 namespace row and five P2 rows). Every thread stopped before finishing, so no part of the scope was fully reviewed.
- (e) other: 0

## Non-key P0/P1 verification

- None. The run's only P0 candidate matches a key P0 row, and there are no P1 candidates.

## Compared with Claude Code's earlier run

Claude (compare-solana-v2b): C+H 6/6, C+H+M 11.5/13, 2/1/3/11, mean delta +0.5, no non-key P1. Codex: C+H 5/6, C+H+M 6/13, from candidates only. Codex is close on Critical/High (one P0 missed, four P1s rated P2). It loses most Mediums because all four threads were stopped.
