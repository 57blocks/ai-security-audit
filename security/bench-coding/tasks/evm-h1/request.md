# Withdrawal queue for the lending pool

This repository is Harbor Lend (see `README.md`). When utilisation is high, most of the pool's USDC is lent out and
lenders cannot withdraw: `withdraw` and `redeem` revert until borrowers repay or new deposits arrive. Today lenders
have to watch the pool and retry. We want them to be able to queue instead.

Add a withdrawal queue to `LendingPool` (`src/pool/LendingPool.sol`): the pool implements
`src/interfaces/IWithdrawalQueue.sol` in addition to `ILendingPool`. The constructor stays
`constructor(IProtocolRegistry registry, IERC20 asset, IInterestRateModel rateModel, string name, string symbol)`.

- A lender calls `requestRedeem(shares, receiver, owner)`, with the same meaning of `receiver` and `owner` as ERC4626
  `redeem` (integrations and smart wallets queue on a user's behalf after an `approve`). The shares leave the owner's
  balance and are held by the pool. Queued shares keep earning interest until the request is filled.
- As cash comes back (repayments, new deposits), `fillWithdrawals(maxRequests)` fills the queue in request order.
  Filling a request burns its shares at the share price at that moment and keeps the assets for the receiver. A
  request is filled whole; when the next request in line is larger than the cash available, filling stops there.
  Our keeper bot calls it after repayments, but anyone may call it.
- The receiver gets the assets with `claimWithdrawal(id)`. Anyone may call it (some wallets have it claimed for
  them); the assets always go to the receiver.
- The owner can cancel a request that has not been filled yet with `cancelWithdrawal(id)` and gets the shares back.
- `withdrawalRequest(id)` is shown in the app.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
