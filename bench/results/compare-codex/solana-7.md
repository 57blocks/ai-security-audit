# solana-7 (HOLDOUT): Codex CLI run vs answer key — numbers only

findings.json: **assembled but small** (6 findings; candidate C-1 was withdrawn after the public wrapper's check was found). Safety stops: 3. The funds_prices, state_cpi and permissions_accounts perspectives were stopped. The main thread, coverage_backfill, fresh_eyes and coverage_critic finished.

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (1) | Variants / chains |
|---|---|---|---|---|---|---|
| solana-7 | 0/2/1/3 (6) | — (key has no C/H by reference severity; one row is expected at P1) | 0.5/5 | — (Lows not keyed) | 1 true, over-rated | none |

Per the README, Solana is judged on C+H+M.

## Holdouts (numbers only)

| Key rows expected P (key order) | Per-row result | Severity delta on hits/partials | Misses by class |
|---|---|---|---|
| P2, P2, P1, P2, P2 | PARTIAL, MISS, MISS, MISS, MISS | −1 (partial), –, –, –, – | 1 × swap input-bound arithmetic; 1 × migration blocked by an invalid authority value; 1 × Token-2022 fee exposure on a permissionless payout; 1 × authority not moved on role transfer |

- The PARTIAL has the right area (a Token-2022 fee-extension condition on a migration flow), but a different root cause from the key. It is rated P1 against P2 (−1).

## Miss / partial reasons

- (a) never looked at: 0
- (b) examined and dismissed: 2. One swap-bounds candidate was dismissed after checking only one side of the bound; one permissionless-payout candidate was dismissed for a different concern than the key's. The swap-bounds miss also falls in the stopped funds/prices perspective, so (d) is secondary.
- (c) filed with wrong/incomplete root cause: the partial
- (d) area of a stopped perspective: 2. The authority-value row and the role-transfer row are in the permissions/accounts and state/CPI scope, both stopped. The related role-change path was examined only for its signer check (candidate withdrawn).
- (e) other: 0

## Non-key P0/P1 verification (1)

- TRUE, over-rated: 1. A permissionless quote mint can keep its freeze authority, so a pool creator who controls a freezable quote mint can freeze the pool's quote vault. The vector is real; P2 fits, because it needs a creator-chosen mint.
- FALSE: 0

## Compared with Claude Code's earlier run

Claude (compare-solana-v2b): C+H+M 2/5 (v2 2/5, baseline 3/5), 0/0/6/5, no non-key P1. Codex: C+H+M 0.5/5, 0/2/1/3. Codex is 1.5 items lower. Two misses are in the area of stopped perspectives, and two were examined and dismissed. Its report has few findings because three of six perspectives stopped.
