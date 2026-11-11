# Protocol type: Intents / Solvers / Limit orders / RFQ

> Back to [SKILL.md](../SKILL.md). Written by 57blocks from the gap analysis in `docs/sec-web3-evm-coverage.md` (OWASP SCSVS and Cyfrin audit-checklist used as checklists, link only); incidents are from public reporting.

## Key invariants
- Each signed order fills at most its signed amount; partial fills accumulate per order hash.
- The user receives at least the signed limit (minOut) after fees, measured at the final transfer to the signed recipient (W3-33).
- A solver can move only the funds the user signed for, only to the signed recipient, only before the deadline, only on the signed chain.
- Cancellation (nonce, epoch, per-order) is effective before any later fill.

## Main attack patterns
1. **Order hash not binding every field** (recipient, fee, deadline, chainId, verifying contract) (W3-29, W3-30).
2. **Cancellation races**: invalidating by nonce or epoch misses pre-signed orders, or cancel and fill race in the same block.
3. **Solver callbacks reenter settlement** or abuse approvals the settlement contract holds (W3-06).
4. **Dutch decay and auction parameters** manipulated through the timestamp or fill order.
5. **Rounding across partial fills** leaks value to the filler.
6. **Self-matching and fee bypass** (W3-82); a per-leg token not cross-checked with the previous leg (W3-83).

## Audit first
1. Signed struct vs every field the settlement uses. 2. Fill accounting per order hash. 3. Who can call settlement and with which callbacks. 4. Cancellation paths. 5. Final-amount slippage check.
