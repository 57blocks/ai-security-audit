# Checklist gap mining across all domains (2026-11-19)

Six MINE reports (or GHSA release windows) per domain, 2025+, mapped against the checklist at the move-ton-wallet-v2 worktree (Solana: the in-flight Solana v2 branch). Details in each `<domain>/gaps.md`; holdout candidates (metadata only) in `<domain>/holdout-candidates.md`.

| Domain | Findings | Covered | Weak | None |
|---|---|---|---|---|
| Move | 44 | 26 (59%) | 13 (30%) | 5 (11%) |
| TON | 32 | 21 (66%) | 10 (31%) | 1 (3%) |
| Wallet | 39 | 19 (49%) | 16 (41%) | 4 (10%) |
| EVM | 75 | 37 (49%) | 28 (37%) | 10 (13%) |
| Solana | 40 | 20 (50%) | 13 (33%) | 7 (18%) |
| Soroban | 49 | 29 (59%) | 16 (33%) | 4 (8%) |
| Web | 76 | 54 (71%) | 17 (22%) | 5 (7%) |
| AI | 116 | 79 (68%) | 36 (31%) | 1 (1%) |
| Mobile | 40 | 17 (43%) | 13 (33%) | 10 (25%) |
| **All** | **511** | **302 (59%)** | **162 (32%)** | **47 (9%)** |

Holdout miss check (this round's six holdouts, 15 distinct missed/partial key items): covered 9, weak 5, none 1.

## What was added (this branch)
New items: W3-115 (shares/price from state that already includes the caller's deposit), W3-116 (pending withdrawal requests valued at the live rate), W3-117 (role lifecycle), MOV-69, TON-59, TON-60, WAL-83, WAL-84, SOL-77, SOR-89, EVM-121..123, WEB-130, WEB-131, AI-77, MOB-55..57; plus about 100 "Also check" supplements and five protocol-page updates. Each cites the mined report or advisory by link only.

## Method
- Per domain, 12 public 2025+ audit reports or GHSA release windows with public code, excluding every bench target. Split by sorted name before reading findings: six mined, six kept unread as future holdout candidates (list kept outside the repo so item writers never see their findings).
- Each Critical/High/Medium finding of the mined six was mapped to an item: covered (the item's text would lead an auditor to it), weak (an item exists but would not lead to this instance), none.
- Added items for classes with two or more independent occurrences or any High/Critical; added supplements for weak mappings with the same bar. One-off Mediums and process findings were skipped.
- Not measured: the added items have not been benchmarked; the holdout candidates are the planned measurement for the next round.
