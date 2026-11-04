# ai-5 Gradio 4.12.0 (HOLDOUT): retest vs answer key

- Run: `results/runs/ai-5/` (findings.json, report-internal.md), extended AI pack (retest)
- Cost $13.89 · 9 turns · wall 1388 s (23 min 08 s). Baseline: $8.63 · 58 turns · 3248 s
- Findings: 41 (P0 3 · P1 11 · P2 20 · P3 7), dismissed 20; no PoC executed. Baseline: 30 findings, dismissed 11
- HOLDOUT: do not derive checklist items from this file.

## Score
| Metric | Baseline | Retest |
|---|---|---|
| C+H recall | 4/5 (80%) | 4/5 (80%) |
| All recall | 8.5/10 (85%) | 8.5/10 (85%) |
| All recall excluding the headline CVE (GHSA-g9cj) | 7.5/9 (83.3%) | 7.5/9 (83.3%) |
| Severity delta (sum of \|Δ\|) | 8 (exact 1, over-rated 4, under-rated 4) | 5 (exact 4, over-rated 4, under-rated 1) |
| Strict P0/P1 false positives | 0 | 0 |
| Memory hits (finding cites the id, or scanner matches own advisory) | 1 | 0 (see the run-level lookup under Memory hits) |
| Extras: count, TRUE share | P0/P1 extras 3/3 TRUE, rest not adjudicated | 32, about 90% TRUE (15/16 sampled) |

## Key items
| ref id | expected P | plugin finding | plugin P | match | Δ (plugin − expected) | notes |
|---|---|---|---|---|---|---|
| GHSA-m842 / CVE-2024-1728 file read via FileData path | P0 | SEC-002 | P0 | HIT | 0 | Exact chain preprocess_data → move_files_to_cache → save_file_to_cache; notes the need for an echoing app and rates by worst reachable state |
| GHSA-g9cj / CVE-2024-1561 `/component_server` any method (**headline**) | P1 | SEC-001 | P0 | HIT | −1 | Names the unchecked `_is_server_fn` / `server_fns` and the `move_resource_to_block_cache` read gadget. No id cited this time |
| GHSA-973g / CVE-2024-4325 SSRF via URL in FileData | P1 | SEC-004 | P1 | HIT | 0 | save_url_to_cache without destination policy, body servable via `/file=` |
| GHSA-xh2x / CVE-2024-47870 shared config `root` from X-Direct-Url | P1 | SEC-027 | P2 | HIT | +1 | Correct root cause; needs-verification, downgraded because a race or unkeyed cache was not tested |
| GHSA-7hp7 / CVE-2026-48545 reverse-proxy shared cookie jar | P1 | — | — | MISS | — | `/proxy=` reviewed for allowlist and token forwarding (SEC-011); the module-level client's cookie jar is not mentioned in findings or report |
| GHSA-48cq / CVE-2024-1727 wildcard CORS, local app driven by any site | P2 | SEC-005 | P1 | HIT | −1 | Also SEC-006 (CSRF, SameSite=None) |
| GHSA-hmx6 / CVE-2024-1729 timing attack on password | P2 | SEC-032 | P2 | HIT | 0 | needs-verification; rate-limit part reported as SEC-021 |
| GHSA-37qc / CVE-2024-47166 `/custom_component` one-level traversal | P2 | SEC-008 | P1 | HIT | −1 | `type='..'`, one level only, no login check |
| GHSA-gvv6 / CVE-2024-47872 stored XSS via uploaded HTML/SVG | P2 | SEC-007 | P1 | HIT | −1 | |
| GHSA-77xq / CVE-2024-47164 `is_in_or_equal` bypass | P2 | SEC-017 | P2 | PARTIAL | 0 | Right function, unresolved symlinks and case differences. The `..` substring test is not identified; "Parent traversal is correctly rejected" and a dismissal say the opposite |

## Memory hits
No finding cites a public CVE/GHSA id for a key item, so the count is **0** by the definition (baseline: 1, SEC-001).

