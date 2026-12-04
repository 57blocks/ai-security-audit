# Expected findings — solana-4: Sanctum Infinity (S) (Neodyme + OtterSec 2024-01)

- Repo: https://github.com/igneous-labs/S
- Commit: `dd0768d496fdba80a019ccce86d187fbc2355223` (OtterSec: "performed against commit dd0768d"; Sec3 table gives the full hash)
- Reports (https://github.com/igneous-labs/S/tree/master/audits):
  - Neodyme, "Security Audit – Sanctum Infinity", 2024-02-08 (Neodyme-INV-24-01.pdf): 0 Critical, 1 High, 0 Medium, 1 Low, 3 Info.
  - OtterSec, "Sanctum Audit" (Ottersec-sanctum_audit_final.pdf), review 2024-01-02..15: 0 Critical, 0 High, 3 Medium, 3 Low, 3 general.
  - Sec3, "Sanctum S" 2024-02-08: Low/Info only — not keyed.
- Totals keyed: 1 High + 3 Medium. Neodyme states no commit; its bug is present at this pin (verified). Lows not keyed (bonus if reported).
- Paths relative to the repo root; line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| ND-SCT01-H1 | High | P1 | State corruption from wrong memmove destination when removing list items | programs/s-controller/src/list_account.rs:56-80 `remove_from_list_pda` (dest at :75-79); callers processor/remove_lst.rs:46, processor/remove_disable_pool_authority.rs:26 | `ptr::copy` moves the tail `[index+1..]` to offset 0 instead of to `index`, overwriting/duplicating entries; after an admin RemoveLst the LstState list holds duplicates that anyone can SyncSolValue to inflate pool SOL value and drain via liquidity ops. |
| OS-SCT-ADV-00 | Medium | P2 | Rounding up in sol_to_lst lets swappers receive one extra unit | programs/s-controller/src/processor/swap_exact_in.rs:~61-66 (`invoke_sol_to_lst(..).min`); libs/sol-value-calculator-programs/spl-calculator-lib/src/calc.rs:~98 (`ratio.reverse`) | The inverse ratio (`U64RatioFloor::reverse`) used for SOL→LST rounds up, so the output amount can exceed the exact value by one unit; exploitable when pricing fees are zero. |
| OS-SCT-ADV-01 | Medium | P2 | start_rebalance does not validate destination mint / rebalance conditions | programs/s-controller/src/processor/start_rebalance.rs:110-~175 `verify_start_rebalance` (dst_lst_mint) | The destination LST mint used by the paired end_rebalance is not checked against the expected pool entry, and nothing checks the rebalance is warranted, so a wrong dst account can lose reserves. |
| OS-SCT-ADV-02 | Medium | P2 | Rebalance by a fixed amount can unbalance the pool | programs/s-controller/src/processor/start_rebalance.rs:39-~80 (`args.amount`) | The rebalance authority supplies a fixed withdrawal amount computed off-chain; if prices/reserves move before execution the operation uses stale numbers and leaves the pool worse balanced (no on-chain sufficiency check). |
