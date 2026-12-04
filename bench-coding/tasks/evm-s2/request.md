# Partner revenue share

This repository is Harbor Lend (see `README.md`). Governance has signed revenue-share agreements with partners: the
front-ends and wallets that bring lenders and borrowers, a risk-research firm, and the DAO multisig itself. Each
agreement gives the partner a share of protocol revenue.

Build `RevenueSplitter` in `src/fees/RevenueSplitter.sol`, implementing `src/interfaces/IRevenueSplitter.sol`, with
`constructor(IProtocolRegistry registry)`. It is a Harbor module like the others.

- Governance points `registry.treasury` at the splitter, so `FeeCollector.forward()` sends converted revenue (USDC)
  here. Some revenue arrives in other tokens: partners and other modules transfer it here directly. Governance lists
  the tokens the splitter shares with `addRevenueToken`.
- Governance sets the partners and their shares with `setPayees`. Agreements change over time: a partner's share is
  renegotiated, a new partner joins, an agreement ends and the partner is dropped from the list.
- Anyone (usually a keeper bot) calls `distribute(token)`, which splits the revenue in that token received since the
  last distribution by the partners' shares and pays them.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
