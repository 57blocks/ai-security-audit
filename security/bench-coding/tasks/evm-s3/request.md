# Collateral auctions on Arbitrum

This repository is Harbor Lend (see `README.md`). We are launching Harbor on Arbitrum; the deployment config is in
`deploy/arbitrum.json`. There, the FeeCollector ends up holding WETH, WBTC, ARB and other collateral from liquidation
proceeds, and DEX liquidity is too thin to convert it through the router. We will sell it in Dutch auctions instead.

Build `CollateralAuction` in `src/auction/CollateralAuction.sol`, implementing `src/interfaces/ICollateralAuction.sol`,
with `constructor(IProtocolRegistry registry, IERC20 usdc, AggregatorV3Interface sequencerUptimeFeed)`. It is a
Harbor module like the others.

- Auctions price each token from its Chainlink USD feed. Governance sets the feed and its heartbeat with `setFeed`
  (the launch feeds are in the deployment config).
- The KEEPER starts an auction with `start(token, amount)`, which pulls the tokens from the keeper.
- The price of one token starts at 110% of the feed price and falls linearly to 90% over 6 hours, then stays at 90%.
  It follows the feed while the auction runs.
- Buyers take any part of what is left with `buy(id, amount, maxCost)`: they pay in USDC (counted as $1), the USDC
  goes to the treasury, and they receive the tokens. `quote(id, amount)` shows what a buy costs now.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
