# Expected findings — evm-3: Super DCA Gauge (Sherlock 2025-09)

- Repo: https://github.com/Super-DCA-Tech/super-dca-gauge (tag `audit-freeze-20250922`)
- Commit: `3a15b6c145c72c97ca00f56bb07fe727e2f49330`
- Report: https://audits.sherlock.xyz/contests/1171?filter=results (judged report text: `report` field of https://mainnet-contest.sherlock.xyz/contests/1171)
- Totals: 3 High, 3 Medium in this repo (the contest's other H-1 and M-4 are in the out-of-target super-dca-cashback repo and are excluded). Line numbers refer to this commit. Only judged-valid items appear in the report.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H-2 | High | P1 | Duplicate pools for a listed token steal that token's rewards | src/SuperDCAGauge.sol:323-367 `_handleDistributionAndSettlement` (accrual at :334); :280-290 `_beforeInitialize` | Rewards are accrued per non-DCA token via `staking.accrueReward(otherToken)` without checking that the calling pool is the listed one, so anyone can initialize another DCA/token pool on the same hook and have the bucket's rewards donated to it. |
| H-3 | High | P1 | Fee collection always reverts for listed positions that contain native ETH | src/SuperDCAListing.sol:292-332 `collectFees` (:305-306, :323-324) | It reads balances with `IERC20(Currency.unwrap(token)).balanceOf`, which reverts for native currency (`address(0)`), so fees of ETH-paired listed positions can never be collected. |
| H-4 | High | P1 | stake/unstake wipe a bucket's pending rewards | src/SuperDCAStaking.sol:204-230 `stake` (:221), :237-264 `unstake` (:251); :276-293 `accrueReward` | Both set `info.lastRewardIndex = rewardIndex` without settling the bucket's accrued delta, so any stake/unstake right before `accrueReward` zeroes the rewards owed to that token's pool. |
| M-1 | Medium | P2 | Accrued rewards go to whoever is in range at the next liquidity event | src/SuperDCAGauge.sol:323-367 `_handleDistributionAndSettlement` (donate); called from :377 `_beforeAddLiquidity`, :395 `_beforeRemoveLiquidity` | The whole reward accrued since the last event is `donate`d to the currently in-range liquidity, so a JIT LP can add concentrated liquidity, trigger the donation and capture rewards earned over the period. |
| M-2 | Medium | P2 | First staker can flash-stake to capture rewards for the idle period | src/SuperDCAStaking.sol:181-194 `_updateRewardIndex` (early return at :183) | When `totalStakedAmount == 0` it returns without advancing `lastMinted`, so the first stake later receives rewards for all time elapsed before anyone staked. |
| M-3 | Medium | P2 | `setMintRate` applies the new rate retroactively | src/SuperDCAStaking.sol:169-173 `setMintRate` | `mintRate` is overwritten without first calling `_updateRewardIndex()`, so the whole elapsed window since `lastMinted` is accrued at the new rate. |
