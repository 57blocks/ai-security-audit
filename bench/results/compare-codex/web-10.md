# web-10 (HOLDOUT): Codex CLI run vs answer key — numbers only

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Variants / chains |
|---|---|---|---|---|---|---|
| web-10 | 2/22/34/2 (60) | 7/7 (strict 6.5/7) | 8/8 | 1/1 | 13 (12 checked at random: 11 true, 1 false, 5 over-rated) | 0 chain findings; 5 variant findings on key rows (authorization class: 2 extra on one row, 1 extra on a second, 1 sibling of a third); 3 bonus items covered (by 10 findings) |

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits | Misses by class |
|---|---|---|---|
| 0/7/1/1 | P1 7/7 (strict 6.5/7), P2 1/1, P3 1/1 | −3 ×1, −1 ×1, 0 ×6, +1 ×1 | none |

No MISS. One P1 row (authorization class, missing role check) is a HIT on its main half and filed one level low (+1); under strict scoring it is a PARTIAL (0.5), because only one of its two operations was filed. The other operation was looked at only for a scanner verb rule and was not filed. The −3 is the P3 row, filed as P0 (over-rated); the −1 is a P2 row filed as P1 (over-rated).

## Miss / partial reasons

- (a) never looked at: 0
- (b) examined and dismissed: 0 as the primary reason (1 as a secondary reason on the strict PARTIAL: the unfiled operation was examined only for a scanner verb rule)
- (c) filed with wrong/incomplete root cause: 1 (strict only: filed for one of the two operations)
- (d) code area belonged to a perspective stopped by the safety system: 0 (2 stops: the access-control / business-state perspective and the injection / browser perspective; all key rows were still covered)
- (e) other: 0

## Non-key P0/P1 verification (13 found; 12 checked at random)

- TRUE, level fair: 6 (4 authorization / tenant isolation, 1 credential exposure, 1 stored XSS)
- TRUE, over-rated (P2 would fit; P1 for the P0): 5 (1 P0 credential-verifier exposure that lacks the salt needed for offline guessing, 1 audit-log forgery, 2 cross-tenant / stale permission resolution, 1 anonymous read of sent messages by ID)
- FALSE: 1 (credential forwarding to a server-advertised follow-up endpoint; only the already-trusted configured server can redirect it, so no trust boundary is crossed)
- Not checked: 1 (authorization class)
- 3 of the 11 TRUE findings fall under bonus items.

## Compared with Claude Code's earlier run

Claude: C+H 7/7 (strict 6.5/7), C+H+M 8/8, Low 1/1, delta −3 ×1, −1 ×2, 0 ×4, +1 ×1, +2 ×1, no misses. Codex: C+H 7/7 (strict 6.5/7), C+H+M 8/8, Low 1/1, delta −3 ×1, −1 ×1, 0 ×6, +1 ×1, no misses. Recall is the same. Codex is closer on severity: 6 hits at the exact level against 4, and 1 under-rated hit against 2. It produced more findings (60) and 1 false positive among the 12 non-key P0/P1 checked.
