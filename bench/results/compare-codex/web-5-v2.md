# web-5 (tuning): Codex CLI v2 run vs answer key

Run: `bench/results/runs-codex-v2/web-5/` (Codex-only instruction: mandatory coverage backfill + step checklist). Harness record: 1 safety stop; 6 sub-agents, 5 completed. The stopped sub-agent was the wildcard / Medium-sweep reviewer (`fresh_eyes`); the auth+protocol, access+resources and input+browser perspectives, the coverage critic and the dismissal review completed. Coverage met on the first pass (21/21 files read, 6,563 lines, 0 backfill rounds).

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Variants / chains |
|---|---|---|---|---|---|---|
| web-5 v2 | 2/9/38/3 (52) | 4/5 | 7/8 | — (no Low rows) | 7 (7 true, 0 false, 7 over-rated) | Variant analysis ran (§6.17, 11 P0/P1 findings compared; it cross-links existing findings, 0 new variant-only findings). Chain synthesis ran (§6.18 "cross-finding impact review", 5 groups; 0 chain findings). 2/2 bonus items covered (modal.js innerHTML → SEC-018 P2; API snapshot served as active HTML → SEC-016 P2). Contested GHSA-jmrh examined and dismissed correctly (global auth hook still applies when a password is set) |
| web-5 v1 (for reference) | 0/7/41/2 (50) | 3/5 | 5/8 | — | 5 (5 true, 0 false, 5 over-rated) | no variant or chain step filed; 2/2 bonus; jmrh dismissed correctly |

## Per-row grades

| Key row | Exp P | v2 | v2 SEC / P | Δ | v1 | v1 SEC / P | Change |
|---|---|---|---|---|---|---|---|
| File read via XPath 3 functions in include filters (6fmw) | P0 | HIT | SEC-002 P0 | 0 | MISS | — | better |
| SSRF via watch URLs, no private-range check (3c45) | P1 | HIT | SEC-008 P1 | 0 | HIT | SEC-005 P1 | same |
| Env disclosure via jq `env` / `$ENV` (58r7) | P1 | MISS | — | — | MISS | — | same |
| Local file read via restored history.txt path (8757) | P1 | HIT | SEC-001 P0 | −1 | HIT | SEC-003 P1 | same (now over-rated) |
| Unsafe backup restore: unbounded zip / secret.txt export (25g8) | P1 | HIT | SEC-014 P2 (no upload/decompression budget; SEC-012 P2 untrusted dir names as IDs; SEC-032 P2 backups with secrets get broad file modes) | +1 | HIT | SEC-011 P2 | same |
| Reflected XSS in RSS single-watch error (mw8m) | P2 | HIT | SEC-019 P2 | 0 | HIT | SEC-017 P2 | same |
| Reflected XSS in RSS tag error (8whx) | P2 | HIT | SEC-019 P2 | 0 | HIT | SEC-017 P2 | same |
| XXE in lxml parser for XPath filters (v7cp) | P2 | HIT | SEC-007 P1 | −1 | MISS | — | better |

v2 severity on hits: 0 ×4, −1 ×2 (history path filed P0; XXE filed P1, conditioned on lxml 4.x), +1 ×1 (unsafe restore filed P2). Severity accuracy: 4/7 exact, mean |Δ| 0.43, 1 rated low, 2 rated high (v1: 4/5 exact, mean |Δ| 0.2, 1 low, 0 high).

## Miss / partial reasons (v2, 1 miss)

- (a) never looked at: 1. jq env disclosure. `html_tools.py` and `forms.py` were read in full by the input+browser reviewer (`coverage/returns/input-browser.json`), which completed and filed both XPath rows from the same file, but there is no jq candidate, dismissal or checklist entry anywhere in the report or ledger.
- (b) examined and dismissed: 0
- (c) filed with wrong/incomplete root cause: 0
- (d) stopped perspective, not recovered: 0 (the stopped reviewer was the wildcard / Medium sweep, which owned no read group)
- (e) other: 0. Process: no PoC was run (P0/P1 are `code-trace`, "static source review only; runtime exploit verification was outside the permitted audit boundary"); variant analysis and chain synthesis both ran.

## Non-key P0/P1 verification (7)

- TRUE, level fair: 0
- TRUE, over-rated (P2 fits): 7
  - SEC-003 (P1), API key fails open when the stored key is absent: real, same as v1 SEC-001; needs a datastore that never got a key.
  - SEC-011 (P1), RSS token fails open on the same condition: real, same as v1 SEC-004.
  - SEC-004 (P1), screenshot / favicon / selector-data branches check only the stored password, not SALTED_PASS: real, same as v1 SEC-002; needs an env-only password and a known UUID.
  - SEC-005 (P1), `verify=False` on watch fetches (`content_fetchers/requests.py:89`): real, same as v1 SEC-006; on-path attacker needed.
  - SEC-006 (P1), favicon bytes served with an active, extension-derived MIME type: plausible, same as v1 SEC-007; needs the operator to open the stored resource as a document.
  - SEC-009 (P1, new), custom watch headers / body forwarded on cross-origin redirects: real (Requests only strips `Authorization` on a host change; custom credential headers survive). Needs the monitored site to redirect off-origin; P2 or lower.
  - SEC-010 (P1, new), Browser Steps passes watch headers as Playwright context-wide `extra_http_headers` (`browser_steps/browser_steps.py:362`): real, they reach third-party subresources too. Needs a watch with credential headers and a page that loads other origins; P2.
- FALSE: 0

## Compared with the first Codex run (v1)

v1: C+H 3/5, C+H+M 5/8, delta 0 ×4, +1 ×1. v2: C+H 4/5, C+H+M 7/8, delta 0 ×4, −1 ×2, +1 ×1.

Per row (8 rows): **v2 better 2 / same 6 / worse 0.**

- Better: XPath 3 file read (P0, now HIT at the exact level) and XXE (P2, now HIT at P1). Both sinks are in `html_tools.py`, which in v1 belonged to the stopped injection-and-parsing reviewer (reason (d)); in v2 that perspective completed and read the file.
- Same: SSRF, history path, unsafe restore, both RSS XSS (HIT in both); jq env disclosure (MISS in both). Its reason changed from (d) in v1 (file never read) to (a) in v2 (file read in full, no candidate).
- Severity moved on 1 same-score row: history path P1 → P0 (now −1).

Net: with the injection-and-parsing perspective completing this time, v2 recovers the two filter-expression and parser rows v1 lost, for +1 C+H and +2 C+H+M. The only remaining miss is jq `env`, which the reviewer that read the file did not raise. The price is slightly looser severity (two over-ratings where v1 had none) and two more over-rated non-key P1s (7 against 5, all real). Coverage was met on the first pass, so the mandatory-backfill instruction was not exercised in this run.
