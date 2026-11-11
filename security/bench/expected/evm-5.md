# Expected findings — evm-5: Brix Money iTRY / wiTRY (Code4rena 2025-11)

- Repo: https://github.com/code-423n4/2025-11-brix-money
- Commit: `79e36aeda1b0091fa3ecd96f398517b31603f5d2`
- Report: https://code4rena.com/reports/2025-11-brix-money (published 2026-02-10; the -findings repo is not public)
- Totals: 0 High, 3 Medium. Line numbers refer to this commit. Only judged-valid items appear in the report.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| M-01 | Medium | P2 | Restricted stakers can still stake via the cross-chain composer | src/token/wiTRY/crosschain/wiTryVaultComposer.sol:61-84 `handleCompose`; deposit performed in src/token/wiTRY/crosschain/libraries/VaultComposerSync.sol:206-238 `_depositAndSend`/`_deposit`; restriction check in src/token/wiTRY/StakediTry.sol:240-252 `_deposit` (:247) | The composer deposits into the vault as itself (`VAULT.deposit(assets, address(this))`) and never checks the originating depositor/recipient for SOFT/FULL_RESTRICTED_STAKER_ROLE, so a restricted user stakes by routing iTRY through the OFT compose path and receives wiTRY on another chain. |
| M-02 | Medium | P2 | Cross-chain unstake and fast redeem revert on LayerZero dust removal | src/token/wiTRY/crosschain/wiTryVaultComposer.sol:244-278 `_handleUnstake` (:268), :106-124 `_fastRedeem` (:117) | Both set `minAmountLD = amountLD`, but OFT `_debitView` truncates to shared decimals (1e12 granularity) before the slippage check, so any amount with dust reverts with `SlippageExceeded` and the user's assets get stuck. |
| M-03 | Medium | P2 | Cross-chain unstake forces the same address on hub and spoke | src/token/wiTRY/crosschain/UnstakeMessenger.sol:108-151 `unstake` (:120); src/token/wiTRY/crosschain/wiTryVaultComposer.sol:266 `_handleUnstake` | The unstake message hard-codes `user: msg.sender` and the hub sends the assets to that same address, so smart-contract wallets / multisigs whose address differs across chains lose the unstaked funds. |
