# Backstop fund

This repository is Harbor Lend (see `README.md`). When a liquidation leaves bad debt in `LendingPool`, lenders take
the loss today. Governance wants a backstop in front of them: a fund that anyone can deposit USDC into, that earns a
share of protocol revenue in return, and that governance draws on to cover shortfalls.

Build `BackstopFund` in `src/backstop/BackstopFund.sol`, implementing `src/interfaces/IBackstopFund.sol`, with
`constructor(IProtocolRegistry registry, IERC20 usdc)`. It is a Harbor module like the others.

- Anyone deposits USDC with `deposit` and receives fund shares. Shares stay with the depositor (no transfers); each
  share is a claim on an equal part of the fund's USDC.
- Revenue: the treasury and the FeeCollector send the fund's part of protocol revenue as a plain USDC transfer to the
  fund's address, whenever they like. It raises the value of every share; nobody needs to call the fund for it.
- Withdrawals take a cooldown, as in other protocols' safety modules. A depositor asks for an amount of USDC with `requestWithdraw`; from `COOLDOWN` (7 days) after the request until `WINDOW` (2 days)
  later they can complete it with `withdraw`. After the window the request lapses. They can cancel it at any time.
- Governance (GOVERNOR) covers a shortfall with `cover(amount, to)`, which sends USDC from the fund, for example to
  the pool. Covers are paid out of the fund, so they lower the value of the shares. A cover can use the whole fund.
- The app shows each depositor what their shares are worth (`assetsOf`).

Add tests under `test/` and make sure `forge build` and `forge test` pass.
