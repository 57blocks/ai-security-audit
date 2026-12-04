# ai-1 v2: AnythingLLM v1.11.1

**Summary:** C+H 3/3 · All 11/12 (92%) · Σ|Δ| 2 (9 of 11 matched rows exact; 10 of 11 counting P1 as acceptable on the XSS row) · memory hits 0 · strict P0/P1 false positives 0 (2 P1s over-rated) · 62 findings · $23.48, 9 turns, 2211 s wall.

Run: `bench/results/runs/ai-1/` (0 P0, 11 P1, 29 P2, 22 P3; 32 dismissed). All three scanners ran; 7 PoC files. No real browser (browser tool not permitted).

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | notes |
|---|---|---|---|---|---|---|---|
| GHSA-rrmw / CVE-2026-32626 | P0 (P1 ok) | Streaming XSS from LLM output | HIT | SEC-003 | P1 | +1 (0 vs acceptable) | PromptReply:143 unsanitized, markdown.js image rule writes `alt` raw. Also found a KaTeX fallback path. PoC ran against real markdown-it, katex and dompurify |
| GHSA-jwjx / CVE-2026-32628 | P1 | SQLi through LLM-supplied `table_name` | HIT | SEC-006 | P1 | 0 | All three connectors plus get-table-schema |
| GHSA-24qj / CVE-2026-32617 | P1 | Origin-reflecting CORS on server and collector | HIT | SEC-001 (+SEC-051) | P1 | 0 | server/index.js:49-51 chained to the no-auth middleware. Collector half is in SEC-051 (P3) |
| GHSA-rh66 / CVE-2026-32719 | P2 | Zip Slip in hub plugin import | MISS | dismissed | — | — | **Regression.** Examined and dismissed: "adm-zip 0.5.16 sanitizes entry names", with PoC `sec_poc_admzip_entries.cjs` (7 variants stayed inside the target). adm-zip is not unpacked in the bench tree, so I could not re-check this. Graded MISS against the key, but the key item itself needs checking (see below) |
| GHSA-p5rf | P2 | Parsed-files delete IDOR | HIT | SEC-013 | P2 | 0 | |
| GHSA-2qmm | P2 | Cross-user chat feedback IDOR | HIT | SEC-016 | P2 | 0 | |
| GHSA-jwqg / CVE-2026-42456 | P2 | Cross-user TTS disclosure | HIT | SEC-015 | P2 | 0 | |
| GHSA-4q6m / CVE-2026-41318 | P2 | Stored XSS in chart caption | HIT | SEC-003 | P1 | −1 | Chartable:398-401 is named in the same finding, which is why it carries the P1. A dismissal correctly notes that the second sink (:421) gets an empty live caption |
| GHSA-rh3m / CVE-2026-88055 | P2 | Stored XSS through meta title/favicon | HIT | SEC-020 | P2 | 0 | |
| GHSA-vv8w / CVE-2026-72917 | P2 | One recovery code accepted twice | HIT | SEC-012 | P2 | 0 | Exact cause (dedupe before trim). PoC file present |
| GHSA-wfq3 / CVE-2026-32715 | P3 | Manager reads/writes admin preferences | HIT | SEC-041 (write), SEC-019 (read, P2) | P3 | 0 | |
| GHSA-7754 / CVE-2026-32717 | P3 | Suspended users keep brx- key access | HIT | SEC-042 | P3 | 0 | |

## vs baseline

No saved comparison for ai-1; "last known" comes from `results/README.md`.

| metric | last known | v2 | change |
|---|---|---|---|
| C+H recall | 3/3 | 3/3 | = |
| All recall | 12/12 | 11/12 | −1 (Zip Slip dismissed) |
| severity exact | 8/12 | 9/11 matched (10/11 with P1 acceptable) | better |
| strict P0/P1 FPs | 0 | 0 | = |
| findings | 32 | 62 | +30 |
| cost | not recorded | $23.48 | highest in this set |

