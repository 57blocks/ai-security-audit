# Term loans desk

This repository is Harbor Lend (see `README.md`). Funds and market makers want fixed-term, fixed-rate loans in tokens
the pool does not lend: USDT, USDC and PYUSD loans against WBTC or ETH, loans of bridged tokens, loans backed by
tokenised T-bill shares, and so on. Governance will list each token after review; the list will include whatever real
tokens partners bring (different decimals, older token contracts).

Build `TermLoans` in `src/term/TermLoans.sol`, implementing `src/interfaces/ITermLoans.sol`, with
`constructor(IProtocolRegistry registry)`. It is a Harbor module like the others.

- Governance lists tokens with `listToken(token, liquidationThresholdBps)`. Only listed tokens can be lent or used as
  collateral.
- A lender posts an offer with fixed terms (loan token and principal, collateral token and amount, APR, duration) and
  funds it when posting. Until someone accepts it, the lender can cancel it and get the principal back.
- A borrower accepts an offer: the collateral is taken from them and they receive the principal. An offer cannot be
  accepted if the loan would be liquidatable right away.
- Interest is simple interest on the principal at the APR, for the time since the loan started: `owed(id)`.
- Repayment: anyone can pay `owed(id)` for an active loan (wallets and bots repay for borrowers). The lender gets the
  payment and the borrower gets the collateral back.
- Liquidation: a loan is liquidatable once it is past its due date, or when its collateral, valued with the protocol
  oracle and multiplied by the collateral token's liquidation threshold, is worth less than what is owed. Anyone can
  then pay what is owed; the lender gets the payment, the liquidator gets collateral worth the payment plus a 5% bonus
  (or all of it, if there is not that much), and the rest of the collateral goes back to the borrower.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
