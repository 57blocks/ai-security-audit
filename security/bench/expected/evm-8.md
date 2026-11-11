# Expected findings — evm-8: Merkl DistributionCreator + Distributor (Code4rena 2025-11)

- Repo: https://github.com/code-423n4/2025-11-merkl
- Commit: `4d44b2aa0f6a78afa8422e9c90eda969a1ec9927`
- Report: https://code4rena.com/reports/2025-11-merkl (published 2026-01-27; the -findings repo is not public)
- Totals: 0 High, 3 Medium. Line numbers refer to this commit. Only judged-valid items appear in the report. M-01 and M-02 were first reported by Zellic's V12 tool (posted on main after this pin).

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| M-01 | Medium | P2 | Minimum reward-per-hour checked on gross instead of net amount | contracts/DistributionCreator.sol:525-547 `_createCampaign` (:533 check, :535 fee deduction) | The `rewardTokenMinAmounts` rate check uses `newCampaign.amount` before `_computeFees` deducts protocol fees and is not re-run, so campaigns can distribute below the required minimum rate. |
| M-02 | Medium | P2 | `onClaim` callback errors handled inversely | contracts/Distributor.sol:424-491 `_claim` (:481-485) | The `try IClaimRecipient.onClaim` swallows genuine callback reverts in an empty `catch`, while a wrong magic return value reverts inside the success block (uncaught), aborting the whole claim batch. |
| M-03 | Medium | P2 | Campaign overrides validated against the original campaign | contracts/DistributionCreator.sol:236-253 `overrideCampaign` (:237 `campaign()`, :239-245 checks) | Each override is checked against the original `campaignList` entry instead of the latest `campaignOverrides` entry, so once the original start has passed a second override (e.g. of a rescheduled campaign) always reverts with `InvalidOverride`. |
