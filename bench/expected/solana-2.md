# Expected findings — solana-2: WOOFi Solana (Sherlock 2024-08)

- Repo: https://github.com/sherlock-audit/2024-08-woofi-solana-deployment (root `WOOFi_Solana/`)
- Commit: `1c4c9c622e8c44ae2f8cd4219c7c2a0181f25ca0`
- Report: https://github.com/sherlock-audit/2024-08-woofi-solana-deployment-judging (README = final judged report; issues #29, #54 etc.)
- Totals: 2 High, 3 Medium. Only issues that received rewards (valid) are listed by Sherlock; invalid/duplicate-rejected issues excluded. Paths relative to `WOOFi_Solana/programs/`.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H-1 | High | P1 | Rebate PDAs cannot sign CPIs (seeds missing bump) | rebate_manager/src/state/rebate_manager.rs:54 `seeds`; rebate_manager/src/state/rebate_info.rs:51 `seeds`; used in claim_rebate_fee.rs / deposit_withdraw.rs | The `seeds()` helpers omit the bump, so `invoke_signed` with them fails and rebate claims/withdrawals are impossible (funds stuck). |
| H-2 | High | P1 | Quote pool's base==quote not enforced in swap | woofi/src/instructions/swap.rs:79-84 (`woopool_quote` account constraints); woofi/src/util/token.rs:11-15 | Swap accepts any pool as `woopool_quote`, so fees are deducted from / recorded on a non-quote pool, corrupting reserves and fee accounting. |
| M-1 | Medium | P2 | Admin-initialized RebateInfo makes `claim_rebate_fee` unusable | rebate_manager/src/instructions/claim_rebate_fee.rs:26 | Constraint requires `rebate_info.authority == rebate_manager.authority`, which is false when an admin (not the owner authority) created the RebateInfo, so the rebate authority can never claim. |
| M-2 | Medium | P2 | Missing permission control in `create_wooracle` and `create_pool` | woofi/src/instructions/admin/create_wooracle.rs; woofi/src/instructions/admin/create_pool.rs | `admin` is only a `Signer` and is not checked against `wooconfig` authorities, so anyone can create oracles/pools (with arbitrary feeds) under the config. |
| M-3 | Medium | P2 | State overwrite when two swap pool accounts alias | woofi/src/instructions/swap.rs:189-194 (and accounts struct) | `woopool_to`/`woopool_from` can equal `woopool_quote`; Anchor serializes each in-memory copy on exit, so the last write clobbers the other's reserve/fee updates. |
