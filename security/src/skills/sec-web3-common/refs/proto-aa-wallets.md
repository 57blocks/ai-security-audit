# Protocol type: Smart accounts (ERC-4337, ERC-7579, EIP-7702, Safe modules and guards)

> Back to [SKILL.md](../SKILL.md). Written by 57blocks from the gap analysis in `docs/sec-web3-evm-coverage.md` (OWASP SCSVS and Cyfrin audit-checklist used as checklists, link only); incidents are from public reporting.

## Key invariants
- Only the owner, an installed and authorized module, or the EntryPoint can execute; module, guard and fallback changes require owner authorization (EVM-118).
- `validateUserOp` binds the userOpHash (chainId, EntryPoint), returns validation data instead of checking time inline, and follows ERC-7562 storage rules.
- The paymaster pays only for operations it validated and cannot be drained by reverting executions.
- Signatures (ERC-1271) are bound to the account address and chain.
- A delegated EOA's delegate cannot be initialized or driven by anyone but the EOA key.

## Main attack patterns
1. **Unrestricted execution entry points** (validateUserOp, execute, executeFromExecutor).
2. **Modules bypass the Safe guard and the nonce** (EVM-118).
3. **7702 delegate initialization front-run** and storage collisions between delegates.
4. **Cross-account or cross-chain signature replay** when ERC-1271 is not domain-bound.
5. **Paymaster griefing**: payment deferred to postOp, unused-gas penalty not priced, oracle staleness.
6. **Counterfactual address squatting** when the factory salt does not include the owner.

## Real incidents (examples)
- **Parity multisig library (2017)**: an unprotected initializer on the shared library let anyone become its owner and self-destruct it, freezing every wallet that depended on it.

## Audit first
1. Every execution entry point and its caller check. 2. Signature digest construction. 3. Module and guard management. 4. Paymaster cost formula and when it is paid. 5. Factory salt and initializer binding.

The item-level checks are in sec-web3-evm `refs/items-accounts.md` (EIP-7702, ERC-4337/7579, ERC-6492/1271, Permit2, Safe).
