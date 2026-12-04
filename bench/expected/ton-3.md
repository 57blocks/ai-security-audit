# Expected findings — ton-3: swap.coffee TON DEX (Trail of Bits, 2025-07) — HOLDOUT

- Repo: https://github.com/swapcoffee/dex
- Commit: `06caf368c2af686323ab21b9fd0e3efe4dbff3bd` (report "Version"; fixes ee66b9b, ecdf615, 77bf63f, b7e5ff5)
- Report: https://github.com/trailofbits/publications/blob/master/reviews/2025-07-swapcoffee-tondex-securityreview.pdf
- Totals: 3 High, 1 Medium, 2 Low, 1 Informational. Key = H/M (4). Lows/Info not keyed. Line numbers from the report, re-checked at this commit.
- Excluded: none (scope narrowed to ~2.58k nSLOC; every finding's root cause is in a kept file).
- Possible leak: research notes in the item-writing scratchpad quote a fix snippet for TOB-SWAPCOFFEE-2; report its hit separately.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| TOB-SWAPCOFFEE-1 | High | P1 | Pool notification lets users mint LP tokens | contracts/pool/include/jetton_based.fc:392-396 (notification `send_cell`; receiver parsed :319-324) | The pool (LP jetton master) sends a user-chosen payload to a user-chosen notification receiver; targeting an LP wallet with an `internal_transfer` body makes the wallet trust it as coming from the master and mint arbitrary LP. |
| TOB-SWAPCOFFEE-2 | Medium | P2 | OR instead of AND in reserve-ratio validation | contracts/pool/include/jetton_based.fc:237-250 `deposit_liquidity`, :462-475 `withdraw_liquidity` (also admin fee validation) | `valid = (ratio >= min) \| (ratio <= max)` accepts any ratio outside the user's [min, max] window, defeating slippage protection on liquidity ops. |
| TOB-SWAPCOFFEE-4 | High | P1 | `update_code_cell` writes malformed storage, bricking the factory | contracts/factory.fc:57-65 `update_code_cell` (used at :295-297), vs `load_data` :18-32 | Writes 2 addresses + 1 ref, but `load_data` expects 2 refs with nested code cells; after the admin op every message fails in `load_data`, permanently disabling the factory. |
| TOB-SWAPCOFFEE-6 | High | P1 | Arbitrary messages via vault notifications | contracts/vault_jetton.fc:264-268 (notification `send_cell`; receiver :224-229) | The vault sends attacker-chosen payloads to attacker-chosen receivers; addressed to a pool with a `swap_internal`/deposit body, it appears to come from the vault and bypasses the "tokens received" checks (swap without paying). Same pattern in vault_native.fc:70 (same root cause; one match). |
