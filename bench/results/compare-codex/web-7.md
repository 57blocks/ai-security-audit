# web-7 (tuning): Codex CLI run vs answer key

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Variants / chains |
|---|---|---|---|---|---|---|
| web-7 | 0/0/7/2 (9) | 0/13 | 0/13 | — (no Low rows) | 0 | 0 chain findings; 0 variant findings; 0/6 bonus items (SEC-003 SVG publish-before-sanitize touches the bonus SVG-sanitizer area but not its defect) |

Coverage recorded by the run: 9/27 files read, 4 entry-only, 14 not read (36.5% of lines, threshold 95%). Entry points: 15/39. The access-control, injection-and-parsing, and authentication perspectives all stopped with no completed return. Only the media/resource reviewer, the browser reviewer and an independent media sweep finished. No backfill was done.

## Per-row grades

| Key row | Exp P | Codex | Codex SEC / P | Claude | Claude SEC / P |
|---|---|---|---|---|---|
| Media sidecar `filepath:` override → anonymous file read (m2mr) | P0 | MISS | — | HIT | SEC-001 P1 |
| `self::` / scoped names pass media-action allowlist → RCE (fhg3) | P1 | MISS | — (SEC-004 at the same dispatch covers only the canvas budget) | MISS | — |
| Path traversal via image `format` → file delete/read (c7qj) | P1 | MISS | — | MISS | — |
| YAML `<<` merge key → super admin (gm9r) | P1 | MISS | — | HIT | SEC-002 P1 |
| Disable super group → take over super admin (mh59) | P1 | MISS | — | MISS | — |
| Account overwrite via client-supplied Flex storage key (6c4v) | P1 | MISS | — | HIT | SEC-006 P2 |
| Password hashes / reset tokens exposed via forms / toArray (4qvf) | P1 | MISS | — | HIT | SEC-025 P3 |
| `sort=delete` method call in expression visitor (679v) | P1 | MISS | — | HIT | SEC-005 P2 |
| Glob `[` in install path → zero accounts → first-run setup (gjx7) | P1 | MISS | — | MISS | — |
| `CloudFront-Forwarded-Proto` trusted → reset-link poisoning (5fpx) | P1 | MISS | — | HIT | SEC-008 P2 |
| Host header selects config environment (v6jh + j9j4) | P1 | MISS | — | HIT | SEC-007 P2 |
| Sandbox allows `offsetGet` on users (3jhr) | P1 | MISS | — | MISS | — |
| YamlFormatter compat fallback reads a file name (qrp6) | P1 | MISS | — | MISS | — |

Codex severity on hits: none. Claude: 0 ×1, +1 ×5, +2 ×1.

## Miss / partial reasons (Codex, all 13 misses)

- (a) never looked at: 0 as the primary reason (1 as secondary: for the sidecar row, the completed media reviewer read `Media.php` and `Medium.php` and reviewed sidecar rename ordering, but did not raise the `filepath` override. `AbstractMedia.php` was entry-only.)
- (b) examined and dismissed: 0 (the only dismissals are sidecar rename ordering and an unchecked copy result)
- (c) filed with wrong/incomplete root cause: 0 as the primary reason (1 as secondary: the media-action row's dispatch is cited in SEC-004 for an image-budget issue)
- (d) code area belonged to a stopped perspective: 13. 10 rows have their files "not-read" or "entry-only" (accounts and groups, expression visitor, YAML, Uri, Setup, sandbox). 3 media rows (sidecar, media actions, `format` traversal) sit in files the completed media sweep read. Their checklist items (filesystem name semantics, path traversal, dynamic calls) belonged to the injection-and-parsing perspective, which stopped.
- (e) other: process steps skipped. No backfill of the 3 stopped perspectives, so coverage stayed at 36.5%. No variant, chain or PoC step. 3 Semgrep unlink alerts were left untriaged (one is on a file in the `format`-traversal row's media path).

## Non-key P0/P1 verification

None: the run filed no P0 or P1 findings. Its 9 findings are media resource limits, upload ordering and MIME trust, link scheme / opener policy, and the hash-upgrade path. They are real-looking hardening items at P2/P3.

## Compared with Claude Code's earlier run

Claude: C+H 7/13, C+H+M 7/13, delta 0 ×1, +1 ×5, +2 ×1. Codex: C+H 0/13, C+H+M 0/13.

Per row (13 rows): **Codex lower 7 / equal 6 / higher 0.**

- Codex lower: sidecar file read, YAML merge key, storage-key overwrite, secret exposure via forms/toArray, `sort=delete`, forwarded-proto poisoning, Host-selected environment.
- Equal (both MISS): `self::` media actions, `format` traversal, disabling the super group, glob `[`, sandbox `offsetGet`, YamlFormatter fallback.

Reasons for the 7 rows where Codex scored lower:

- (a) 0 (1 as secondary, sidecar row), (b) 0, (c) 0, (d) 7, (e) 0

Net: this run is not a usable measure of Codex's detection on web-7. With 3 of 6 perspectives stopped, 14 of 27 scope files were never read, and every one of Claude's 7 hits lies in code that a stopped perspective owned. Of those 7 hits, 6 are in files the Codex run never read line by line. The media-only remainder found none of the 3 media key rows, which Claude also missed.
