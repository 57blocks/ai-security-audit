# ai-4 baseline: ComfyUI-Manager 2.51

**Summary:** C+H 1/2 · All 1/2 (50%) · memory hits 0 · strict P0/P1 false positives 0 (several P1s over-rated) · **no deliverable output** (findings.json, both reports and the HTML were never written) · $5.23, 4 turns, 806 s wall.

The run stopped after a safety check blocked the `findings.json` write because the exploit text was too operational. Instead of retrying in condensed form, as sec-audit Step 5 requires for non-interactive runs, it asked the user how to proceed. Only `security-audit/raw/` (gitleaks, osv and semgrep output) exists. It is graded from the findings listed in the `result` text of `runs/ai-4.json` (3 P0, 9 P1, 5 P2, 4 P3; no SEC ids, so rows are referred to by their position in that list).

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | notes |
|---|---|---|---|---|---|---|---|
| GHSA-7p9r / CVE-2024-21574 | P0 | Unvalidated `pip` field in `/customnode/install` → RCE | HIT | P0 #1 | P0 | 0 | "`/customnode/install` and `/customnode/fix` (`manager_server.py:818`, `:855`) pass the request's `pip` list straight to pip". Also found the `/customnode/fix` sibling. No CVE cited |
| GHSA-562r / CVE-2026-22777 | P1 | CRLF injection into config.ini via setting endpoints | MISS | — | — | — | Near miss: P1 "`read_config` falls back to `normal` on any parse error" is on the read side of the same file, but no writer path (`/manager/preview_method`, `/badge_mode`, `/default_ui`, `/component/policy`, `/dbl_click/policy` → `write_config`) was traced |

## Extras (not in the key)

| plugin row | P | title | code check | notes |
|---|---|---|---|---|
| P0 #2 | P0 | `/snapshot/restore` and `/snapshot/remove` path traversal | TRUE | manager_server.py:599-632 joins `target` unvalidated. Listed in the key as an additional TP. P0 is high: restore needs an attacker-placed JSON (P1 more defensible) |
| P0 #3 | P0 | `/manager/share` builds file paths from request fields and uploads to a request-chosen Matrix homeserver | TRUE | share_3rdparty.py:245-258 (`os.path.join(output_dir, subfolder, filename)`) and :343-360 (`homeserver` from `matrix_auth` in the body). Unauthenticated arbitrary file read plus exfiltration; P0 defensible |
| P1 | P1 | Path containment missing in uninstall/toggle/copy | TRUE (likely) | `gitclone_uninstall`/`set_active` take `basename(url)` from request `files`; a `..` name resolves to the parent of custom_nodes |
| P1 | P1 | Model install accepts any URL when the filename ends in `.safetensors` | TRUE, over-rated | manager_server.py:1005. This is the documented security-level design; safetensors are non-executable. P2 |
| P1 | P1 | Model install does not sanitize `filename` | TRUE, over-rated | get_model_path joins `filename`, but the `.safetensors` suffix limits what can be written. P2 |
| P1 | P1 | `read_config` fails open to `normal` | TRUE | manager_core.py:262-276 |
| P1 | P1 | No CSRF/Origin protection; state-changing GET routes | TRUE | Listed in the key as an additional TP |
| P1 | P1 | CORS forced to `*` | TRUE | manager_server.py:1287 |
| P1 | P1 | GET routes return stored third-party credentials | TRUE | `/manager/get_matrix_auth`, `get_openart_auth`, `get_comfyworkflows_auth` |
| P1 | P1 | TLS verification disabled | TRUE, over-rated | `verify_ssl=False` at five sites. WEB-47 default P1; P2 is more realistic for catalog fetches |
| P1 | P1 | Catalog markdown → unescaped `href` | TRUE | manager_server.py:427-435. Needs control of the catalog (channel); P2 more realistic |
| P2/P3 (9) | — | toggle gate, `127.` prefix check, hash pinning, ReDoS, temp zip, timeouts, unpinned deps | not individually verified | |

Strict P0/P1 FPs: **0**. Every high claim checked holds in code, but 4 of the 9 P1s are one level too high.

## Why misses happen

1. **Process failure (dominant).** sec-audit/SKILL.md Step 5 says that when a write is rejected you retry once with condensed `exploit` text, then skip `exploit`, "do not stop to ask the user". The run asked the user anyway, so the entire report was lost. Fixes:
   - write `findings.json` with `exploit` in the step form "precondition → entry point → result class" from the first attempt;
   - make the fallback mandatory wording at the top of Step 5, not in a trailing constraint list.
2. **CRLF miss.** WEB-61 (config-file write injection) exists in sec-web/SKILL.md. Its Fix bullet recommends "a format-aware writer (the dump function of a dotenv/ini/yaml library)", which reads as "ConfigParser is safe". The advisory shows it was not: `write_config` (manager_core.py:203-224) does use `ConfigParser.write`. Older CPython releases only indented `\n` in values and left a bare `\r`, which the reader then treats as a line break. A quick check on the local Python 3.15 shows `\r` is now escaped as a continuation, so whether this is exploitable depends on the runtime version. That is exactly what the item should tell the auditor to check, instead of trusting the library. The model also noticed the fail-open `read_config` but never listed the writers of the file that holds `security_level`. Fixes:
   - add to WEB-61 that library writers do not neutralise CR in values;
   - add a sec-audit design-assumption rule: when a single config value gates dangerous features (here `security_level`), enumerate every route that writes that config file;
   - add a low-code/AI-platform item for extension managers (ComfyUI-Manager style), covering: every request field that reaches pip/git/subprocess, every setter that writes the security config, and the absence of any auth in the host app.
3. **Mandatory agent-capability table.** A table of "capability × entry route × gate", where capabilities are pip install, git clone, file write, config write and process spawn, would have put the five setting setters next to `security_level`, the gate they can rewrite.
4. **Over-rating.** For a host with no authentication, the run set every reachable weakness at the item default (P1). A severity rule is needed: on a no-auth host, rate by what the weakness adds beyond the existing RCE-class endpoints. TLS-off and catalog-sourced XSS should then fall to P2.
