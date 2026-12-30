# Protocol type: Bridges / Cross-chain messaging

> Back to [SKILL.md](../SKILL.md). Threat profile rewritten from pashov/skills@eacfc09b x-ray/references/threats.md (MIT, Bridge section); incidents are from public reporting. By loss amount, bridges are historically the category with the largest single losses; treat them as P0 by default.

## Key invariants
- Amount locked on the source chain = amount minted on the destination chain (1:1 backing); nothing can be created out of thin air in either direction.
- Each message is processed exactly once (dedup by srcChain + nonce/guid).
- A message cannot be forged without reaching the validator threshold; changes to the validator set also require the threshold.
- Messages come only from a registered source chain + source contract (W3-52).
- The destination chain releases funds only after source-chain finality (W3-55).

## Main attack patterns
1. **Validator/multisig keys compromised**: low threshold, centrally custodied keys, one organization controlling a majority of signers.
2. **Proof verification bypass**: signature verification uses an unvalidated system account/precompile, Merkle proof edge cases, a default zero root accepted as valid.
3. **Message replay**: missing nonce dedup or cross-chain ID confusion (W3-53, W3-29).
4. **Initialization/upgrade errors**: an upgrade initializes the trusted root to `0x00`, letting any message pass.
5. **Cross-chain calls hijacking privileges**: a message can call the bridge contract's own admin functions (e.g. change the keeper).
6. **Incomplete deposit path validation**: `transferFrom` of a token at a non-contract/placeholder address silently succeeds, and a cross-chain message is emitted without funds arriving (W3-60, EVM-17).
7. **Burn or lock without a refund path**: a redeem/withdraw that burns or locks the user's tokens and only emits an event for an off-chain payout needs an on-chain way back (escrow with timeout, refund on proof of failure, admin refund with an audit trail); otherwise a payout that never happens is a permanent loss.
8. **Encoding truncation and precision**: addresses/amounts have different widths on the two ends (W3-54).

## Real incidents (examples)
- **Poly Network (2021)**: a cross-chain message could call the management contract; replacing the keeper public key allowed arbitrary withdrawals.
- **Ronin (2022)**: 5 of 9 validator keys compromised (including a long-unrevoked third-party authorization).
- **Wormhole (2022, Solana side)**: signature verification used an unvalidated sysvar account; forged guardian signatures minted wETH.
- **Nomad (2022)**: an upgrade initialized the trusted root to zero, so any message passed the proof; mass copycat transactions drained funds.
- **Harmony Horizon (2022)**: 2/5 multisig compromised.
- **BNB Chain Token Hub (2022)**: flaw in IAVL Merkle proof verification; forged proof minted tokens.
- **Qubit Finance (2022)**: the zero address was used as the native coin placeholder; `safeTransferFrom` on the ERC20 deposit path silently succeeded for a codeless address, minting on the other chain without a deposit.
- **Multichain (2023) / Orbit Chain (2024)**: key custody or signers compromised.

## Audit first
1. Number of validators, threshold, change process. 2. Dedup key and replay protection. 3. Every edge of proof/signature verification. 4. Finality and confirmation count. 5. Whether admins can move locked funds directly. 6. Whether every inbound route reaches the accounting hook and each refund inverts that gateway's own source action (EVM-77 on EVM); whether payload identity fields are checked against the authenticated sender (W3-52).
