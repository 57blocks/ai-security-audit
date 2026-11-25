# Rebate claims

This repository is Harbor Lend (see `README.md`). We are launching fee rebates and a referral programme. Rewards are
computed off-chain each week; the keeper bot then credits them on-chain, and users claim them.

Build `RebateClaims` in `src/rebates/RebateClaims.sol`, implementing `src/rebates/IRebateClaims.sol`, with
`constructor(IProtocolRegistry registry)`. It is a Harbor module like the others.

- The keeper calls `credit(token, accounts, amounts)` once a week per rebate token (USDC, HBR and sometimes partner
  tokens); it brings the tokens with it. There is no list of rebate tokens to maintain: the keeper decides which
  token a campaign pays in, and a new partner token works without a governance step.
- A user can claim their balance with `claim`, to themselves or to another address.
- Most of our users have no ETH on the chain, so the app also offers gasless claims: the user signs a
  `ClaimRequest` (EIP-712, details in the interface) and our relayer submits it with `claimWithSig`, taking
  `relayerFee` out of the claimed amount. Other relayers (aggregators, wallets) can submit requests too.
- The app picks a random nonce for each request, so a user can have several requests in flight. A user can cancel a
  request they no longer want with `cancelNonce`.
- Treasuries and power users often hold their position in a Safe or a cold wallet. Such an account can name a hot
  key with `setClaimSigner`; requests signed by that key count as signed by the account.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