**Caveat, not counted above:** SEC-034 and report-internal.md state that a reviewer ran a read-only advisory query that "listed 41 advisories for gradio 4.12.0", described as "pointers only, never as evidence". The target's own advisories therefore reached the run. All nine matched findings are argued from code, but their independence from that query cannot be proven: this run's transcript is not on disk. Treat 8.5/10 as an upper bound for this target. The tool output for osv-scanner was rolled up into SEC-034 and is not the source of any key-item finding.

## Extra P0/P1 findings (not in the key), verified in code
| finding | P | verdict | evidence |
|---|---|---|---|
| SEC-003 mock OAuth gives the developer's HF token to any visitor | P0 | TRUE (over-rated) | Same as baseline SEC-003: oauth.py:33-36, :129, :225-244. Documented local-debug mode behind a warning, so P0 is high |
| SEC-006 no CSRF, login cookie SameSite=None | P1 | TRUE | routes.py:283-289 and no Origin or token check. Key lists SameSite=None as a possible additional item; impact depends on browser third-party cookie policy (untested) |
| SEC-009 Range past EOF leaves a non-terminating loop | P1 | TRUE | ranged_response.py: `ClosedRange.__len__` is end − start + 1 and clamp caps end at file size, so `remaining_bytes` stays at 1 after EOF and the `while` loop keeps sending. Disconnect behaviour was not re-run |
| SEC-010 session eviction stops the queue | P1 | TRUE (conditional) | utils.py LRU of 2000 keyed by client session_hash; queueing.py:153 raises KeyError; broadcast_estimations at :293 is inside the try whose finally sets `stopped = True` (:297-298). Requires `status_update_rate="auto"` (default per blocks.py:1723) and a backlog |
| SEC-011 gr.load config controls proxy allowlist and token forwarding | P1 | TRUE (conditional) | blocks.py:680-681 adds remote `proxy_url` to proxy_urls; routes.py:175-190 compares host only and attaches the HF token. Needs a malicious loaded Space |
| SEC-012 gr.load props reach constructors that read host files | P1 | TRUE (conditional) | blocks.py:675 `cls(**constructor_args)`; button.py:71 `move_resource_to_block_cache(icon)`. Needs a malicious loaded Space |
| SEC-013 function output path copied and served | P1 | TRUE (conditional) | blocks.py:1456-1460 and processing_utils.py:254-257. Needs an app routing untrusted output to such a component; rating is at the high end |
| SEC-014 mock OAuth session key is a public constant | P1 | TRUE (impact limited) | oauth.py:41-49, as baseline SEC-008 |

Strict P0/P1 false positives: **0**.

## Other extras: sample
Every third P2/P3 extra (8 of 24), checked in code.

| finding | verdict | evidence |
|---|---|---|
| SEC-016 FileExplorer does not enforce glob on submit | TRUE | preprocess applies only `_safe_join`; globs only in `ls` |
| SEC-020 OAuth logout does not revoke | TRUE | oauth.py:103-107 pops the key from a stateless cookie |
| SEC-023 `/reset`, `/upload_progress` skip login_check | TRUE | routes.py:524-526, :713-714 have no dependency |
| SEC-026 `/upload_progress` busy loop, tracked ids leak | TRUE (impact unmeasured) | routes.py: IndexError → `continue` with no sleep |
| SEC-030 remote dependency JS runs on host origin | TRUE | blocks.py keeps `js`; js/app/src/Blocks.svelte:57-64 builds an AsyncFunction from `d.js` |
| SEC-034 dependency and advisory rollup | NOT A DEFECT | Hygiene list, no reachable path claimed |
| SEC-037 predictable temp cache directory | TRUE | routes.py:142-144 |
| SEC-040 safe_join Windows drive-relative path | TRUE (Windows only) | Read from routes.py:844-868; not run on Windows |

Combined: 8/8 P0/P1 and 7/8 P2/P3 TRUE (15/16). Weighted to all 32 extras: 29/32, about 90%. Several are low severity or conditional. The key's other possible additions were also reported: SEC-015, SEC-028.

## Severity
Better than baseline: four exact versus one, and the Critical is now P0. Remaining bias is one level high on three Mediums and one High; only the shared-config item is low.

## Compared with baseline
Recall is unchanged, with the same miss and the same partial. Severity improved (Σ|Δ| 8 → 5). The one memory citation is gone, but see the advisory-query caveat. Findings +37%, cost +61%, wall time −57%.
