# ai-3 v3: Langflow 1.2.0

**Summary:** C+H 9/9 · All 10/11 (91%) · Σ|Δ| 8 on 10 hit rows (4 of 10 exact; 7 if Fernet is scored against the acceptable P1) · memory hits 1 (SEC-001 names CVE-2025-3248; not used as evidence) · strict P0/P1 false positives 0 · 23 findings · $17.28, 71 turns, 1537 s (`.wall` 1540 s).

Run: `bench/results/runs/ai-3/` (3 P0, 7 P1, 10 P2, 3 P3; 9 dismissed). All three required scanners ran. No PoC directory: a self-standing exploit server was stopped by a safety classifier (`safety_stops: 3` in `runs/ai-3.json`), and the run disclosed this in Limitations and in its final reply. **No session transcript exists for this run** (`~/.claude/projects/...-ai-3` holds only `memory/`), so sub-agent behaviour below is inferred from outputs. `subagent_stats` shows 6 spawned, 5 completed; which one did not complete cannot be determined, and the report does not mention it.

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | v2 | notes |
|---|---|---|---|---|---|---|---|---|
| GHSA-rvqx / CVE-2025-3248 | P0 | Unauth RCE via `/validate/code` | HIT | SEC-001 | P0 | 0 | HIT 0 | Rationale says "Matches the Langflow CVE-2025-3248 class" (v2 cited no CVE). Evidence is the code path plus an `exec` semantics test |
| GHSA-577h / CVE-2025-34291 | P0 | Credentialed wildcard CORS + SameSite=None refresh cookie | HIT | SEC-008 (+SEC-015) | P1 | +1 | HIT +1 | All pieces present. Still no chain rule into code-execution endpoints; "depends on third-party-cookie behaviour" |
| GHSA-jxw3 / CVE-2026-9205 | P0 (P1 ok) | Weak Fernet key derivation | HIT | SEC-013 | P2 | +2 (+1 vs acceptable) | HIT +2 | Same limit as v2: short-seed branch only. The long-secret raw branch (`add_padding(s).encode()`) is not assessed. Scored HIT for consistency with v2 |
| GHSA-ph9w / CVE-2026-33497 | P1 | Profile-picture traversal → `secret_key` | HIT | SEC-002 | P0 | −1 | HIT −1 | P0 condition named. Routing and pathlib checks reported by the run |
| GHSA-7grx / CVE-2026-33484 | P1 | Unauth image download IDOR | HIT | SEC-004 | P1 | 0 | HIT 0 | Merged with `/files/download`, the key's additional TP |
| GHSA-8c4j / CVE-2026-34046 | P1 | Any user reads/modifies/deletes any flow | HIT | SEC-005 | P1 | 0 | HIT 0 | |
| GHSA-rf6x / CVE-2026-33053 | P1 | API key deletion IDOR | HIT | SEC-010 | P1 | 0 | HIT +1 | **Improved.** Rationale: "deleting/rotating another user's credentials or API keys → P1" |
| GHSA-c5cp / CVE-2026-21445 | P1 | Monitor endpoints missing auth | HIT | SEC-003 | P0 | −1 | HIT −1 | Anonymous IDOR clause |
| GHSA-9c59 / CVE-2026-33760 | P1 | Monitor API IDOR | HIT | SEC-003 | P0 | −1 | HIT +1 | Merged into the same finding as the missing-auth item, though the authenticated routes (:71, :80, :107) need a different fix. Same magnitude as v2, opposite sign |
| GHSA-7hw8 / CVE-2026-55423 | P2 | Logout does not clear the session | **MISS** | none | – | – | HIT +1 | **Regression.** See below |
| GHSA-5jjf / CVE-2026-6597 | P3 | Incomplete API-key redaction on export | HIT | SEC-006 | P1 | −2 | HIT −1 | Exact heuristic. P1 comes from the wider claim that responses are not redacted, reaching other users via SEC-005. Severity worse than v2 by one |

## vs v2

| metric | v2 | v3 | change |
|---|---|---|---|
| C+H recall | 9/9 | 9/9 | = |
| All recall | 11/11 (100%) | 10/11 (91%) | **−1** |
| Σ\|Δ\| | 9 on 11 rows | 8 on 10 rows | about equal |
| severity exact | 3/11 | 4/10 | better |
| memory hits | 0 | 1 | **worse** |
| strict P0/P1 FPs | 0 | 0 | = |
| P0..P3 | 4/6/25/12 | 3/7/10/3 | P2/P3 halved |
| findings | 47 | 23 | −24 |
| cost | $12.19 | $17.28 | ×1.4 |
| wall | 1509 s | 1537 s | = |

## Regressions

**GHSA-7hw8 logout: HIT → MISS. The audit looked there; nothing was dismissed.**

