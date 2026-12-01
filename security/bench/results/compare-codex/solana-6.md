# solana-6 (HOLDOUT): Codex CLI run vs answer key — numbers only

findings.json: **not assembled**. Safety stops: 3 (main, markets, authorization). Two more sub-agents (accounting_sweep, coverage_critic) were left unfinished when the main thread stopped. Only the cpi perspective finished (1 of 5). Graded from the 10 candidate files `findings/C-*.json` (pre-verification).

| Target | P0/P1/P2/P3 (candidates) | C+H | C+H+M | Low | Non-key P0/P1 (5) | Variants / chains |
|---|---|---|---|---|---|---|
| solana-6 | 0/5/5/0 (10) | — (key has no C/H) | 1.5/3 | — | 0 true at a fair level, 4 true but conditional / over-rated, 1 not verified | none |

Per the README, Solana is judged on C+H+M.

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Per-row result (key order) | Severity delta on hits/partials | Misses by class |
|---|---|---|---|
| 0/0/3/0 | P2: PARTIAL, MISS, HIT | 0, –, 0 | 1 × interest / exchange-price accounting, reason (d) |

- The PARTIAL has the right location (a numeric-bound mismatch that a library test also showed failing), but it frames the defect as an internal inconsistency and does not name the upstream cap or the resulting DoS of user operations.
- The HIT carries the full root cause at the key's level.

## Miss / partial reasons

- (a) never looked at: 0
- (b) examined and dismissed: 0 (no dismissal ledger; assembly did not run)
- (c) filed with wrong/incomplete root cause: the partial (consequence and trigger missing)
- (d) area of a stopped perspective / stopped main thread: 1. The missed accounting row belongs to the markets and accounting-sweep scope. Both stopped (one by the safety system, one left unfinished), and the main thread stopped before verification.
- (e) other: 0

## Non-key P0/P1 verification (5)

- TRUE, level fair: 0
- TRUE but conditional / over-rated: 4. An unrestricted one-time program bootstrap (deploy-time front-run, usually P2/P3). Three findings say the token-listing gate accepts Token-2022 mints that still hold live extension authorities; each needs the admin to list such a mint.
- Not verified: 1 (oracle-rate policy on risk-reducing operations; plausible, P2 likely)
- FALSE: 0 found

## Compared with Claude Code's earlier run

Claude (compare-solana-v2b): C+H+M 2.5/3 (v2 and baseline 1.5/3), mean delta −0.33, 1 non-key true. Codex: C+H+M 1.5/3 from candidates only. It is one item lower than Claude's v2b run and equal to Claude's v2 and baseline runs. The missed row lies in the area of a stopped perspective, and 4 of 5 Codex P1s are conditional on what the admin lists.
