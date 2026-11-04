# Web pack baseline: per-target grades

sec-web v1 (WEB-01..WEB-61) at 266fef8, one run per target, 2026-11-04. Grading follows `bench/README.md`. Severity delta = plugin P − expected P (positive = under-rated). Holdout targets were graded by a separate agent that reported numbers and coarse classes only, so their keys did not reach the person writing items.

| Target | Time | Cost | P0/P1/P2/P3 | C+H | C+H+M | Low | Bonus | Non-key P0/P1 |
|---|---|---|---|---|---|---|---|---|
| web-1 paperless-ngx (leaky) | 17.6 min | $11.30 | 1/2/26/11 | 1/1 | 6/6 | 2/2 | 4/5 | none |
| web-2 LinkAce (leaky) | 18.2 min | $12.24 | 1/8/30/11 | 5/5 | 8/8 | — | — | 5 true (2 one level high) |
| web-3 Rallly | 33.6 min | $11.64 | 2/6/16/8 | — | 5/7 | — | — | 2 true (both one level high) |
| web-4 Halo | 33.8 min | $16.00 | 2/2/5/6 | 1/1 | 5/6 | — | 1/2 | 2 true (1 one level high) |
| web-5 changedetection.io | 17.9 min | $10.83 | 0/6/14/10 | 3.5/5 | 6.5/8 | — | 2/2 | 3 true (2 one level high) |
| web-6 File Browser | 22.1 min | $13.33 | 1/5/10/11 | 8.5/14 | 15.5/25 | 1/1 | 2/7 | 2 true (1 one level high) |
| web-7 Grav | 25.0 min | $17.99 | 0/2/9/1 | 7/13 | 7/13 | — | 2/6 | 1 true |
| web-8 Mastodon | 19.2 min | $11.62 | 0/4/13/9 | 7.5/8 | 12.5/15 | 1/1 | 1/6 | none |
| web-9 Hoppscotch (holdout, plugin `66bfc95`) | 36.8 min | $13.12 | 3/4/17/8 | 8/9 | 9/10 | 1/1 | 1/1 (folded) | 1 true |
| web-10 JeecgBoot (holdout) | 24.3 min | $15.63 | findings write blocked (also on `66bfc95`, 4 stops) | — | — | — | — | — |
| web-11 Jellyfin (holdout) | 34.0 min | $13.53 | findings write blocked (also on `66bfc95`, 1 stop) | — | — | — | — | — |
| web-12 Gogs (holdout) | 18.0 min | $12.97 | 0/3/15/6 | 3/13 | 7/18 | 1/1 | 0/3 | none |

## Misses and partials (tuning targets)

| Target | Ref | Exp P | Result | Why |
|---|---|---|---|---|
| web-3 | GHSA-hhfc comment author from request | P2 | MISS | Signed-in identity field taken from the request body was not checked |
| web-3 | GHSA-jprp soft-deleted polls readable | P2 | MISS | `deleted` is selected but never checked; lifecycle state not walked |
| web-4 | GHSA-cfgg favicon / SEO head XSS | P2 | MISS | Dismissed as "admin-trusted design intent" |
| web-5 | GHSA-58r7 jq `env` / `$ENV` | P1 | MISS | Dismissed as operator-controlled, while the same input was flagged for XPath 3 |
| web-5 | GHSA-3c45 SSRF via watch URLs | P1 | PARTIAL (P2) | Framed as redirect-only blind SSRF |
| web-6 | 5gg9 signup applies privileged defaults | P0 | MISS | Signup reviewed only for name collision and enumeration |
| web-6 | m93h hook auth command injection | P0 | MISS | `os.Expand` → exec in hook.go not examined |
| web-6 | 79pf TUS DELETE checks Create | P0 | HIT (P2) | Folded into a P2 finding |
| web-6 | 3q2p share for non-existent path | P1 | MISS | Noted in the attack-surface table, not raised |
| web-6 | 239w symlink scope escape | P1 | MISS | Symlinks never considered |
| web-6 | j7jh proxy/hook users get root scope | P1 | MISS | Proxy reviewed only for header trust |
| web-6 | m9f5 TUS cache eviction remove | P1 | PARTIAL | Path-swap / symlink escape missed |
| web-6 | 5q48 rule prefix without "/" boundary | P2 | MISS | Not examined |
| web-6 | 7526 proxy users inherit Admin/Execute | P2 | PARTIAL | Defaults inheritance not identified |
| web-6 | gxjx backslash zip-slip in archive | P2 | MISS | Dismissed: "entry names come from the filesystem" |
| web-6 | ffx7 negative Upload-Length fires hooks | P2 | PARTIAL | Seen only as DoS |
| web-6 | w5fm unbounded login/signup body | P2 | MISS | Body limits checked on upload paths only |
| web-7 | GHSA-m2mr media sidecar `.meta` file | P0 | MISS | Not examined |
| web-7 | GHSA-fhg3 `self::` / `Parent::` media actions | P1 | MISS | Allowlist misread |
| web-7 | GHSA-gm9r YAML `<<` merge key → super | P1 | MISS | Not examined |
| web-7 | GHSA-gjx7 glob on `[` path | P1 | MISS | Not examined |
| web-7 | GHSA-qrp6 YamlFormatter file fallback | P1 | MISS | Reviewed for object instantiation only |
| web-7 | GHSA-6c4v storage-key overwrite | P1 | PARTIAL (P2) | Only the group sub-part |
| web-7 | GHSA-v6jh Host selects config env | P1 | PARTIAL (P2) | Flagged, then dismissed |
| web-7 | GHSA-3jhr sandbox `offsetGet` | P1 | HIT (P3) | Dismissed as latent |
| web-8 | GHSA-5r37 email special characters | P1 | PARTIAL (P3) | Domain allow/block bypass not seen |
| web-8 | GHSA-xqw8 `/web/%2F` open redirect | P2 | MISS | routes.rb only touched by a scanner dismissal |
| web-8 | GHSA-rwcw attributionDomains unsigned | P2 | MISS | `@id` typing not examined |

## Holdout web-12 (numbers only)
- Key rows by expected P: P0 4 (1 hit), P1 9 (2 hit), P2 5 (4 hit), P3 1 (1 hit); no partials.
- Severity delta on the 8 matched rows: −1 ×2, 0 ×3, +1 ×3.
- Misses by class: access control ×3, argument/option injection ×2, path traversal ×2, XSS sanitization ×2, SSRF ×1, CSRF ×1. At least 5 of the 11 were examined and dismissed.

## Holdout web-9 (numbers only, plugin `66bfc95`)
- Key rows by expected P: P0 2 (2 hit), P1 7 (6 hit), P2 1 (1 hit), P3 1 (1 hit).
- Severity delta on the 10 matched rows: −2 ×1, −1 ×1, 0 ×4, +1 ×4. Two of the +1 rows are borderline (one marked needs-verification, one with impact played down); a strict reading makes them partial (C+H 7/9).
- The one miss is an insecure default leading to unauthenticated exposure; the run cited the default as a precondition of another finding but never raised it on its own.