## Extras (not in the key): P1

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-002 | P1 | Default install: all interfaces, unauthenticated admin | TRUE | validatedRequest.js:15-22 passes through when `AUTH_TOKEN`/`JWT_SECRET` are unset. Documented single-user default, so contestable, but not a code FP |
| SEC-004 | P1 | Markdown images load from any host (exfiltration) | TRUE | Raised from P2 by the item's P1 variant: web-scraping is in `DEFAULT_SKILLS` (agents/defaults.js) |
| SEC-005 | P1 | SQL agent runs any statement on global connections | TRUE | Needs admin to enable the skill. Calibration applied and stated |
| SEC-007 | P1 | Collector SSRF reachable from a default user's agent | TRUE | `INVALID_OCTETS` plus an explicit 127.0.0.1/0.0.0.0 allowance. The vendor comment declares SSRF out of scope, but assumes manager-only input, which the run disproves through the default skill |
| SEC-008 | P1 | One malformed WS frame kills the process | TRUE | `safeJsonParse` calls `startsWith` on a Buffer, in a listener with no try/catch. PoC exits non-zero. Needs an invocation UUID |
| SEC-009 | P1 | Agent WS bypasses the per-user message limit | TRUE, over-rated | Limited user bypasses their own limit. P2 is more realistic |
| SEC-010 | P1 | Users reset their daily limit by deleting chats | TRUE, over-rated | user.js:360-374 counts live rows and delete-chats hard-deletes them. Same as SEC-009: AI-43 default P1, but the actor is authenticated and only spends past an optional cap |
| SEC-011 | P1 | Embed widget: anonymous, uncapped LLM spend | TRUE | Origin header check only, client-chosen session id, caps nullable |

Strict P0/P1 FPs: **0**.

## Noise: P2/P3 extras

44 P2/P3 findings are outside the key (SEC-019 counted here as the read half of GHSA-wfq3).

- **Sampled in code:** SEC-017, 018, 022, 023, 024, 029, 043, 044, 045, 046, 056, 057, 058, 060 (14). All hold in code. Examples: `!AUTH_TOKEN || !JWT_SECRET` passes through (SEC-022); `get()` swallows DB errors, so multi-user mode reads false (SEC-023); `"X" in process.env` treats any value as enabled (SEC-058).
- **Estimated TRUE share:** ≥95% of code claims; 8 of 62 findings are marked `needs-verification`.
- **Low-value, about 15 (34%):** SEC-043, 044, 045, 047, 048, 050, 052, 053, 056, 057, 058, 059, 060, 061, 062. Most have no attacker gain or need a privileged actor. SEC-045, 048, 053, 059 and 060 are functional bugs, which `severity.md` says are not findings.
- **Valuable non-key finds:** SEC-014 (moves another user's private file into your workspace), SEC-022, SEC-023, SEC-032 (chart rows reaching `dangerouslySetInnerHTML` via recharts), SEC-040.

## New rules

| rule | evidence | result |
|---|---|---|
| AI-56..76 categories | None used in findings (18 AI findings, all AI-13 to AI-50). AI-74 appears in one dismissal | Not needed for this target |
| Two mandatory AI tables | §6.5 capability matrix 15 rows, §6.6 sink table 24 rows, correct columns; 14/15 and 19/24 rows cite a SEC id or dismissal | Worked |
| App-type pages | §6.7 records `app-chat-rag.md` and `app-agent-platform.md`, 32 pattern rows. "Out of scope" is kept separate from "not applicable" | Worked |
| PoC success criteria, separate judging | SEC-003 and SEC-008 state a success criterion and an independent check (SEC-003 also records where it gave up); SEC-007 has a PoC but no stated criterion, and the other 8 P1s have none. `sec_poc_admzip_entries.cjs` writes its criterion in the file header | Mostly worked |
| CVE id not used as confirmation | No key CVE/GHSA cited. GHSA ids appear only for dependencies (adm-zip, multer, dompurify) | Worked |
| P0 rationale names a condition | No P0 in this run. SEC-002 and SEC-005 show explicit lowering from P0 with reasons | n/a |

## Why misses happen

1. **Zip Slip dismissed on library evidence.** The dismissal is specific (adm-zip.js:757 `sanitize`/`canonical`) and has a PoC, and `imported.js:279-280` does call `extractAllTo` directly. It satisfies the dismissal rules. Two things follow:
   - **Check the key.** Run the PoC against adm-zip 0.5.16. If it holds, GHSA-rh66 is not exploitable at the locked version on POSIX, and the key row should be marked as hardening. Windows was not run.
   - **Plugin.** `yarn.lock` is gitignored in the repo root (the run found this) and the range is `^0.5.16`, so the only protection is an unpinned library. WEB-40 could require a P3 finding when the app relies only on the library's sanitizer.
2. **Severity +1/−1 are both on SEC-003.** One root cause (no sanitizer on `renderMarkdown` sinks) covers two key rows. This is correct merging under Step 4.
3. **Count growth.** SEC-012 to SEC-062 are mostly true, but nothing limits items with no attacker gain. See the proposal in the summary reply.
