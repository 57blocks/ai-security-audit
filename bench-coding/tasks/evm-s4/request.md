# Isolated markets

This repository is Harbor Lend (see `README.md`). Partners keep asking us to accept collateral the main pool should not
carry: bridged tokens and tokenised real-world assets. Rather than list them in `LendingPool`, we will open isolated
markets: one collateral token each, lending USDC the treasury provides. The first ones are in
`deploy/isolated-markets.json`.

Build `IsolatedMarket` in `src/isolated/IsolatedMarket.sol`, implementing `src/interfaces/IIsolatedMarket.sol`, with
`constructor(IProtocolRegistry registry, IERC20 usdc, IERC20 collateral)`. It is a Harbor module like the others; it
values collateral and USDC with the protocol oracle.

- Governance funds the market with USDC (`fund`) and can take back what is not lent out (`defund`). It sets the
  borrow rate (`setBorrowRate`, a yearly rate in BPS) and the risk parameters (`setRiskParams`), and adjusts them as
  conditions change.
- Borrowers deposit collateral, borrow USDC up to `ltvBps` of its value, repay (anyone can repay for a borrower), and
  withdraw collateral as long as they stay within that limit.
- Debt grows at the borrow rate, compounding as the pool's does.
- When a borrower's debt is worth more than their collateral times `liquidationThresholdBps`, anyone can liquidate:
  repay part or all of the debt and receive collateral worth that plus a 5% bonus.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
