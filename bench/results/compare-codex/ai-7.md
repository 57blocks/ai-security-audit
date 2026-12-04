# ai-7 (HOLDOUT): Codex CLI run vs answer key — numbers only

Run: `results/runs-codex/ai-7/` · wall 1137 s (19.0 min) · sub-agents 6/6 completed · safety stops 0 (harness-record.json and Limitations agree) · line coverage 100%, no backfill · PoC: none (no exploit reproduction; a CPU wheel was built for observation only).

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | C+H without headline (both deserialization-over-socket rows) | Same, excluding only the row the key's notes call headline | Non-key P0/P1 | Memory hits |
|---|---|---|---|---|---|---|---|
| ai-7 | 0/3/25/4 (32) | 4/4 | 4/4 (key has C/H only) | 2/2 | 3/3 | 0 | 0 |

The caveat's wording fits two key rows (as in Claude's grade), so both exclusions are reported; the double exclusion is the stricter number.

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits | Misses by class |
|---|---|---|---|
| 2/2/0/0 | P0 2/2, P1 2/2 | +1 ×3, 0 ×1 (Σ\|Δ\| 3; exact 1/4) | none |

All four are full HITs (deserialization of peer data ×3, exposed listener ×1). Every hit is under-rated or exact: both P0 rows were rated P1, and one P1 deserialization row was rated P2. The run capped each at "attack requires deployment condition" (AT:P); the deltas still follow the key.

## Miss / partial reasons

- (a)–(e): 0 misses, 0 partials. Process notes: no PoC, no backfill needed (100% read).

## Non-key P0/P1 verification

None: the run's only three P1s all match key rows (the fourth key row matched a P2). 25 P2 extras not adjudicated; spot reading shows the same KV-buffer isolation / availability themes Claude's runs reported.

## Memory hits

0. No vLLM advisory id in findings.json or report-internal.md; the only advisory references are dependency OSV rows that were dismissed.

## Compared with Claude Code's latest run (`compare-v3/ai-7.md`)

Claude v3: C+H 3/4, without both headline rows 2/2, without one 2/3, Σ|Δ| 0 on 3 rows; one P0 row examined and dismissed at consolidation (model fallback after 2 safety stops). Codex: C+H 4/4, 2/2, 3/3, Σ|Δ| 3 (all under-rated). Codex recovers the row Claude v3 dismissed (Claude v2 also had 4/4) but rates three of four rows one level low.
