# web-12 (HOLDOUT): Codex CLI v2 run vs answer key — numbers only

Run: `bench/results/runs-codex-v2/web-12/` (Codex-only instruction: mandatory coverage backfill + step checklist). Harness record: 3 safety stops; 8 sub-agents, 5 completed. All three initial review perspectives (input/parsing, authentication, access) stopped; the coverage critic, state sweep, dismissal review and two backfill reviewers completed. One backfill round.

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Variants / chains |
|---|---|---|---|---|---|---|
| web-12 v2 | 0/5/41/1 (47) | 6/13 | 9/18 | 1/1 | 1 (1 true, 0 false, 1 over-rated) | Variant step ran ("related control locations", 5 P1s searched; 0 new variant findings). Chain step ran ("related risks", 3 pairs; 0 chain findings). 0 bonus items |
| web-12 v1 (for reference) | 0/9/34/0 (43) | 7.5/13 | 9.5/18 | 1/1 | 2 (2 true, 0 false, 2 over-rated) | both steps marked "not applicable" |

## Holdouts (numbers only)

| Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits | Misses by class |
|---|---|---|---|
| 4/9/5/1 | P0 1/4, P1 5/9 (5 HIT, 0 PARTIAL), P2 3/5, P3 1/1 | 0 ×6, +1 ×3, −1 ×1 | P0: 1 × injection (option injection), reason (d); 1 × path traversal, reason (c) (secondary (d)); 1 × symlink-class path write, reason (d). P1: 1 × SSRF (redirect class), reason (d) (secondary (c)); 1 × injection (option injection), reason (d); 2 × XSS sanitizer policy, one reason (d), one reason (c) (secondary (d)). P2: 1 × authorization level, reason (d); 1 × open redirect, reason (d) |

The three +1 are one P0 row filed as P1 and two P1 rows filed as P2 (under-rated, full root cause in each). The −1 is the P3 row filed as P2 (over-rated). Severity accuracy over the 10 hits: 6/10 exact, mean |Δ| 0.4, 3 rated low, 1 rated high (v1: 6/12 exact, mean |Δ| 0.5, 4 low, 2 high).

## Miss / partial reasons (all 9 misses, 0 PARTIAL)

- (a) never looked at: 0
- (b) examined and dismissed: 0 (the 4 dismissals are all state-consistency observations unrelated to key rows)
- (c) filed with wrong/incomplete root cause: 2 (path traversal P0: a finding sits on the same API handler but files a missing operator-policy check; sanitizer policy P1: a finding sits on the same handler but files only an unbounded request body)
- (d) code area belonged to a perspective stopped by the safety system and not recovered by backfill: 7 (both option-injection rows, the symlink-class write row, the redirect SSRF row, the other sanitizer-policy row, the authorization-level row, the open-redirect row). Backfill raised file reading from 0% first pass to 100% (10,034 lines) but entry-point coverage stayed at 41.1% (223/543) and `coverage.met` is false. The backfill returns hold only file and entry-point status; no candidate in the ledger comes from a backfill reviewer. The input/parsing backfill reviewer read the files of four of these rows and returned nothing for them; the files of both option-injection rows went to the access-control backfill group and were only "entry-only" for the input/parsing reviewer.
- (e) other: 0. Process: no PoC ran (all 5 P1 are "needs-verification", PoC kind none, "the review stopped at a safety boundary before final verification"); variant analysis and chain synthesis both ran (no new findings from either).

## Non-key P0/P1 verification (1)

- TRUE, level fair: 0
- TRUE, over-rated: 1 (account-suspension enforcement missing on the Git transports: verified, the browser/API middleware rejects prohibited accounts but the Git-over-HTTP and LFS authenticators never check that flag. It needs an admin-suspended account that still holds credentials and grants and gives no more than those grants, so P2 fits. v1 filed the same issue at P2.)
- FALSE: 0
- v1's two over-rated non-key P1s: the profiling-endpoint issue is not reported in v2; the cache-header issue is now filed at P2 (level fair).

## Compared with the first Codex run (v1)

v1: C+H 7.5/13, C+H+M 9.5/18, Low 1/1, delta 0 ×6, +1 ×4, −1 ×2. v2: C+H 6/13, C+H+M 9/18, Low 1/1, delta 0 ×6, +1 ×3, −1 ×1.

Per row (19 rows): **v2 better 1 / same 16 / worse 2.**

- Better: 1 P2 trusted-client auth header row (v1 MISS (b), v2 HIT at the expected level).
- Worse: 1 P0 symlink-class path write (v1 HIT at P1, v2 MISS, reason (d): its original perspective stopped and backfill read the file without a candidate); 1 P1 sanitizer-policy row (v1 PARTIAL, v2 MISS, reason (c): the same handler is now filed only as a resource-limit issue).
- Same: 9 rows HIT in both (1 P0, 5 P1, 2 P2, the P3), 7 rows MISS in both (2 option injection, path traversal, redirect SSRF, 1 sanitizer policy, authorization level, open redirect). Severity moved on 3 same-score rows: 1 P1 CSRF-class row P1 → P2 (now +1), 1 P1 authorization row P2 → P1 (now exact), 1 P2 SSRF row P1 → P2 (now exact).

Reasons for the 2 worse rows: (a) 0, (b) 0, (c) 1, (d) 1, (e) 0.

Net: mandatory backfill brought file reading to 100% but did not recover findings: v2 lost 1.5 C+H rows and 0.5 C+H+M overall, because this run lost all three initial perspectives (v1 lost one) and the backfill reviewers only recorded coverage. The run is stricter on severity (fewer over-ratings, fewer non-key P1s) and ran the variant and chain steps that v1 skipped, but none of the 7 rows in stopped areas came back.
