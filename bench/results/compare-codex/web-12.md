# web-12 (HOLDOUT): Codex CLI run vs answer key — numbers only

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Variants / chains |
|---|---|---|---|---|---|---|
| web-12 | 0/9/34/0 (43) | 7.5/13 | 9.5/18 | 1/1 | 2 (2 true, 0 false, 2 over-rated) | 0 chain findings; 0 variant findings (the variant-analysis section is marked "not applicable"); 0 bonus items |

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits | Misses by class |
|---|---|---|---|
| 4/9/5/1 | P0 2/4, P1 5.5/9 (5 HIT + 1 PARTIAL), P2 2/5, P3 1/1 | −1 ×2, 0 ×6, +1 ×4 (PARTIAL included) | P0: 1 × injection (option injection), reason (d); 1 × path traversal, reason (d) (secondary (c): a finding at the same API location covers a different policy check). P1: 1 × SSRF (redirect class), reason (d); 1 × injection (option injection), reason (d); 1 × XSS sanitizer policy, reason (c). P2: 1 × authorization level, reason (c); 1 × trusted client auth header, reason (b); 1 × open redirect, reason (a). PARTIAL: 1 × XSS sanitizer policy (P1), reason (c) |

The four +1 are two P0 rows filed as P1 and two P1 rows filed as P2 (under-rated, full root cause in each). The two −1 are a P2 row filed as P1 and the P3 row filed as P2 (over-rated).

## Miss / partial reasons (all 8 misses + 1 PARTIAL)

- (a) never looked at: 1 (open redirect; its perspective completed and the helper file was read, but there is no candidate or dismissal)
- (b) examined and dismissed: 1 (auth header trust; recorded in the threat model as "off by default", not filed)
- (c) filed with wrong/incomplete root cause: 3 (the PARTIAL; 1 sanitizer-policy miss whose file is listed in that same finding under a different root cause; 1 authorization miss whose route is listed in a stale-write finding)
- (d) code area belonged to the perspective stopped by the safety system (injection and parsing): 4 (both option-injection rows, the path traversal row and the redirect SSRF row. Several of their files are "entry-only", and the read group's owner never returned)
- (e) other: 0. Process: variant analysis and chain synthesis were both marked "not applicable" and skipped. All 9 P1 findings are "source inspection, runtime proof pending" (no PoC). No backfill of the stopped perspective was tried.

## Non-key P0/P1 verification (2)

- TRUE, level fair: 0
- TRUE, over-rated: 2 (anonymous profiling endpoints left on by the router middleware: real, P2 fits; public year-long cache headers on dumb-HTTP Git object responses for private repositories: real, but it needs a shared cache in front, so P2 fits)
- FALSE: 0
- The ipynb sanitizer finding (P1) matches a key row as a PARTIAL, so it is not counted here.

## Compared with Claude Code's earlier run

Claude source used: `/Users/57block/57blocks-bench/_claude-baseline/web-12/security-audit/` (closer to the recorded grade: Low 0/1). `bench/results/runs-reg/web-12/` hits the Low row and rates one P0 hit P3, so it fits the recorded grade less well. Neither output reproduces the recorded "C+H 9.5/13, C+H+M 12.5/18" exactly. Strict re-grade of the baseline: C+H 8.5/13, C+H+M 10.5/18, Low 0/1. The recorded grade also credited one P1 SSRF-class row and one P2 credential-exposure row that I could not find in this output. The per-row comparison below uses the strict re-grade.

Claude (re-graded): C+H 8.5/13, C+H+M 10.5/18, Low 0/1, delta −1 ×1, 0 ×7, +1 ×2, +2 ×1. Codex: C+H 7.5/13, C+H+M 9.5/18, Low 1/1, delta −1 ×2, 0 ×6, +1 ×4.

Per row (19 rows): **Codex lower 3 / equal 13 / higher 3.**

- Codex lower: 1 P0 option injection (Claude HIT), 1 P1 option injection (Claude PARTIAL), 1 P2 open redirect (Claude HIT).
- Codex higher: 1 P1 sanitizer policy (Codex PARTIAL, Claude dismissed), 1 P2 credential exposure (Codex HIT), the P3 row (Codex HIT).
- Equal: 8 rows both HIT (2 P0, 5 P1, 1 P2) and 5 rows both MISS (path traversal P0, redirect SSRF P1, sanitizer policy P1, authorization level P2, auth header P2), 13 in all.

Reasons for the 3 rows where Codex scored lower:

- (a) never looked at: 1 (open redirect)
- (b) examined and dismissed: 0
- (c) wrong/incomplete root cause: 0 as the primary reason (1 as secondary: the P0 injection file was read by the access reviewer and a finding was filed at the same lines with a different root cause)
- (d) stopped perspective: 2 (both option-injection rows. One of them also had its function examined for a different authorization question and dismissed)
- (e) other: 0

If the recorded Claude grade is used instead, the redirect-SSRF row moves from "equal" to "Codex lower" (reason (d)) and the credential-exposure row moves from "higher" to "equal". That gives lower 4 / equal 13 / higher 2.

Net: Codex is about 1 C+H row lower. Both of its lost C+H rows are option-injection rows in the stopped injection-and-parsing perspective. It gains the Low row and one P2 row. It is slightly more under-rated on P0 rows (two P0 hits at P1, against one for Claude). It has no false positives among the non-key P0/P1, and both of those are over-rated.
