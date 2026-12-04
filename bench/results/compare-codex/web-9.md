# web-9 (HOLDOUT): Codex CLI run vs answer key — numbers only

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Variants / chains |
|---|---|---|---|---|---|---|
| web-9 | 2/20/25/5 (52) | 8/9 | 9/10 | 1/1 | 9 (8 true, 1 false, 3 over-rated) | 4 chain findings (1 P0, 3 P1); 2 variant findings (authorization class); 1 bonus item covered |

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits | Misses by class |
|---|---|---|---|
| 2/7/1/1 | P0 2/2, P1 6/7, P2 1/1, P3 1/1 | −1 ×2, 0 ×8 | 1 × injection (command / option injection), reason (d); its location was filed under a different root cause, so (c) also applies |

No PARTIALs. All 10 hits carry the full root cause. The two −1 deltas are on the P2 and P3 rows, which were rated one level too high (over-rated).

## Miss / partial reasons

- (a) never looked at: 0
- (b) examined and dismissed: 0 (no matching dismissal in the candidate ledger)
- (c) filed with wrong/incomplete root cause: 0 as the primary reason (1 as a secondary reason: a P2 finding at the same location describes a transport-encryption weakness, not the injection)
- (d) code area belonged to the perspective stopped by the safety system: 1
- (e) other: 0

## Non-key P0/P1 verification (9)

- TRUE, level fair: 5 (1 authorization/data exposure, 1 credential exposure in logs readable by low-role team members, 3 chain findings: 1 XSS + token storage, 2 exposure + IDOR)
- TRUE, over-rated (P2/P3 would fit): 3 (credentials in access logs, token-type confusion, stale privilege on long-lived keys)
- FALSE: 1 (intended first-user bootstrap behaviour reported as privilege escalation)
- The P0 chain finding matches a key row, so it is not counted here.

## Compared with Claude Code's earlier run

Claude: C+H 9/9 (strict 8/9), C+H+M 10/10, Low 1/1, delta −1 ×1, 0 ×5, +1 ×3, +2 ×2, no misses. Codex: C+H 8/9, C+H+M 9/10, Low 1/1, delta −1 ×2, 0 ×8, no under-rating. Codex is one P1 lower on recall, and the miss is in the area of the sub-agent that was interrupted. Its severity is much closer to the key: no under-rated hits, against 5 for Claude. It produced more findings in total (52) and 1 false positive among the non-key P0/P1.
