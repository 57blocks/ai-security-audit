# Protocol type: ZK verifiers, privacy pools and proof-checking bridges

> Back to [SKILL.md](../SKILL.md). Written by 57blocks from the gap analysis in `docs/sec-web3-evm-coverage.md` (OWASP SCSVS and Cyfrin audit-checklist used as checklists, link only); incidents are from public reporting.

## Key invariants
- Each nullifier is spent once; each commitment is inserted once; accepted roots come from a bounded root history.
- Every public input that matters (recipient, relayer, fee, amount, root, chain) is bound into the proof.
- Field elements are range-checked (< p); the verifier key is immutable or changed only through governance with delay.
- Proof verification failure, including a failing precompile, rejects (EVM-21).

## Main attack patterns
1. **Nullifiers and public inputs not range-checked**: the proof works on field elements, but the contract stores spent nullifiers by their uint256 value. Without `require(x < p)`, x and x + p are the same field element to the verifier but different keys in the spent map, so one note is spent twice.
2. **Recipient or relayer fee not bound** in the proof, so a relayer front-runs and redirects the withdrawal.
3. **Stale or arbitrary root accepted**.
4. **Verifier precompile failure treated as success**; a verifier contract regenerated with wrong constants.
5. **Trusted-setup provenance**: parameters from a ceremony whose toxic waste may survive.
6. **Under-constrained circuits**: a witness value the circuit never constrains (out of contract scope, but name it in the report).

## Real incidents (examples)
- **Tornado Cash (2019)**: a bug in the circuit library let a crafted proof pass; it was found and fixed before exploitation.
- **Zcash (2018–2019)**: a flaw in the original proving-system parameters would have allowed counterfeiting; it was patched quietly.

## Audit first
1. Nullifier and commitment uniqueness. 2. Public input list vs what the contract uses. 3. Range checks. 4. Root history. 5. Verifier key management.
