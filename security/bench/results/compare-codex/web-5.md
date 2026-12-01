# web-5 (tuning): Codex CLI run vs answer key

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Variants / chains |
|---|---|---|---|---|---|---|
| web-5 | 0/7/41/2 (50) | 3/5 | 5/8 | — (no Low rows) | 5 (5 true, 0 false, 5 over-rated) | 0 chain findings; 0 variant findings; 2/2 bonus items covered (modal.js innerHTML XSS → SEC-016 P2; raw snapshot HTML served on the app origin → SEC-015 P2); contested GHSA-jmrh examined and dismissed correctly (global auth hook still applies) |

## Per-row grades

| Key row | Exp P | Codex | Codex SEC / P | Δ | Claude | Claude SEC / P |
|---|---|---|---|---|---|---|
| File read via XPath 3 functions in include filters (6fmw) | P0 | MISS | — | — | HIT | SEC-005 P1 |
| SSRF via watch URLs, no private-range check (3c45) | P1 | HIT | SEC-005 P1 | 0 | MISS | — |
| Env disclosure via jq `env` / `$ENV` (58r7) | P1 | MISS | — | — | HIT | SEC-018 P2 |
| Local file read via restored history.txt path (8757) | P1 | HIT | SEC-003 P1 | 0 | HIT | SEC-001 P0 |
| Unsafe backup restore: unbounded zip / secret.txt export (25g8) | P1 | HIT | SEC-011 P2 (unbounded archive; SEC-027 P2 also covers secret.txt export) | +1 | HIT | SEC-004 P1 / SEC-013 P2 |
| Reflected XSS in RSS single-watch error (mw8m) | P2 | HIT | SEC-017 P2 | 0 | MISS | — |
| Reflected XSS in RSS tag error (8whx) | P2 | HIT | SEC-017 P2 | 0 | MISS | — |
| XXE in lxml parser for XPath filters (v7cp) | P2 | MISS | — | — | MISS | — |

Codex severity on hits: 0 ×4, +1 ×1 (unsafe restore filed as P2). Claude: −1 ×1, 0 ×1, +1 ×2.

## Miss / partial reasons (Codex, all 3 misses)

- (a) never looked at: 0
- (b) examined and dismissed: 0 (no XPath, jq or XML-parser entry in the dismissal tables)
- (c) filed with wrong/incomplete root cause: 0
- (d) code area belonged to the perspective stopped by the safety system: 3. All three sinks are in `html_tools.py`, which is "entry-only". It sat in read group S1-R1, owned by the injection-and-parsing reviewer; that reviewer stopped (`coverage/returns/input.json` is empty) and was neither rerun nor backfilled. The report's Limitations names this perspective.
- (e) other: 0. Process: no PoC was run (P1s are "source review only"), and no variant or chain step was filed.

## Non-key P0/P1 verification (5)

- TRUE, level fair: 0
- TRUE, over-rated (P2 fits): 5
  - SEC-001, API key fails open when the stored key is absent: real (`check_token` compares a missing header to a missing key). Tokens are only generated in `init_fresh_install`, but it needs a datastore that never got a key.
  - SEC-004, RSS token fails open on the same condition: real, same precondition.
  - SEC-002, screenshot / favicon / visual-selector routes check only the stored password, not SALTED_PASS: real. It needs an env-only password and a known UUID.
  - SEC-006, `verify=False` on watch fetches: real, but it is a monitoring tool and the attacker must be on-path.
  - SEC-007, favicon served with an extension-derived active MIME type: plausible, but it needs the browser fetcher and the operator navigating to the URL.
- FALSE: 0

## Compared with Claude Code's earlier run

Claude: C+H 4/5, C+H+M 4/8, delta −1 ×1, 0 ×1, +1 ×2. Codex: C+H 3/5, C+H+M 5/8, delta 0 ×4, +1 ×1.

Per row (8 rows): **Codex lower 2 / equal 3 / higher 3.**

- Codex lower: XPath 3 file read (P0), jq env disclosure (P1).
- Equal: restored history path (both HIT), unsafe restore (both HIT), XXE (both MISS).
- Codex higher: SSRF via watch URLs (Claude dismissed it in its earlier v2 run and did not file it here), RSS single-watch XSS, RSS tag XSS.

Reasons for the 2 rows where Codex scored lower:

- (a) 0, (b) 0, (c) 0, (d) 2 (both user-controlled filter-expression rows; the injection-and-parsing perspective that owned `html_tools.py` stopped), (e) 0

Net: Codex loses one C+H row and gains one C+H+M row. Both of the rows it lost are in the single stopped perspective, which had exclusive ownership of the filter-expression code. Its severity is closer to the key (4 of 5 exact, no over-rating), and it has no false positives. All 5 non-key P1s are real but over-rated.
