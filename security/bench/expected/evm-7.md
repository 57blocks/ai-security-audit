# Expected findings — evm-7: Intuition v2 (Code4rena 2026-03)

- Repo: https://github.com/code-423n4/2026-03-intuition
- Commit: `ce7ed647449d136a2bb07ddfdfb8f030f238535b`
- Report: https://code4rena.com/reports/2026-03-intuition (published 2026-04-27; the -findings repo is not public)
- Totals: 0 High, 2 Medium. Line numbers refer to this commit. Only judged-valid items appear in the report. M-01 was first reported by Zellic's V12 tool (posted on main after this pin) and selected as primary.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| M-01 | Medium | P2 | Signature validity window is not signed | src/protocol/wallet/AtomWallet.sol:285-311 `_validateSignature`; :337 `_extractValidUntilAndValidAfterFromSignature` | `validUntil`/`validAfter` are read from bytes appended to `userOp.signature` but the recovered signer covers only the EIP-191 `userOpHash`, so a relayer can rewrite or strip the time window and the ERC-4337 UserOp still validates outside the owner's intended timeframe. |
| M-02 | Medium | P2 | Epoch-boundary checkpoints count toward the previous epoch's rewards | src/protocol/emissions/TrustBonding.sol:194-200 `totalBondedBalanceAtEpochEnd`, :203-213 `userBondedBalanceAtEpochEnd`, :446-448 `_epochTimestampEnd`, :475-492 `_userEligibleRewardsForEpoch`; out-of-scope helper src/protocol/emissions/CoreEmissionsController.sol:178-180, :207-213 | Balances are snapshotted at `epochTimestampEnd(n)`, which equals the first second of epoch n+1 (when `currentEpoch()` already advanced), and the veTRUST lookup is inclusive (`ts <= t`), so a lock created/increased at that second earns epoch n's emissions without having been bonded during it. |
