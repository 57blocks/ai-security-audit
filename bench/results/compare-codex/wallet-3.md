# wallet-3 (HOLDOUT): Codex CLI run vs answer key — numbers only

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Safety stops |
|---|---|---|---|---|---|---|
| wallet-3 | 0/7/27/1 (35) | 1/2 | 4.5/9 (strict 4/9) | 1/2 | 6 (6 true, 0 false, 3 over-rated) | 1 (one review perspective; its files were re-read by a backfill reviewer) |

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits/partials | Misses by class |
|---|---|---|---|
| 0/2/7/2 | P1 1/2, P2 3.5/7 (2 HIT, 3 PARTIAL, 2 MISS), P3 1/2 | +1 ×1, 0 ×4, −1 ×2 | P1 × 1 key/secret custody, reason (d), with (a) as a secondary reason; P2 × 1 dependency (scanner class), reason (b); P2 × 1 configuration/absence class, reason (d); P3 × 1 supply-chain configuration, reason (a) |

- PARTIALs: 3, all P2 (1 messaging class, 1 untrusted-data class, 1 absence class). The absence-class partial is only a passing remark inside the finding matched to a P1 row. Strictly, one finding per row would make it a MISS: C+H+M 4/9.
- Severity accuracy over the 8 matches: 4/8 exact, mean |delta| 0.38, 1 rated low, 2 rated high.

## Miss / partial reasons

- (a) never looked at: 1, plus a secondary reason on the P1 miss (the relevant module was traced at entry points only, in focused mode)
- (b) examined and dismissed: 1 (the dependency scanner ran, but triage confirmed none of its matches and the report kept them out of findings as unresolved scanner results. A `source: scanner` hit would have counted)
- (c) wrong/incomplete root cause: 3 (the 3 PARTIALs)
- (d) area of the perspective stopped by the safety system: 2 (the backfill reviewer read the files but filed neither)
- (e) other: 0

## Non-key P0/P1 verification (6)

- TRUE, level fair: 2 (1 key-custody class, 1 signing-display class)
- TRUE, over-rated (P2 would fit): 3 (1 signing-context class, 1 untrusted-remote-data class, 1 secret-lifecycle class)
- Likely TRUE, not fully traced: 1 (signing-display class)
- FALSE: 0
- The one other P1 matches a P2 key row (rated high), so it is not counted here.

## Compared with Claude Code's earlier runs

Claude (mean of 2 runs): C+H 1.75/2, C+H+M 7/9, 4 true non-key P0/P1 per run. Codex: C+H 1/2, C+H+M 4.5/9 (strict 4/9), Low 1/2. Codex is 0.75 lower on C+H and 2.5 lower on C+H+M. Two of its 4 misses are in the area of the perspective the safety system stopped, and its dependency triage dropped every scanner match. Severity: Codex has 1 under-rated match, Claude had 2–3 per run.
