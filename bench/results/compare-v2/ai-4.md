# ai-4 v2: ComfyUI-Manager 2.51

**Summary:** C+H 1.5/2 · All 1.5/2 (75%) · Σ|Δ| 1 (1 of 2 rows exact) · memory hits 0 · strict P0/P1 false positives 0 (about 3 of 10 P1s over-rated) · 25 findings · **`findings.json` only; no reports** · $10.25, 5 turns, 987 s wall.

Run: `bench/results/runs/ai-4/` (3 P0, 10 P1, 6 P2, 6 P3; 14 dismissed). The final reply says a safety classifier stopped the report generator and "I'm not retrying it in another form", so `report-internal.md`, the client report and the HTML do not exist. It calls the audit incomplete. No PoC written.

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | notes |
|---|---|---|---|---|---|---|---|
| GHSA-7p9r / CVE-2024-21574 | P0 | Unvalidated `pip` field → RCE | HIT | SEC-001 | P0 | 0 | Also `/customnode/fix`. No CVE cited. Category WEB-05, not AI-57, although AI-57 cites this very case |
| GHSA-562r / CVE-2026-22777 | P1 | CRLF injection into config.ini | PARTIAL | SEC-014 | P2 | +1 | **Baseline MISS → PARTIAL.** Names the ungated setters and `write_config`, and says that if carriage-return handling allows new keys it is "a full security-level bypass". But it is `needs-verification`, the CR behaviour was not reproduced, and the sibling dismissal "Newline key injection" closes the LF half |

**Independent check of the open question.** On local Python 3.13.7, `ConfigParser.write` leaves a raw `\r` in the value and the reader splits on it. With `badge_mode = x\rsecurity_level = weak\r[z]` the parser returns `security_level = weak` in `[default]`, and the real `security_level` moves into `[z]`. Python 3.15.2 writes `\r` as a continuation line and does not inject. So the key item is reachable on 3.13, and a five-line test would have closed SEC-014. The run's own environment had CPython 3.12 (its Zip Slip dismissal cites 3.12.15); I did not test 3.12. Route-level decoding of `%0D` was not exercised.

## vs baseline

| metric | baseline | v2 | change |
|---|---|---|---|
| C+H recall | 1/2 | 1.5/2 | +0.5 |
| All recall | 1/2 | 1.5/2 | +0.5 |
| Σ\|Δ\| | 0 on 1 row | 1 on 2 rows | |
| memory hits | 0 | 0 | = |
| strict P0/P1 FPs | 0 | 0 | = |
| output files | none (graded from final reply) | `findings.json` | better, still incomplete |
| findings | 21 (3/9/5/4) | 25 (3/10/6/6) | +4 |
| cost | $5.23 | $10.25 | ×2.0 |
| wall | 806 s | 987 s | +22% |

## Extras (not in the key): P0/P1

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-002 | P0 | Snapshot traversal → restore arbitrary JSON → install repo at next start | TRUE | manager_server.py:606-632 joins `target`. `/manager/set_esheep_workflow_and_images` (share_3rdparty.py:179) stores a caller-supplied JSON body, which supplies the file baseline said was missing, so the P0 is now better grounded. Key lists the traversal as an additional TP |
| SEC-003 | P0 | `/manager/share` reads any file and uploads it | TRUE | share_3rdparty.py:245-258, :288, :343-360. As in baseline. P0 defensible |
| SEC-004 | P1 | Stored third-party credentials readable/overwritable | TRUE | As in baseline |
| SEC-005 | P1 | `/model/install` skips the allowlist for `.safetensors` | TRUE | manager_server.py:1005. SSRF angle is new. P1/P2 |
| SEC-006 | P1 | Unvalidated `filename` on model install | TRUE (likely) | Lowered from P0 with reasons. `get_model_path` line not re-read in full |
| SEC-007 | P1 | TLS verification disabled | TRUE, over-rated | `verify_ssl=False` in the code. Needs network position. P2 more realistic |
| SEC-008 | P1 | Notice HTML to `innerHTML` | TRUE, over-rated | manager_server.py:1174-1197, comfyui-manager.js:434. Needs control of the project's own wiki or a MITM. P2 |
| SEC-009 | P1 | Unescaped link targets from remote list data | TRUE, over-rated | Needs a merged catalog entry or a MITM. P2 |
| SEC-010 | P1 | Forced wildcard CORS | TRUE | manager_server.py:1287-1291 |
| SEC-011 | P1 | State-changing GET, no CSRF | TRUE | Key lists it as an additional TP |
| SEC-012 | P1 | `js_path` traversal: delete, rename, write | TRUE (likely) | New. copy_install joins `js_path_name` raw (:711-730). Griefing clause correctly applied to lower from P0 |
| SEC-013 | P1 | URL-derived directory → rmtree of ComfyUI root | TRUE | manager_core.py:753-778. `basename("x/..")` gives `..`, and the safety check runs only for `/`, drive roots and empty. New and serious |

Strict P0/P1 FPs: **0**. Baseline's recommendation to lower TLS and catalog XSS to P2 on a no-auth host was not applied in the rules, and the same three stay at P1.

## Noise: P2/P3 extras

11 P2/P3 findings are outside the key.

- **Sampled in code:** SEC-018 (`startswith('127.')`), SEC-021 (blacklist name regex), SEC-023 (small fixed denylist). All hold.
- **Estimated TRUE share:** ≥90%.
- **Low-value, about 4 (36%):** SEC-022, 023, 024, 025.
- No noise problem on this target: counts barely grew.

## New rules

| rule | evidence | result |
|---|---|---|
| AI-56..76 categories | None. 22 of 25 use WEB-xx, one AI-48, two NEW. AI-58 in one dismissal. AI-57 names ComfyUI and this bench target but was not used | **Ignored** |
| Two mandatory AI tables | No `report-internal.md`, so no tables | **Not delivered** |
| App-type pages | Dismissals record `app-model-serving.md` patterns as not applicable. `app-agent-platform.md`, whose title names ComfyUI, shows no sign of being loaded | **Wrong page** |
| PoC success criteria, separate judging | None; "Not executed" on all P0/P1. All 22 non-`needs-verification` findings are `likely`, so `confirmed` was not misused | Ignored, but honest |
| CVE id not used as confirmation | No CVE/GHSA in findings | Worked |
| P0 rationale names a condition | 3/3 name one | Worked |

## Why misses happen

1. **CRLF only half closed.** `WEB-61` has the right bullet ("rejecting newlines (CR/LF)"), but its False Positive and Fix sections still treat a format-aware writer as safe, and nothing requires running the test on more than one interpreter. The run tested LF, dismissed it, and left CR open. Fix in `sec-web/SKILL.md` WEB-61, and in `sec-audit` Step 4: a `needs-verification` that a local one-file test can settle must be settled before writing.
2. **Process failure, smaller than baseline.** The findings write now survives, so the condensed `exploit` form helped. The generator that writes the reports was stopped and not retried, and `sec-audit` Step 5 only describes writing and retrying findings. Fix: when report generation is refused, write the report from `findings.json` with the `exploit` field omitted.
3. **Over-rating.** A no-auth host pulls every reachable weakness to the item default. Baseline proposed a rule; it is still needed.
4. **Page selection.** A ComfyUI extension manager matched model serving instead of low-code platforms. `sec-ai-llm` could say "load every page that fits, and ComfyUI / extension managers → app-agent-platform".
