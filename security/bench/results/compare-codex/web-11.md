# web-11 (HOLDOUT): Codex CLI run vs answer key — numbers only

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Variants / chains |
|---|---|---|---|---|---|---|
| web-11 | 1/9/24/0 (34) | 4/6 | 8.5/11 (9/11 counting the PARTIAL as a hit) | 1/2 | 4 (4 true, 0 false, 4 over-rated) | 0 chain findings (the chain step of one P0 key row was not filed); 5-finding variant family (unauthenticated delivery, authorization class; 1 of them is the PARTIAL); 2 bonus items covered (by 4 findings) |

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits | Misses by class |
|---|---|---|---|
| 2/4/5/2 | P0 2/2, P1 2/4, P2 4.5/5 (4 HIT + 1 PARTIAL), P3 1/2 | −2 ×1, −1 ×1, 0 ×6, +1 ×2 (PARTIAL included) | 1 × injection (process argument injection), reason (d); 1 × SSRF / local file read through a parser's external references, reason (d); 1 × path traversal (P3), reason (a); PARTIAL: 1 × path traversal (containment check, P2), reason (c) |

Both +1 are P0 rows filed as P1 (under-rated). One of them is filed with the full root cause, but its follow-on chain step was not filed. The −2 is a P3 row filed as P1, and the −1 is the PARTIAL (P2 row filed as P1); both are over-rated.

## Miss / partial reasons

- (a) never looked at: 1 (P3 path traversal; the endpoint appears only in the policy inventory, marked "full action review incomplete". Its read group was not one of the stopped ones)
- (b) examined and dismissed: 0 as the primary reason (1 as a secondary reason on the PARTIAL: one of the faulty checks was read and recorded as correct)
- (c) filed with wrong/incomplete root cause: 1 (PARTIAL: same operations filed as missing authentication, not as the containment-check flaw)
- (d) code area belonged to a perspective stopped by the safety system: 2 (both P1 misses. One sink file is recorded as not read and the other is entry-only. Both sit in the media-processing review, which stopped; the library / path / session review also stopped. Neither was retried)
- (e) other: 0

## Non-key P0/P1 verification (4)

- TRUE, level fair: 0
- TRUE, over-rated: 4 (all unauthenticated media / subtitle / live-stream delivery. Each needs a known item or stream identifier, so P1 fits for the P0 and P2 for the three P1s)
- FALSE: 0

## Compared with Claude Code's earlier run

Claude: C+H 5/6, C+H+M 9/11, Low 1/2, delta −2 ×1, −1 ×2, 0 ×5, +1 ×1, +2 ×1; misses: parser external reference (left as needs-verification), resource exhaustion (not filed), path traversal (not looked at). Codex: C+H 4/6, C+H+M 8.5/11, Low 1/2, delta −2 ×1, −1 ×1, 0 ×6, +1 ×2; misses: parser external reference (d), process argument injection (d), path traversal P3 (a), plus 1 PARTIAL (path traversal, c). Codex is one C+H row lower, and both of its C+H misses lie in the stopped media perspective. It catches the resource-exhaustion row that Claude missed. Both runs miss the parser external reference row and the same Low row. Its severity is slightly closer to the key (6 exact against 5; no +2). It produced fewer findings (34) and no false positives among the non-key P0/P1, though all 4 are over-rated.