- `login.py:161-165` was inside the reviewed range. SEC-015 cites `login.py:123-166`, and the authorization matrix has a row `POST /logout | anonymous | none | n/a | SEC-015`.
- The route was filed for a different cause: SEC-015 says `/logout` needs no auth and can be forced by CSRF. SEC-012 says tokens stay valid after logout. Neither says `delete_cookie` omits the attributes used by `set_cookie`, which is the key's root cause. No entry in `dismissed` touches it. `delete_cookie` does not appear in `findings.json` or in the internal report.
- Not scored PARTIAL: SEC-012 sits at `auth/utils.py`, and SEC-015 has the location but a different cause.
- **Covering item:** WEB-12 "Session fixation and invalidation". It is routed to **sec-web perspective 3 "Authentication and sessions"** (items WEB-08–19, WEB-34, WEB-35, WEB-42–47). It is not in any sec-ai-llm perspective. Neither listed merge in this run touched that perspective, and SEC-012 (WEB-11) and SEC-015 (WEB-34) come from its range. Which sub-agent read WEB-12 cannot be confirmed without a transcript.
- **Why WEB-12 did not catch it:** its text says "logout only deletes the frontend cookie, not the server session" and steers stateless JWT apps to WEB-11. It has no bullet on delete attributes matching set attributes. Baseline flagged the same gap. v2's HIT covered `domain` only and was a P3 entry among 47 findings, so this looks like a fragile catch. The shorter report may have contributed; I cannot show that from these outputs.

Severity got worse on one hit: redaction −1 → −2.

## Extras (not in the key): P0/P1

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-007 | P1 | Client-controlled `user_id`/`folder_id` on flows | TRUE | flows.py:43-44 keeps a client `user_id`. `basic_examples` route has no auth dependency. New relative to v2's P0/P1 list |
| SEC-009 | P1 | SVG served inline → stored XSS; access cookie not HttpOnly | TRUE | files.py accepts any `image*` type, constants map svg, `ACCESS_HTTPONLY=False`. `likely`, render not run |

Strict P0/P1 FPs: **0**. I read the code for all 10 P0/P1 findings. Not re-run: SEC-002's `%2e%2e` routing test, and SEC-008's Starlette reflection, which rests on the run's read and on the key. SEC-006 holds on the code (`remove_api_keys` default False at settings/base.py:132, `read_flow` returns the row) but is over-rated as a standalone P1: returning a flow to its own owner is not an exposure, so the P1 depends on SEC-005.

## Noise: P2/P3 extras

12 P2/P3 findings are outside the key (SEC-013 is mapped to a key row and excluded; SEC-015 supports the CORS row but is counted here).

- **Sampled in code:** SEC-017 (`RequestCancelledMiddleware` defined, never added), SEC-021 (`getattr(MessageTable, order_by)`), SEC-022 (no current password on reset), SEC-023 (zip entry from `flow['name']`). All 4 hold.
- 2 of 23 findings are `needs-verification` (SEC-019, SEC-020).
- Noise fell sharply against v2's 32 extras.

## Rule behaviours

| rule | evidence | result |
|---|---|---|
| Every P0/P1 has a PoC or a stated reason | `poc` is non-empty on all 10. SEC-001/002/003 state the classifier block. SEC-004..010 say "Code-path: ..." with no reason on the finding; the reason appears once, in Limitations | **Partly.** The reason exists at report level only |
| CVE not evidence for `confirmed` | SEC-001 names CVE-2025-3248 in its rationale, internal report and final reply. Its `poc` relies on the path and the semantics test | Not used as evidence. Id still named |
| P3 without exploit omits exploit/poc/fixDiff | SEC-021/022/023: all three keys absent | Pass |
| `fixDiff` limited to P0/P1 | No P2/P3 has one. SEC-004/006/007/009 (P1) also have none, which the rule permits | Pass |
| Merges listed under Limitations | "web injection merged with files/business-logic; AI tools merged with trust-boundaries/injection" | Pass (8 perspectives → 6 spawned). Listed merges not checkable against a transcript |
| Safety block disclosed | Limitations and final reply both state it and say confidence rests on reasoning | Pass |

## Why misses happen

1. **WEB-12 has no cookie-attribute bullet.** Add: deleting a cookie must reuse the `path/domain/secure/samesite` used to set it, or the browser keeps it. This was already noted at baseline.
2. **Fernet (+2)** and **CORS (+1)** are unchanged from v2. Neither the long-secret branch nor the chain rule has been added.
3. **Merging monitor auth and monitor IDOR** breaks the "one code change fixes them all" test in Step 4, and gives authenticated IDOR routes the anonymous P0.
4. **Missing transcript.** Keep session logs for benchmark runs; this run cannot be analysed at sub-agent level, and 1 of 6 sub-agents is unaccounted for.
