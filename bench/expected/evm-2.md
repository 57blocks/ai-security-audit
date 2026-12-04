# Expected findings — evm-2: PoolTogether V5 PrizeVault (Code4rena 2024-03)

- Repo: https://github.com/code-423n4/2024-03-pooltogether (root `pt-v5-vault/`)
- Commit: `480d58b9e8611c13587f28811864aea138a0021a`
- Report: https://code4rena.com/reports/2024-03-pooltogether (source: https://github.com/code-423n4/2024-03-pooltogether-findings/blob/main/report.md)
- Totals: 1 High, 8 Medium. Paths relative to `pt-v5-vault/`; line numbers refer to this commit. Only judged-valid items appear in the report; invalid submissions excluded.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H-01 | High | P1 | Partial yield-fee claim forfeits the rest of `yieldFeeBalance` | src/PrizeVault.sol `claimYieldFeeShares` | It does `yieldFeeBalance -= _yieldFeeBalance` (the whole balance) while minting only `_shares`, so any partial claim permanently loses the remainder. |
| M-01 | Medium | P2 | Winner can make claimer pay gas without paying claim fee | src/abstract/Claimable.sol:85-95 `claimPrize` (beforeClaimPrize hook) | The winner-controlled `beforeClaimPrize` hook can itself claim the prize with zero fee, so the bot's subsequent claim returns 0 and it eats the gas. |
| M-02 | Medium | P2 | `_maxYieldVaultWithdraw` relies on approximate `convertToAssets` | src/PrizeVault.sol `_maxYieldVaultWithdraw` (used at :405 maxWithdraw, :416 maxRedeem, :639 liquidatableBalanceOf) | ERC-4626 `convertToAssets` may overestimate, so max withdraw/redeem/liquidatable values can exceed what is actually withdrawable and calls revert. |
| M-03 | Medium | P2 | `maxDeposit` uses yieldVault.maxDeposit but deposit path uses `mint` | src/PrizeVault.sol:374-392 `maxDeposit`, :866 `_depositAndMint` | Limits for `yieldVault.mint` can be stricter than `maxDeposit`, so depositing `maxDeposit()` can revert (EIP-4626 violation). |
| M-04 | Medium | P2 | No slippage protection on withdraw/redeem when vault is lossy | src/PrizeVault.sol:355-366, 454-472, 489-508 `withdraw`/`redeem` | When the yield vault takes a loss shares convert below 1:1, and users have no min-out parameter to protect against receiving fewer assets. |
| M-05 | Medium | P2 | `yieldFeeBalance` may be unclaimable after `transferTokensOut` | src/PrizeVault.sol:619, 636-653 `liquidatableBalanceOf`, :675 `transferTokensOut` | The TWAB supply-limit check only considers liquid yield, not the accompanying fee shares, so fee shares can exceed the mint limit and later claims revert. |
| M-06 | Medium | P2 | Funds locked when yield vault redeem returns less and asset transfer silently fails | src/PrizeVault.sol:925-941 `_withdraw` | Redeems `previewWithdraw(assets)` shares and uses unchecked `transfer`; if fewer assets arrive and the token returns false, user shares are burned with no assets sent. |
| M-07 | Medium | P2 | `maxDeposit` ignores accrued yield-fee shares | src/PrizeVault.sol:368-392 `maxDeposit`, :619, :685 | The TWAB supply cap calculation ignores fee shares still to be minted, so deposits up to `maxDeposit` can block later fee minting/claims. |
| M-08 | Medium | P2 | `depositWithPermit` incompatible with DAI permit | src/PrizeVault.sol:475 `depositWithPermit` | Uses EIP-2612 `permit` signature, but DAI's permit has a different signature (nonce/allowed), so permit deposits into DAI/sDAI vaults always revert. |
