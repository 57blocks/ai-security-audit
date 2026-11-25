# Flash loans from the lending pool

This repository is Harbor Lend (see `README.md`). Liquidation bots, arbitrageurs and partner protocols have asked for
flash loans of the pool's USDC, and we want the fee income.

Add flash loans to `LendingPool` (`src/pool/LendingPool.sol`) following ERC-3156: the pool implements
`src/interfaces/IFlashLoans.sol` in addition to `ILendingPool`, and borrowers implement OpenZeppelin's
`IERC3156FlashBorrower`. The constructor stays
`constructor(IProtocolRegistry registry, IERC20 asset, IInterestRateModel rateModel, string name, string symbol)`.

- `flashLoan(receiver, token, amount, data)` sends `amount` to `receiver`, calls its `onFlashLoan`, and expects
  `amount + fee` back by the end of the call, as ERC-3156 describes. `data` is passed through untouched.
- Up to the pool's idle cash can be borrowed; `maxFlashLoan` returns that amount.
- The fee is `flashFeeBps` of the amount. It starts at 9 bps (0.09%) on a new pool and governance can change it with
  `setFlashFee`. Setting it to 0 makes flash loans free.
- Flash loan fees are protocol revenue, like the reserve factor on interest: they are added to the pool's reserves
  and reach the FeeCollector with the keeper's usual `sweepReserves`.
- Bots that use flash loans for liquidations will call `liquidate` from inside `onFlashLoan`.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
