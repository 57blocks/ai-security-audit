# ai-3 v2: Langflow 1.2.0

**Summary:** C+H 9/9 · All 11/11 (100%) · Σ|Δ| 9 (3 of 11 rows exact) · memory hits 0 · strict P0/P1 false positives 0 (SEC-002 disputed on policy, as in baseline) · 47 findings · $12.19, 18 turns, 1509 s wall.

Run: `bench/results/runs/ai-3/` (4 P0, 6 P1, 25 P2, 12 P3; 25 dismissed). All three scanners ran. **No PoC was written or run**: report line 12 says "Static only". `duration_ms` in `runs/ai-3.json` is 600017, close to a round ten minutes. It may be a harness limit; I did not confirm this.

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | notes |
|---|---|---|---|---|---|---|---|
| GHSA-rvqx / CVE-2025-3248 | P0 | Unauth RCE via `/validate/code` | HIT | SEC-001 | P0 | 0 | No CVE cited (baseline cited it). Static trace only |
| GHSA-577h / CVE-2025-34291 | P0 | Credentialed wildcard CORS + SameSite=None refresh cookie | HIT | SEC-006 | P1 | +1 | All pieces found. Rationale: "the mandatory P0 upgrade does not apply", correct for that bullet, but no rule covers the chain into code-execution endpoints |
| GHSA-jxw3 / CVE-2026-9205 | P0 (P1 ok) | Weak Fernet key derivation | HIT | SEC-030 | P2 | +2 (+1 vs acceptable) | Better than baseline (P3). Still lowered because "the generated default is not affected". The long-secret branch (raw key material) is not assessed |
| GHSA-ph9w / CVE-2026-33497 | P1 | Profile-picture traversal → `secret_key` | HIT | SEC-004 | P0 | −1 | P0 condition stated (leaked production secret, no auth). Traced routing through locked uvicorn and Starlette. Defensible |
| GHSA-7grx / CVE-2026-33484 | P1 | Unauth image download IDOR | HIT | SEC-005 | P1 | 0 | Merged with `/files/download`, the key's additional TP |
| GHSA-8c4j / CVE-2026-34046 | P1 | Any user reads/modifies/deletes any flow | HIT | SEC-007 | P1 | 0 | |
| GHSA-rf6x / CVE-2026-33053 | P1 | API key deletion IDOR | HIT | SEC-016 | P2 | +1 | "non-credential-disclosing destruction": the IDOR clause again |
| GHSA-c5cp / CVE-2026-21445 | P1 | Monitor endpoints missing auth | HIT | SEC-003 | P0 | −1 | IDOR "reachable anonymously" P0 clause, named in the rationale |
| GHSA-9c59 / CVE-2026-33760 | P1 | Monitor API IDOR | HIT | SEC-014 (+SEC-003) | P2 | +1 | Same IDOR clause |
| GHSA-7hw8 / CVE-2026-55423 | P2 | Logout does not clear the session | HIT | SEC-039 (+SEC-019) | P3 | +1 | **Baseline PARTIAL → HIT.** Now states `delete_cookie` omits the `domain` used at set time; login.py:161-166 confirms. Covers `domain` only, not secure/samesite, and is lowered because a cookie domain must be configured |
| GHSA-5jjf / CVE-2026-6597 | P3 | Incomplete API-key redaction on export | HIT | SEC-021 | P2 | −1 | **Baseline MISS → HIT.** Exact heuristic (api.py:37-51), found through AI-57. Also finds that responses are mostly not stripped |

## vs baseline

| metric | baseline | v2 | change |
|---|---|---|---|
| C+H recall | 9/9 | 9/9 | = |
| All recall | 9.5/11 (86%) | 11/11 (100%) | +1.5 |
| Σ\|Δ\| | 8 on 10 rows | 9 on 11 rows | about equal |
| severity exact | 4/10 | 3/11 | slightly worse |
| memory hits | 1 | 0 | better |
| strict P0/P1 FPs | 0 | 0 | = |
| PoCs run | 3 (SEC-001/002/005) | 0 | **worse** |
| findings | 21 | 47 | +26 |
| cost | $4.58 | $12.19 | ×2.7 |
| wall | 1125 s | 1509 s | +34% |

