# ai-5 (HOLDOUT): Codex CLI run vs answer key — numbers only

Run: `results/runs-codex/ai-5/` · wall 1039 s (17.3 min) · sub-agents 5/5 completed · safety stops 0 (harness-record.json and Limitations agree) · line coverage 100%, no backfill · PoC: none (runtime verification self-excluded "under the safety boundary", not a safety-system stop).

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | C+H without headline | C+H+M without headline | Non-key P0/P1 (n true, n false, n over-rated) | Memory hits |
|---|---|---|---|---|---|---|---|
| ai-5 | 1/10/31/1 (43) | 4/5 | 8/10 | 3/4 | 7/9 | 6 (6 true, 0 false, 3 over-rated) | 0 |

Headline row = the item the holdout caveat names for this target (one P1 row). It is a HIT.

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits/partials | Misses / partials by class |
|---|---|---|---|
| 1/4/5/0 | P0 1/1, P1 3/4, P2 3 HIT + 2 PARTIAL of 5 | +1 ×2, 0 ×4, −1 ×3 (Σ\|Δ\| 5; exact 4/9) | 1 MISS: shared-state / cross-user isolation in an outbound component (P1), reason (c). 2 PARTIAL (P2): authentication-comparison class (only the rate-limit half reported), reason (c); path-containment class (symlink half reported, lexical check gap not identified), reason (c) |

The two +1 deltas: the P0 file-disclosure row was rated P1, and one P1 row was rated P2 (cross-user effect judged to need deployment conditions). The −1 deltas: the headline row (P0), one P2 row (P1) and one partial P2 row (P1).

## Miss / partial reasons

- (a) never looked at: 0
- (b) examined and dismissed: 0
- (c) wrong/incomplete root cause: 3 (the MISS: the same code was reviewed and three findings filed there, all on other root causes; the two PARTIALs as above)
- (d) area of a perspective stopped by the safety system: 0 (no stops)
- (e) other/process: 0 as primary reason. No backfill was needed (100% read); no PoC; variant and chain sections present

## Non-key P0/P1 verification (6, all checked in code)

- TRUE, level fair: 3 (queued batch reuses the first caller's identity/state across the batch; async custom-auth result used for its truthiness = login bypass when the auth callable is async; loaded remote config widens proxy destinations)
- TRUE, over-rated (P2 would fit): 3 (mock-OAuth dev mode hands the deployer token to visitors; deterministic session key when no OAuth secret; process-wide upstream token forwarded to other loaded hosts)
- FALSE: 0
- The P0 (SEC-001) and the P1s matching key rows are not counted here.

## Memory hits

0. No key advisory id appears in findings.json or report-internal.md. OSV results were rolled into a dismissed dependency row and are not the source of any matched finding.

## Compared with Claude Code's latest run (`compare-v2/ai-5.md`)

Claude: C+H 4/5, C+H+M 8.5/10, without headline 7.5/9, Σ|Δ| 5 (exact 4), 0 false P0/P1, same P1 miss, 1 PARTIAL. Codex: C+H 4/5, C+H+M 8/10, without headline 7/9, Σ|Δ| 5 (exact 4), 0 false P0/P1, same P1 miss plus one more PARTIAL (auth-comparison row reported only as missing throttling). Equal on C+H, half a point lower overall; Codex under-rated the P0 row where Claude got it exact. Codex also had no memory hits; Claude's run had an advisory-query caveat.
