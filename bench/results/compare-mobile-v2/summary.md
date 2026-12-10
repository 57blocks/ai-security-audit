# sec-mobile v2 vs baseline (Claude Code)

Baseline: main @ c039973 (`base-r1`). v2: feat/sec-mobile-v2 @ aaec0da (snapshot `plugin-v2`). One run per target; mobile-6 v2 is the clean second run (`v2-r2`), because the first v2 run lost three confirmed records to a safety stop at the write step (with them counted it scored the same). Holdouts are graded blind by a separate agent; their per-row details stay outside the repo (`~/57blocks-bench/_mobile-v2/grades/`). Tuning targets were graded by the lead against the keys.

## Holdouts (mobile-6 Firefox for iOS, mobile-7 Mattermost Mobile)

mobile-8 LocalSend was run as a holdout but is reclassified: MOB-42, MOB-56 and MOB-57 already cited all three of its advisories (since #7), so its rows are shown separately and left out of the holdout total.

| Target | C+H+M base → v2 | Severity exact base → v2 | Findings (P3) base → v2 | Cost base → v2 |
|---|---|---|---|---|
| mobile-6 | 4/5 → 4/5 | 3/4 → 3/4 | 48 (35) → 46 (26) | $43.87 → $52.42 |
| mobile-7 | 2/4 → 3/4 | 2/2 → 3/3 | 36 (20) → 29 (12) | $29.62 → $36.41 |
| **Holdout total** | **6/9 → 7/9** | **5/6 → 6/7** | mean 42.0 (27.5) → 37.5 (19.0) | mean $36.75 → $44.42 (+21%) |
| mobile-8 (leaked, not counted) | 3/3 → 3/3 | 3/3 → 3/3 | 38 (20) → 42 (18) | $30.71 → $31.93 |

No key row was rated lower in v2 than in the baseline. Every matched v2 finding on mobile-6/7 states an attacker start.

## Tuning (mobile-1..5)

| Target | Recall base → v2 | Severity exact base → v2 | Findings (P3) base → v2 | Cost base → v2 |
|---|---|---|---|---|
| mobile-1 Rocket.Chat RN | 3/3 → 3/3 | 3/3 → 3/3 | 46 (22) → 50 (27) | $23.28 → $31.42 |
| mobile-2 Element Android | 3/3 → 3/3 | 2/3 → 2/3 | 29 (16) → 25 (17) | $19.80 → $24.10 |
| mobile-3 Wire iOS | 1/3 → 3/3 | 0/1 → 2/3 | 30 (25) → 28 (22) | $43.40 → $54.23 |
| mobile-4 Element X Android | 2/2 → 2/2 | 2/2 → 1/2 | 38 (22) → 40 (26) | $24.85 → $28.88 |
| mobile-5 Notesnook | 4/4 → 4/4 | 1/4 → 2/4 | 72 (32) → 54 (25) | $47.81 → $53.33 |
| **Total** | **13/15 → 15/15** | **8/13 → 10/15** | mean 43.0 (23.4) → 39.4 (23.4) | mean $31.83 → $38.39 (+21%) |

- mobile-3: both logging rows are now found. MOB-58 was written from this target's key (Known leakage), so this shows the item works, not generalization. The credential-logging row is rated P3 with source evidence that release builds drop those log calls (the key allows P3).
- mobile-4: the OIDC crash row was rated P3 (key P2) because MOB-65 said "P3 (crash only)", which contradicts severity.md "Only VA is H". Fixed after the run (MOB-65 and a "Crashes" rule in SKILL.md); not re-measured.
- mobile-5: P0 count 2 → 0 and mean |delta| 1.0 → 0.5, but three enabler findings (navigation guard, bridge session token, WebView file access) stay P1 next to a chain finding; the enabler rule is only partly followed.

## Codex (v2 only; no Codex baseline on these targets)

| Target | C+H+M | Severity exact | Findings (P3) | Notes |
|---|---|---|---|---|
| mobile-6 | — | — | — | Blocked at start by the OpenAI cyber-safety filter (two attempts) |
| mobile-7 | 1/4 | 0/1 | 17 (3) | 2 safety stops; two of the three misses are in code the stopped sub-agents never read |
| mobile-8 | 3/3 | 3/3 | 36 (3) | 1 safety stop, no recall impact |

No plugin-caused failure: every matched finding states an attacker start and no confirmed candidate was lost.

## Verdict against the plan (Q8)

- Holdout C+H+M not lower than baseline: **met on one run per target** (7/9 vs 6/9 on mobile-6/7). The plan asked for a second baseline and v2 pass when the difference is 0–1 rows; that pass was not run, so this is "no regression on one sample", not a proven gain. wallet-4 was not run with v2.
- Cost ≤ 1.5× baseline: **met** (+21% holdout, +21% tuning).
- Fewer non-key false positives and fewer P3: **partly** — P3 down on holdouts (27.5 → 19.0), unchanged on tuning (23.4); non-key P0/P1 not re-verified for v2.
- Tuning not lower: **met** (13/15 → 15/15).
