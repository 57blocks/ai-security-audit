# evm-6 (HOLDOUT): Codex CLI run vs answer key — numbers only

findings.json: **assembled** (34 findings). Safety stops: 0; all 5 sub-agents and the main thread finished.

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (sampled 5 of 8) | Variants / chains |
|---|---|---|---|---|---|---|
| evm-6 | 0/9/21/4 (34) | 1/1 | 5.5/7 | — (key has no Low) | 0 true at a fair level, 4 true but conditional / over-rated, 1 false (design) | none; 2 findings split one key row's location |

Per the README, the EVM holdouts are judged on C+H+M (one High across all EVM holdouts); C+H is for reference.

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Per-row result (key order) | Severity delta on hits/partials | Misses by class |
|---|---|---|---|
| 0/1/6/0 | P1: HIT; P2: PARTIAL, HIT, MISS, HIT, HIT, HIT | +1, 0, 0, –, −1, 0, 0 | 1 × interface-conformance / availability (view function can revert), reason (c) |

- The P1 hit is rated P2 (+1). The finding has the right mechanism (a share-accounting / rounding class) but treats it as accounting drift rather than an unbacked-issue exploit.
- The PARTIAL is a P2 bad-debt-handling row: two findings sit on the right function but the run judged the value bounded and did not reach the repeatable abuse in the key.
- One P2 hit is rated P1 (−1).

## Miss / partial reasons

- (a) never looked at: 0
- (b) examined and dismissed: 0 (no matching row in the 134-row dismissed ledger)
- (c) filed with wrong/incomplete root cause: 1 miss + 1 partial. The miss: a finding at the same code path describes a different failure, not the revert that violates a standard's no-revert requirement. The partial: right location, impact judged bounded.
- (d) area of a stopped perspective or the stopped main thread: 0 (no stops)
- (e) other: 0

## Non-key P0/P1 verification (5 of 8 sampled)

- TRUE, level fair: 0
- TRUE but conditional / over-rated (P2–P3 would fit): 4 (reentrancy on hook-bearing collateral, which depends on the token the market creator picks; PSM and collateral sharing one balance only if configured with the same token; fee-on-transfer collateral; stale-price unwind that keeps liquidations on, which the code does on purpose)
- FALSE: 1 (PSM valued at par during a depeg: intended PSM behaviour, not a defect)
- Not sampled: 3 (PSM mint above net backing, L2 sequencer guard, negative-rebase collateral). The sequencer and rebase findings are generic token or chain conditions of the same conditional kind.

## Compared with Claude Code's earlier run

Claude (compare-evm-v2): C+H 0.5/1, C+H+M 5/7, 0/5/10/26, 5 non-key P1 true. Codex: C+H 1/1, C+H+M 5.5/7, 0/9/21/4. Codex is half an item higher on each measure. It ran with no safety stops but reported more P1s, most of them conditional (dependent on token type or configuration), and one is intended design.
