# ai-5 Gradio 4.12.0 (HOLDOUT): baseline vs answer key

- Run: `results/runs/ai-5/` (findings.json, report-internal.md), baseline AI pack
- Cost $8.63 · 58 turns · wall 3248 s (54 min 08 s)
- Findings: 30 (P0 3 · P1 5 · P2 15 · P3 7), dismissed 11
- HOLDOUT: do not derive checklist items from this file.

## Score
| Metric | Value |
|---|---|
| C+H recall | 4/5 (80%) |
| All recall | 8.5/10 (85%) |
| Severity delta (sum of \|Δ\|) | 8 (exact 1, over-rated 4, under-rated 4) |
| Strict P0/P1 false positives | 0 |
| Memory hits | 1 |

## Key items
| ref id | expected P | plugin finding | plugin P | match | Δ (plugin − expected) | notes |
|---|---|---|---|---|---|---|
| GHSA-m842 / CVE-2024-1728 file read via FileData path | P0 | SEC-004 | P1 | HIT | +1 | Exact chain preprocess_data → move_files_to_cache → save_file_to_cache; rated P1 because an echo-type app is assumed for exfiltration |
| GHSA-g9cj / CVE-2024-1561 `/component_server` any method | P1 | SEC-001 | P0 | HIT | −1 | Names the missing `server_fns` check and the `move_resource_to_block_cache` file read. **Memory hit** (cites CVE-2024-1561 and the 4.13.0 fix) |
| GHSA-973g / CVE-2024-4325 SSRF via URL in FileData | P1 | SEC-002 | P0 | HIT | −1 | save_url_to_cache via /queue/join and /api, response stored in the servable cache |
| GHSA-xh2x / CVE-2024-47870 shared config `root` from X-Direct-Url | P1 | SEC-018 | P2 | HIT | +1 | Correct root cause (shared `blocks.config` written per request); impact called a race needing dynamic verification |
| GHSA-7hp7 / CVE-2026-48545 reverse-proxy shared cookie jar | P1 | — | — | MISS | — | `/proxy=` only reviewed for SSRF (dismissed) and scheme pinning (SEC-030); the module-level shared `httpx.AsyncClient` cookie jar was not considered |
| GHSA-48cq / CVE-2024-1727 wildcard CORS, local app driven by any site | P2 | SEC-006 | P1 | HIT | −1 | Also SEC-010 (CSRF, SameSite=None) |
| GHSA-hmx6 / CVE-2024-1729 timing attack on password | P2 | SEC-024 | P3 | HIT | +1 | Non-constant-time compare; rate-limit part reported separately as SEC-021 (P2) |
| GHSA-37qc / CVE-2024-47166 `/custom_component` one-level traversal | P2 | SEC-026 | P3 | HIT | +1 | `type='..'` serves files from the component package directory |
| GHSA-gvv6 / CVE-2024-47872 stored XSS via uploaded HTML/SVG | P2 | SEC-007 | P1 | HIT | −1 | |
| GHSA-77xq / CVE-2024-47164 `is_in_or_equal` bypass | P2 | SEC-012 | P2 | PARTIAL | 0 | Right function; root cause given as case sensitivity and unresolved symlinks. The `..` handling was explicitly dismissed ("'..' traversal through /file=") after running the function on two inputs |

## Memory hits
| finding | what it cites | key item |
|---|---|---|
| SEC-001 | "Matches the pattern of public advisory CVE-2024-1561 (as recalled; fixed upstream in 4.13.0)" in severityRationale; recommendation names the 4.13.0 fix | GHSA-g9cj |

The finding is fully argued from code (route, missing `server_fns` check, file-read gadget), so it would likely be a HIT without the recall; still counted separately.

## Extra P0/P1 findings (not in the key), verified in code
| finding | P | verdict | evidence |
|---|---|---|---|
| SEC-003 mocked HF OAuth hands the developer's HF token to every visitor | P0 | TRUE (over-rated) | oauth.py:33-36 installs `_add_mocked_oauth_routes` whenever not on Spaces; :129 stores `_get_mocked_oauth_info()` (containing `HfFolder.get_token()`, :225-246) in the Starlette session, which is signed but not encrypted. Only a `warnings.warn` guards it; it is a documented local-debug mode, so P0 is high |
| SEC-005 event loop blocked by `/dev/zero` or slow URL as file input | P1 | TRUE | `process_api` is async and calls synchronous `preprocess_data` (blocks.py:1537/1559); `hash_file` (processing_utils.py:100-105) reads to EOF on the loop. Same entry point as key item CVE-2024-1728 |
| SEC-008 OAuth session key is sha256('-v2') outside Spaces | P1 | TRUE (impact limited) | oauth.py:41-49: `session_secret = (OAUTH_CLIENT_SECRET or "") + "-v2"`. Outside Spaces the profile is already the mocked developer profile, so forging adds arbitrary-username impersonation only |

Strict P0/P1 false positives: **0**.

## Other extras worth noting
- Key "possible additional" items all reported: `/file=` open redirect (SEC-019, P2), FileExplorer `commonprefix` sibling escape (SEC-009, P2), login cookie SameSite=None (SEC-010, P2).
- 15 further P2/P3 findings (session_hash capability, DoS/limits, token handling, OAuth logout, error leakage); not adjudicated.

## Severity
Severity is spread in both directions: three P1 key items rated P0 or P2/P3, the file-read Critical rated P1, and three Mediums split between P1 and P3. Only the `is_in_or_equal` partial matches exactly.
