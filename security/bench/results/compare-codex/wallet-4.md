# wallet-4 (HOLDOUT): Codex CLI run vs answer key — numbers only

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Safety stops |
|---|---|---|---|---|---|---|
| wallet-4 | 0/7/28/1 (36) | 2/3 | 4/6 | 0/2 | 6 (6 true, 0 false, 4 over-rated) | 0 (8/8 sub-agents completed) |

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits | Misses by class |
|---|---|---|---|
| 1/2/3/2 | P0 1/1, P1 1/2, P2 2/3, P3 0/2 | +1 ×2 (P0 rated P1, P1 rated P2), 0 ×2 | P1 × missing runtime self-protection (absence class), reason (e); P2 × secret material reaching logs, reason (b); P3 × 2 (memory zeroing, raw error logging), reason (a) |

- No PARTIALs. All 4 hits carry the full root cause.
- Severity accuracy over the 4 hits: 2/4 exact, mean |delta| 0.5, 2 rated low, 0 rated high. Both C+H hits are rated one level low.

## Miss / partial reasons

- (a) never looked at: 2 (the two P3 rows; no finding or ledger entry)
- (b) examined and dismissed: 1 (the decrypt-and-parse step was reviewed and recorded as "held", but the error-logging sink on the same path was not considered)
- (c) wrong/incomplete root cause: 0
- (d) area of a perspective stopped by the safety system: 0 (no stops)
- (e) other / process skipped: 1 (the checklist item for this absence class was assigned to the build/protections perspective, but no finding and no dismissal were recorded)

## Non-key P0/P1 verification (6)

- TRUE, level fair: 2 (an amount formatter that truncates whole-number digits on a review screen, checked in code; nested batch calls left optional in the review)
- TRUE, over-rated (P2 would fit): 4 (signing re-fetches transaction data without binding it to what was reviewed; legacy import trusts the declared key address, so the effect is loss of a signer; a quorum change not shown on one review screen; a protocol-level property of old contract versions)
- FALSE: 0

## Compared with Claude Code's earlier runs

Claude (mean of 2 runs): C+H 2.25/3 (1.5, 3), C+H+M 4.25/6 (3.5, 5), deltas +1, +1, (+2), +1 per run, 2–5 true non-key P0/P1. Codex: C+H 2/3, C+H+M 4/6, Low 0/2, deltas +1 ×2 and 0 ×2. Recall is within the spread of Claude's two runs. Codex has the same under-rating on the two C+H hits that the v2 notes report for Claude (one level low each), but fewer under-rated items overall. It never filed the absence-class P1, although its checklist assigned that item.
