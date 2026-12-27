# Protocol type: NFT (minting / marketplaces / NFTfi)

> Back to [SKILL.md](../SKILL.md). This page is compiled by 57blocks from public incidents and the general checklist; for EVM implementation details see `sec-web3-evm`. Incidents are from public reporting.

## Key invariants
- `totalMinted <= MAX_SUPPLY`; per-phase/per-address mint caps hold even under callback reentrancy.
- Sale proceeds and refunds can be fully withdrawn; there is no path that locks funds permanently.
- Marketplace listings/offers fill only within the signer's intent: price, currency, validity period, nonce, `orderHash` dedup.
- NFT lending/fractionalization: the valuation of collateral NFTs does not depend on a floor price that can be manipulated in a single transaction.
- The random reveal is unpredictable before minting ends and cannot be selectively rolled back.

## Main attack patterns
1. **`_safeMint` / `safeTransferFrom` callback reentrancy**: reenter before counters are updated to exceed caps or claim twice (EVM-04).
2. **On-chain pseudo-randomness**: `block.timestamp`/`prevrandao` determines rarity, or the minter reverts when unhappy with the result (EVM-26).
3. **Marketplace signature issues**: listings with no expiry/no cancellation, signatures missing chainId or contract address, old listings filled after the price rises (W3-28~31).
4. **Sale/refund logic locking funds**: wrong refund counters or withdrawal conditions leave contract funds permanently unwithdrawable.
5. **Royalty/fee calculation**: derived from `msg.value` instead of the order price, or `msg.value` reused in batch purchases (EVM-31).
6. **Callback reentrancy and price manipulation in NFT lending**: reentry via `onERC721Received` around liquidations/borrows.
7. **Approvals and references that cannot be undone or are not checked**: a per-token approval that can only be overwritten (no revoke, the setter always stores `Some(operator)`) leaves a stale operator; listings, offers and pledges that store an external contract address and token id without checking that the contract is an accepted collection and the id exists accept fakes.
8. **`transferFrom` to a contract that cannot receive NFTs** locks them permanently; `approve`/`setApprovalForAll` phishing (frontend level).

## Real incidents (examples)
- **HypeBears and others (2022)**: reentrancy in the `_safeMint` callback bypassed the per-address mint cap.
- **Akutars (2022)**: flaws in the Dutch auction refund and withdrawal logic permanently locked about 34,000 ETH in the contract.
- **OpenSea old listings (2022)**: during a migration, historical listings on the old contract remained valid and were filled at old low prices.
- **Omni Protocol (2022)**: NFT lending reentered in the `onERC721Received` callback, bypassing liquidation/borrow checks.
- **Meebits (2021)**: rarity could be predicted on-chain and selected by reverting and retrying.

## Audit first
1. Ordering of state updates around every `_safeMint`/`safeTransfer*` call. 2. Randomness source (VRF). 3. Order signature structure and cancellation mechanism. 4. Whether withdrawal paths are reachable in every branch. 5. Use of `msg.value` in batch functions.
