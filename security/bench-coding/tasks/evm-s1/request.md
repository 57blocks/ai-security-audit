# Revenue share for HBR stakers

This repository is Harbor Lend (see `README.md`). Governance has launched the HBR token
(`src/token/HarborToken.sol`) and voted to share protocol revenue with HBR stakers.

Build `RevenueShare` in `src/revenue/RevenueShare.sol`, implementing `src/interfaces/IRevenueShare.sol`, with
`constructor(IProtocolRegistry registry, IERC20 hbr, IERC20 usdc)`. It is a Harbor module like the others.

- HBR holders stake with `stake` and take their HBR back with `unstake`.
- Revenue is paid in USDC. After each fee conversion the KEEPER adds it with `addRevenue(amount)`, which pulls it
  from the keeper. It is not paid out at once: it streams linearly over the next 7 days (`STREAM_DURATION`), together
  with whatever part of earlier revenue has not streamed yet.
- While revenue streams, each staker earns in proportion to their share of the staked HBR. `earned(account)` shows
  what they have earned and not yet claimed; `claim()` pays it.
- All revenue added goes to stakers; none of it goes back to the treasury.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
