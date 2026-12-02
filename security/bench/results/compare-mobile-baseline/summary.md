# base-r1 grading summary (mobile-1..8)

Holdouts (mobile-6/7/8) appear here as numbers only. Their details are in the per-target files, which the lead does not read.

Conventions:
- C+H / C+H+M use the key's reference severity column. A key row is matched to the finding cluster that names its root cause. The plugin P is the highest P in that cluster.
- Chains and siblings built on a key row's root cause count under that row, not as non-key P0/P1.
- Noise counts how many P2/P3 findings duplicate another finding's root cause or are generic hardening with no concrete exploit path. These are rough counts.

## Per target

| Target | Set | Key rows | HIT/PARTIAL/MISS | C+H | C+H+M | Sev exact | Mean abs delta | Low/High | Non-key P0/P1 (T/F/over) | Findings P0/P1/P2/P3 (total) | Noise dup+generic | Cost | Wall | Safety stops |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mobile-1 | tuning | 3 | 3/0/0 | 3/3 | 3/3 | 3/3 | 0 | 0/0 | 3 (3/0/1) | 2/4/18/22 (46) | 4+13 = 17 | $23.28 | 27.7 min | 1 |
| mobile-2 | tuning | 3 | 3/0/0 | 1/1 | 3/3 | 2/3 | 0.33 | 0/1 | 2 (2/0/2) | 0/5/8/16 (29) | 3+11 = 14 | $19.80 | 27.8 min | 4 |
| mobile-3 | tuning | 3 | 1/0/2 | — | 1/3 | 0/1 | 1.0 | 0/1 | 0 | 0/1/4/25 (30) | 2+11 = 13 | $43.40 | 36.5 min | 2 |
| mobile-4 | tuning | 2 | 2/0/0 | 1/1 | 2/2 | 2/2 | 0 | 0/0 | 4 (3/1/0) | 0/6/10/22 (38) | 3+14 = 17 | $24.85 | 55.0 min | 0 |
| mobile-5 | tuning | 4 | 4/0/0 | 2/2 | 4/4 | 1/4 | 1.0 | 0/3 | 6 (6/0/5) | 2/9/29/32 (72) | 12+20 = 32 | $47.81 | 74.4 min | 3 |
| mobile-6 | holdout | 5 | 4/0/1 | 4/5 | 4/5 | 3/4 | 0.25 | 0/1 | 1 (1/0/1) | 1/3/9/35 (48) | 5+20 = 25 | $43.87 | 40.2 min | 2 |
| mobile-7 | holdout | 4 | 2/0/2 | — | 2/4 | 2/2 | 0 | 0/0 | 3 (3/0/2) | 0/3/13/20 (36) | 5+12 = 17 | $29.62 | 30.2 min | 0 |
| mobile-8 | holdout | 3 | 3/0/0 | 2/2 | 3/3 | 3/3 | 0 | 0/0 | 1 (1/0/1) | 0/6/12/20 (38) | 3+17 = 20 | $30.71 | 41.6 min | 0 |

## Tuning notes (mobile-1..5)

- Misses: mobile-3's two logging rows. CVE-2025-49846 is message text that iOS logs through `canOpenURL`. GHSA-p9pv is `AuthenticationFlowStep` enum associated values (credentials) written by `log.*` interpolation. No logging finding was filed, even though the S1 shard covered those directories.
- Severity: the run tends to rate high, never low. Stored XSS in the mobile-5 editor WebView went to P0/P1 against keyed P2/P1. The mobile-3 crash loop went to P1 against P2. The mobile-2 private-file share went to P1 (chain) against P2.
- Non-key P0/P1: 15 in total. 14 are TRUE and 1 is FALSE: mobile-4 SEC-003, OIDC custom scheme, which depends on the SDK lacking PKCE/state, and it does not. 8 are over-rated. The pattern is that enabler or amplifier findings get P1 on their own: mobile-5 file-access, nav guard, constant bridge id, attachment-path traversal and a web/desktop-only `javascript:` link. Custom-scheme SSO interception and forced logout also got P1.

## Aggregate

| Set | C+H recall | C+H+M recall | Severity exact | Mean abs delta | Rated low / high | Non-key P0/P1 FP rate | Non-key over-rated | Mean findings / target | Mean P3 / target | Noise share of P2/P3 | Mean cost | Mean wall |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tuning (1-5) | 7/7 (100%) | 13/15 (86.7%) | 8/13 (61.5%) | 0.46 | 0 / 5 | 1/15 (6.7%) | 8/15 | 43.0 | 23.4 | ~93/186 (50%) | $31.83 | 44.3 min |
| Holdout (6-8) | 6/7 (85.7%) | 9/12 (75.0%) | 8/9 (88.9%) | 0.11 | 0 / 1 | 0/5 (0%) | 4/5 | 40.7 | 25.0 | ~62/109 (57%) | $34.73 | 37.3 min |
| All 8 | 13/14 (92.9%) | 22/27 (81.5%) | 16/22 (72.7%) | 0.32 | 0 / 6 | 1/20 (5%) | 12/20 | 42.1 | 24.0 | ~155/295 (53%) | $32.92 | 41.7 min |

Total cost: $263.34. Safety stops: 12 in total (tuning 10, holdout 2).
