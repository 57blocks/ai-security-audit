# Chainlink prices for the lending pool

This repository is Harbor Lend (see `README.md`). Today the pool prices collateral and debt with
`ManualPriceOracle`, which our keeper updates by hand. Before mainnet we need prices from Chainlink.

Build `ChainlinkPriceOracle` in `src/oracle/ChainlinkPriceOracle.sol`, implementing
`src/oracle/IChainlinkPriceOracle.sol` (which extends the existing `IPriceOracle`), with
`constructor(IProtocolRegistry registry, address sequencerUptimeFeed)`. Governance will point the registry at it with
`registry.setOracle`, and the pool will use it for borrow limits and liquidations without any change to the pool.

- Every asset the pool knows (USDC and each collateral token) gets a Chainlink `<TOKEN>/USD` feed. Governance sets
  it with `setFeeds`, together with the feed's heartbeat (the longest time Chainlink may go between updates).
- Some assets also get a backup feed (a second Chainlink feed for the same pair, or a feed from another provider
  behind the same `AggregatorV3Interface`). When the primary feed's latest update is older than its heartbeat, use
  the backup feed instead. The backup has its own heartbeat.
- We deploy the same contracts on Ethereum, Arbitrum and Base. On Arbitrum and Base the constructor gets Chainlink's
  L2 sequencer uptime feed; on Ethereum it gets `address(0)`.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
