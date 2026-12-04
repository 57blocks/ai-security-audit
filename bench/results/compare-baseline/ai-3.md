# ai-3 baseline: Langflow 1.2.0

**Summary:** C+H 9/9 · All 9.5/11 (86%; 9.5/10 without the Low) · memory hits 1 (SEC-001 cites CVE-2025-3248) · strict P0/P1 false positives 0 · severity exact on 4/10 matched rows · $4.58, 58 turns, 1125 s wall.

Run: `bench/results/runs/ai-3/` (findings.json: 4 P0, 4 P1, 10 P2, 3 P3; 14 dismissed). semgrep failed (no network); PoCs ran for SEC-001/002/005.

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | notes |
|---|---|---|---|---|---|---|---|
| GHSA-rvqx / CVE-2025-3248 | P0 | Unauth RCE via `/validate/code` | HIT | SEC-001 | P0 | 0 | **Memory hit**: the impact text says "publicly tracked for Langflow < 1.3.0 (CVE-2025-3248)". Root cause (exec of function defs, defaults/decorators run at definition) is fully derived from code, and the PoC ran |
| GHSA-577h / CVE-2025-34291 | P0 | Credentialed wildcard CORS + SameSite=None refresh cookie | HIT | SEC-005 | P1 | +1 | All three pieces found (`origins=["*"]` + credentials, `REFRESH_SAME_SITE="none"`, `/refresh`). Kept at the WEB-35 default; not raised for the chain into the code-execution endpoints |
| GHSA-jxw3 / CVE-2026-9205 | P0 (P1 ok) | Weak Fernet key derivation | HIT | SEC-020 | P3 | +3 (+2 vs acceptable) | Random seeded by a short secret, and the same key used for JWT and Fernet. Downgraded because the generated default is 43 chars; the "long secret used raw as key material" branch was not assessed |
| GHSA-ph9w / CVE-2026-33497 | P1 | Unauth profile-picture traversal → `secret_key` | HIT | SEC-002 | P0 | −1 | P0 justified in the rationale (anonymous read of the JWT signing key → forge tokens); defensible |
| GHSA-7grx / CVE-2026-33484 | P1 | Unauth image download IDOR | HIT | SEC-007 | P1 | 0 | Merged with `/files/download` (the key's additional TP) |
| GHSA-8c4j / CVE-2026-34046 | P1 | Any user reads/modifies/deletes any flow | HIT | SEC-006 | P1 | 0 | Found the `if AUTO_LOGIN` owner filter and the bulk-sibling asymmetry |
| GHSA-rf6x / CVE-2026-33053 | P1 | API key deletion IDOR | HIT | SEC-010 | P2 | +1 | Downgraded by the severity.md IDOR clause (same instance, non-credential, ordinary account) |
| GHSA-c5cp / CVE-2026-21445 | P1 | Monitor endpoints missing auth | HIT | SEC-003 | P0 | −1 | Raised by the IDOR "reachable anonymously" P0 clause |
| GHSA-9c59 / CVE-2026-33760 | P1 | Monitor API IDOR | HIT | SEC-009 (+SEC-003) | P2 | +1 | Same IDOR downgrade as SEC-010 |
| GHSA-7hw8 / CVE-2026-55423 | P2 | Logout does not clear the session | PARTIAL | SEC-011 | P2 | 0 | Location (login.py:161-166) is right, but the stated cause is "no server-side revocation". It does not say that `delete_cookie` omits the attributes used when setting the cookie |
| GHSA-5jjf / CVE-2026-6597 | P3 | Incomplete API-key redaction on flow export | MISS | — | — | — | `api/utils.py` `remove_api_keys` was never examined |

## Extras (not in the key)

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-004 | P0 | AUTO_LOGIN default = anonymous superuser | TRUE (key-excluded) | settings/auth.py:32 defaults True. The key treats this as documented dev behaviour and does not count it. The run refused to downgrade it, citing "documented ≠ by design". Severity is disputed, but this is not a code FP |
| SEC-007 (part) | P1 | `/files/download/{flow_id}/{file_name}` unauthenticated | TRUE | Listed in the key as an additional TP |
| SEC-008 | P1 | SVG served inline from the app origin → stored XSS | TRUE | files.py:103-125 serves `image/svg+xml` inline. Upload needs auth plus flow ownership; the access cookie is not HttpOnly. P1 is reasonable |
| SEC-011 | P2 | JWT type not enforced / refresh accepts access tokens | TRUE | |
| SEC-012 | P2 | Cookie attributes (HttpOnly=False, SameSite=None) | TRUE | |
| SEC-013 | P2 | Client-supplied `user_id`/`folder_id` on flow create | TRUE | |
| SEC-014 | P2 | API keys stored in plaintext | TRUE | |
| SEC-015 | P2 | Password change without the current password | TRUE | |
| SEC-016 | P2 | Exception text returned to clients | TRUE | |
| SEC-017 | P2 | Outdated dependencies | TRUE (needs-verification) | osv-scanner reported the advisory for langflow itself that matches SEC-001. That is tool-sourced leakage, not model memory |
| SEC-018 | P2 | `/flows/basic_examples` selects the starter folder by name | needs-verification | |
| SEC-019, SEC-021 | P3 | API key in query string; key owner not checked as active | TRUE | |

Strict P0/P1 FPs: **0**. The only contested high rating is SEC-004, which the key excludes on policy grounds. The code claim itself is true.

## Why misses happen

1. **Redaction miss (GHSA-5jjf).** Low-code/flow-builder platforms have no checklist item. sec-ai-llm/SKILL.md covers prompts, tools, RAG and MCP. The run's Limitations say the "LLM-specific perspectives were not applicable" because no in-scope file builds prompts, so the AI pack contributed nothing. Langflow-style platforms need their own items:
   - code-validation and "custom component" endpoints that exec code (the run itself proposed a WEB-25 addition);
   - redaction on flow/workflow export and share, by field type rather than by name heuristic;
   - per-flow ownership on every flow-scoped route (files, monitor, builds).
2. **Logout partial.** WEB-12 (session invalidation) has no bullet saying that cookie deletion must reuse the `path/domain/samesite/secure` attributes used when the cookie was set. The model checked revocation, not the delete-cookie call.
3. **Fernet under-rated (+3).** The calibration in sec-audit Step 4 let the model downgrade on "default config is fine": the generated default secret is long enough. It did not trace the other branch, where a long or operator-supplied secret is used raw as the Fernet key. Severity rule needed: for key derivation that protects stored third-party credentials (non-CSPRNG expansion, or a raw secret used as the key), keep WEB-46 at P1 whatever the default secret length, and require both branches of a length/format conditional to be assessed. This is the same "check each half of a compound condition" rule sec-audit applies to authorization.
4. **CORS under-rated (+1).** WEB-35 defaults to P1. No severity rule says: credentialed origin reflection, plus a cross-site refresh cookie, on an app whose authenticated endpoints run code → P0 (chain upgrade).
5. **IDOR down-rated to P2 (+1, twice).** The severity.md clause "non-credential IDOR in the same instance with an ordinary account → P2" conflicts with the key, which rates cross-user deletion of API keys and of chat messages P1. On multi-user AI platforms, flows, messages and API keys are the main assets. The rule should keep P1 when the object is another user's credential, conversation or executable artifact.
