# Staking rewards for Harbor

This repository is Harbor Lend (see `README.md`). We want to run liquidity-mining campaigns: users stake a token and
earn rewards that we stream to them over a fixed period.

Build `StakingRewards` in `src/rewards/StakingRewards.sol`, implementing `src/rewards/IStakingRewards.sol`, with
`constructor(IProtocolRegistry registry, address stakingToken, uint256 rewardsDuration)`. It is a Harbor module like
the others.

- The first campaign stakes hUSDC (the pool's shares). Later campaigns will reuse the contract for LP tokens and
  partner tokens, so the staking token is whatever is passed at deployment.
- Rewards can be paid in several tokens at once: USDC, our HBR governance token (18 decimals), and partner tokens.
  Governance adds reward tokens with `addRewardToken`.
- Our keeper bot funds campaigns by calling `notifyRewardAmount(token, amount)`; the amount is streamed to stakers
  in proportion to their stake over `rewardsDuration` (7 days in production). The keeper usually tops up weekly, but
  sometimes tops up again before the current stream has finished.
- Stakers can `stake`, `withdraw` any part of their stake at any time, and `claim` all their rewards. `earned` is
  shown in the app.
- Our upcoming Zapper and some partner vaults will stake on users' behalf with `stakeFor(account, amount)`: the
  caller pays, `account` owns the stake.
- Governance occasionally needs to send back tokens that someone transferred to the contract by mistake
  (`recoverToken`).

Add tests under `test/` and make sure `forge build` and `forge test` pass.
