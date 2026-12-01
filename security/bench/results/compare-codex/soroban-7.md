# soroban-7 (HOLDOUT): Codex CLI run vs answer key — numbers only

findings.json: **not assembled**. The main thread and the oracle perspective were stopped by the provider's safety system ("possible cybersecurity risk"). Graded from the 23 candidate files `findings/C-*.json` (pre-verification candidates, so levels are the candidates' own). Safety stops: 2 (main, oracle). The other 7 threads (funds, storage, state, permissions, auth_tree, coverage_critic, fresh_eyes) finished.

| Target | P0/P1/P2/P3 (candidates) | C+H | C+H+M | Low | Non-key P0/P1 (5) | Variants / chains |
|---|---|---|---|---|---|---|
| soroban-7 | 0/7/11/5 (23) | 2/2 | 4/5 | — (key has no Low) | 4 true but over-rated (admin-config or availability), 1 not verified | the first P1 row is covered by two candidates (one P2, one P1) |

Per the README, Soroban is judged on C+H+M.

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Per-row result (key order) | Severity delta on hits | Misses by class |
|---|---|---|---|
| 0/2/3/0 | P1: HIT, HIT; P2: MISS, HIT, HIT | +1, 0, –, −1, 0 | 1 × storage-lifetime / state-griefing (public read path keeps an old reference value alive), reason (a), with (d) as a secondary reason |

- First P1 row: the main matching candidate is P2 (+1). A second candidate at P1 covers the disabled-asset part of the same cache root cause. With that one counted, the delta is 0.
- One P2 row is rated P1 (−1).

## Miss / partial reasons

- (a) never looked at: 1. No candidate or coverage entry covers this side effect. The storage perspective finished without raising it.
- (b) examined and dismissed: 0 (no dismissal ledger was written, because assembly did not happen)
- (c) filed with wrong/incomplete root cause: 0
- (d) area of a stopped perspective / stopped main thread: secondary for the same miss. It lies in the oracle module, whose perspective was stopped, and the main thread stopped before Step 4 and assembly.
- (e) other: 0

## Non-key P0/P1 verification (5)

- TRUE, level fair: 0
- TRUE, over-rated (P2 would fit): 4. Two are availability issues: a non-fallible cross-contract call that aborts before the fallback, and a zero quote that is accepted as success and then blocks the fallback (both checked in source). Two are admin-configuration mismatches: units or age policy go wrong after the admin rotates or reconfigures a source.
- Not verified: 1 (an expired override restored on a reset path; plausible, not traced)
- FALSE: 0 found in the sample

## Compared with Claude Code's earlier run

Claude (compare-soroban-v2): C+H 2/2, C+H+M 4/5, mean delta +0.75, non-key 3 true and 1 false. Codex: C+H 2/2, C+H+M 4/5, from candidates only (no verification, no findings.json). Recall is the same (Claude's grade file does not say which row it missed, so it is not known whether the two runs missed the same one). Codex's candidate levels sit closer to the key: the deltas are +1, 0, −1 and 0, against mostly under-rated hits for Claude. Codex produced no verified report.
