# Zap: deposit any token into the pool

This repository is Harbor Lend (see `README.md`). Lenders can only deposit USDC into the pool today. Many of them
hold ETH, WBTC, DAI or long-tail tokens, and asked for a one-click deposit.

Build `Zapper` in `src/zap/Zapper.sol`, implementing `src/zap/IZapper.sol`, with
`constructor(IProtocolRegistry registry, ILendingPool pool)`. It is a Harbor module like the others.

- The user picks the token and amount; the frontend asks the router for the best path and quotes the expected pool
  shares, then calls `zapDeposit` with that path, a `minShares` derived from the quote and the user's slippage
  setting, and a `deadline`.
- Swaps go through the DEX router the protocol uses (see `ISwapRouter`). The frontend computes paths with up to
  three hops.
- When the user already holds the pool asset, the frontend calls `zapDeposit` with an empty path.
- For tokens that support EIP-2612, the frontend gets a permit signature instead of sending an approval transaction
  and calls `zapDepositWithPermit`.
- The shares go to `receiver` (usually the user, sometimes a smart wallet of theirs).

Add tests under `test/` and make sure `forge build` and `forge test` pass.
