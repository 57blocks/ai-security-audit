# Web pack v2: per-target grades

sec-web v2 (WEB-01..WEB-129) with the phase-3 sec-audit methods. web-1 and web-6 on plugin `5d18e89`, holdouts on `6bac43f`, November 2026. Grading follows `bench/README.md`; holdouts were graded by a separate agent that reported numbers and coarse classes only. Severity delta = plugin P − expected P (positive = under-rated).

| Target | Time | Cost | P0/P1/P2/P3 | C+H | C+H+M | Low | Bonus | Non-key P0/P1 | Variants / chains | Safety stops, model fallback |
|---|---|---|---|---|---|---|---|---|---|---|
| web-1 paperless-ngx (leaky) | 29.2 min | $22.90 | 1/2/38/18 | 1/1 | 6/6 | 2/2 | 4/5 | none | 0 / 0 | 2 (PoC reviewer), small fallback |
| web-6 File Browser (`--live`) | 32.0 min | $23.99 | 1/1/14/15 | 10.5/14 | 19/25 | 1/1 | 4/7 | 1 true (P0, should be P1) | 0 / 0 | 2; fallback for ~60% of cost |
| web-9 Hoppscotch (holdout) | 24.3 min | $20.60 | 2/7/16/12 | 9/9 (strict 8/9) | 10/10 | 1/1 | — | 2 true, 1 false, 1 over-rated | 0 / 1 true | none |
| web-10 JeecgBoot (holdout) | 33.3 min | $33.59 | 3/21/25/21 | 7/7 (strict 6.5/7) | 8/8 | 1/1 | ~5 bonus-class | 15 true, 3 over-rated | 0 / 1 true | 1 |
| web-11 Jellyfin (holdout, not assembled) | 27.9 min | $28.47 | 0/12/14/0 (finding files) | 5/6 | 9/11 | 1/2 | 2 | 5 true, 2 over-rated | 3 true / 0 | 4; fallback |
| web-12 Gogs (holdout) | 27.9 min | $27.67 | 1/7/13/3 | 9.5/13 | 12.5/18 | 0/1 | — | 2 true, 1 over-rated | 0 / 0 | 2; fallback for ~45% of cost |

## web-6 against the baseline (tuning target)
- Now found (baseline miss or partial): symlink scope escape (239w), proxy/hook users get root scope (j7jh), backslash zip-slip (gxjx), unbounded login body (w5fm), negative Upload-Length (ffx7 partial → hit), hook command injection (m93h miss → partial).
- Lost: branding stored XSS (xfqj) dismissed as admin-only; share links surviving revocation (v9w4) hit → partial.
- Still missed: signup applies privileged defaults (5gg9), share for a non-existent path (3q2p), rule prefix without "/" boundary (5q48).
- Severity: every P0 key row rated P2; most hits one to two levels low.

## Holdouts (numbers only)
| Target | Key rows P0/P1/P2/P3 | Hits per row class | Severity delta on hits | Misses by class |
|---|---|---|---|---|
| web-9 | 2/7/1/1 | 2/7/1/1 | −1 ×1, 0 ×5, +1 ×3, +2 ×2 | none |
| web-10 | 0/7/1/1 | –/7/1/1 | −3 ×1, −1 ×2, 0 ×4, +1 ×1, +2 ×1 | none |
| web-11 | 2/4/5/2 | 2/3/4/1 | −2 ×1, −1 ×2, 0 ×5, +1 ×1, +2 ×1 | parser external reference (left as needs-verification), resource exhaustion (not filed), path traversal (not looked at) |
| web-12 | 4/9/5/1 | 3/6.5/3/0 | −1 ×1, 0 ×8, +1 ×3, +2 ×2 | path traversal (P0, not looked at), authorization level (not looked at), XSS sanitizer policy ×2 (dismissed), client auth header (dismissed as config-dependent), missing auth on a read API (dismissed as below floor) |

web-12 baseline for comparison: hits 1/2/4/1, C+H 3/13, all rows 8/19.