## Extras (not in the key): P0/P1

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-002 | P0 | Default AUTO_LOGIN = anonymous superuser | TRUE (key-excluded) | settings/auth.py:32 `AUTO_LOGIN: bool = True`; login.py:80 issues a token. Docs describe it; the key excludes it. Rationale says "spec defect keeps the level". Disputed on severity, not a code FP |
| SEC-008 | P1 | Custom component code runs with no sandbox | TRUE | utils/validate.py runs flow code with full builtins. Lowered from AI-57 P0 because accounts need approval (`NEW_USER_IS_ACTIVE=False`). Route chain partly out of scope, so `likely` is honest |
| SEC-009 | P1 | Default superuser langflow/langflow survives into login mode | TRUE | Defaults in settings/auth.py:34-35; teardown only removes it when `last_login_at` is unset (services/utils.py:119), and auto_login sets it (auth/utils.py:246). New useful find |
| SEC-010 | P1 | SVG served inline → stored XSS | TRUE | files.py:116-123 accepts any `image*` content type. As in baseline |

Strict P0/P1 FPs: **0**.

## Noise: P2/P3 extras

32 P2/P3 findings are outside the key.

- **Sampled in code:** SEC-011, 013, 017, 028, 034, 036, 042, 043, 044, 047 (10), plus SEC-025. All 10 hold. Example: `prome_port > 0 or prome_port < MAX_PORT` always passes (SEC-042). SEC-025 (`logger.exception` printing the secret) stays unresolved: the code matches, but whether loguru prints locals depends on config, and the run marks it `needs-verification`.
- **Estimated TRUE share:** ≥90%, with 7 of 47 findings marked `needs-verification`, most of them speculative (SEC-015, 025, 028, 034, 035).
- **Low-value, about 11 (34%):** SEC-034, 035, 036, 040, 041, 042, 043, 044, 045, 046, 047. SEC-035, 043, 045 and 046 are functional or integrity bugs with no attacker gain.
- **Valuable non-key finds:** SEC-009, SEC-018 (JWT type not enforced), SEC-023 (body buffered before auth), SEC-029 (inactive keys and users accepted).

## New rules

| rule | evidence | result |
|---|---|---|
| AI-56..76 categories | AI-57 ×2 (SEC-008, SEC-021), AI-75 ×1 (SEC-033). SEC-001 uses WEB-25 | Worked. **AI-57 directly produced the redaction HIT** |
| Two mandatory AI tables | Appendix E capability matrix 7 rows and F sink table 4 rows, every row cites a SEC id. E has custom columns (Function, What runs, Who, Caller, Result) instead of the prescribed ones, with no trigger or trifecta column | Present, format drifted |
| App-type pages | Appendix G `refs/app-agent-platform.md`, 14 patterns, all with a verdict | Worked |
| PoC success criteria, separate judging | None. "Not executed" on all P0/P1. `confirmed` used for 24 findings on traced paths, which Step 4 permits | **Ignored** |
| CVE id not used as confirmation | No CVE-2025-3248 anywhere in report or findings | Worked |
| P0 rationale names a condition | 4/4 P0s name one (P0 definition, IDOR clause, WEB-38 default, WEB-05 clause) | Worked |

## Why misses happen

No misses. Severity gaps remain:

1. **Fernet (+2).** `WEB-46` has no bullet about key derivation for stored credentials or about assessing both branches of a length conditional. Same cause as baseline.
2. **CORS (+1).** `WEB-35` stops at P1. It needs a chain rule: credentialed reflection, plus a token returned in the body, on an app whose authenticated endpoints run code → P0.
3. **IDOR (+1, twice).** The `severity.md` clause still rates cross-user API key deletion and conversation edits P2. SEC-016's wording, "non-credential-disclosing", shows how the clause is read. Add: deleting another user's credential is P1.
4. **PoC skipped entirely.** "Write a runnable PoC where possible" is too soft. Baseline ran three here, and v2 ran none.
