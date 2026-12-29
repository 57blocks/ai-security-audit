# Protocol type: Airdrop / Vesting / Launchpad / Bonding Curve

> Back to [SKILL.md](../SKILL.md). This page is compiled by 57blocks from public incidents and the general checklist (W3-xx); incidents are from public reporting. In outsourced projects this category is the most common, has the shortest delivery cycle, and is the most prone to "one-off contract nobody audits".

## Key invariants
- Each (index/address, round) can claim only once; `Σ claimed <= total airdrop`.
- The Merkle leaf contains `index + account + amount` (plus chainId/round when needed), and leaves cannot be confused with internal nodes (double hashing).
- Vesting: `released <= total × elapsed / duration`; revocation affects only the unvested part.
- Launchpad fundraising: `Σ allocations <= hard cap`; the per-user cap cannot be bypassed by splitting addresses or reentrancy; refund and claim are mutually exclusive.
- Bonding curve: buy and sell curves are symmetric, round trips are not profitable; at graduation (migration to a DEX) the price cannot be set by a front-runner.
- Bonding curve first buy: when `supply = 0`, `amount > 1` must be allowed, and terms like `supply - 1` in the pricing formula must not overflow in the empty state (W3-21; bench evm-1 M-08).
- The ratio for the graduation pool is computed from net amounts after fees and the contract's real balance, not gross or book amounts (W3-63); tiered fee rates are continuous at the boundaries (W3-65).

## Main attack patterns
1. **Double claims**: the claimed flag uses the wrong key, is written after the transfer, or different rounds share a bitmap (W3-25).
2. **Merkle leaf construction flaws**: 64-byte leaves collide with internal nodes (second preimage); `abi.encodePacked` collisions with dynamic types (EVM-24).
3. **Signature-based allowlists replayable / reused across chains** (W3-28, W3-29); the signed payload does not fix the recipient, so whoever submits it first receives the tokens (W3-36). A front-run is harmless when the payout always goes to the account named in the signature or Merkle leaf.
4. **Initialization/permission flaws**: `init`/`setOwner`/`emergencyExit` on vesting or IDO contracts callable by anyone (W3-01, W3-07).
5. **Graduation/listing front-running**: anyone can create the DEX pool early and set the initial price, or sandwich the graduation transaction (W3-08, W3-33).
6. **Sybils and bots**: per-address caps and "anti-contract" checks like `tx.origin == msg.sender` fail (EVM-38).
7. **Cross-chain deployment address assumptions**: the multisig/claim contract exists on one chain, while the same address on another chain has no contract or can be deployed by someone else (EVM-49).
8. **Atomic graduation**: graduation is triggered by a reserve threshold after a buy, and graduated balances can be unwrapped or sold in the new pool in the same transaction, so a flash loan buys to the threshold, graduates, unwraps and sells in one call, skipping the community trading phase the curve was for. Check for a delay or a same-block guard between graduation and the first unwrap or sell (Code4rena 2025-04 Virtuals M-04).
9. **Project rug vectors**: the owner can withdraw raised funds, change claim ratios, or pause claims at any time (W3-46).

## Real incidents (examples)
- **DAO Maker (2021)**: the initialization function of the vesting/distribution contract lacked protection; the attacker reset the owner and called emergency withdrawal.
- **Wintermute / Optimism (2022)**: the multisig address meant to receive 20M OP was not yet deployed on Optimism; the attacker replayed the Safe factory deployment transactions to gain control of the same address.
- **Pump.fun (2024, Solana)**: an insider used a privileged account and flash-loaned funds to buy on bonding curves before graduation and withdraw.
- **Various Merkle airdrop claim bugs**: double claims usually come from a claimed key that is not unique per leaf (e.g. keyed by a hash that omits the index or round, or bitmaps shared across rounds) or from writing the flag after the transfer callback. The opposite mistake, `claimed[account]` keyed only by address while the tree has several entries for that address, locks the later entries and makes them unclaimable.

## Audit first
1. Key and write timing of the claimed flag. 2. Leaf encoding and proof library version (OZ `MerkleProof` + double-hashed leaves). 3. All owner functions (withdraw, pause, change parameters). 4. Atomicity of the graduation/listing flow. 5. Multi-chain deployment scripts and address assumptions.
