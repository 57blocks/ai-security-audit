# Protocol type: Stablecoins / CDP

> Back to [SKILL.md](../SKILL.md). Threat profile rewritten from pashov/skills@eacfc09b x-ray/references/threats.md (MIT, Stablecoin section); incidents are from public reporting.

## Key invariants
- Every unit of stablecoin is backed by collateral at ≥ the configured ratio; total supply ≤ sum of debt ceilings across collateral types.
- Minting and redemption are inverse operations: round trips are not profitable.
- The peg mechanism converges, not diverges, under selling pressure.
- Any single position can be brought back to the collateral ratio by liquidation; liquidation does not depend on prices manipulable in a single transaction.
- Minting rights belong only to internal protocol modules (CDP, PSM); there is no direct external mint entry point.

## Main attack patterns
1. **Collateral price manipulation → over-minting → sell** (W3-11~15).
2. **Collateral account/type not validated**: forged collateral receipts are accepted, enabling unlimited minting (W3-43).
3. **Algorithmic stablecoin death spiral**: selling pressure → depeg → collateral (governance token) devalues → more minting/selling.
4. **Redemption runs and high-quality collateral drained**: redemption order allows the best collateral to be taken first.
5. **Stale oracles**: mint at the old high price, redeem at the new low price (W3-12).
6. **Governance/admins changing collateral ratios, ceilings, oracles** (W3-46, governance page).
7. **Emergency withdrawal path missing a solvency check**: users with debt can still retrieve collateral.
8. **Backing read from only the asset side of an external venue**: when backing or `totalAssets` reads an external account (perp or portfolio margin, a lending sub-account, a precompile), decode and subtract borrow liabilities and unrealized losses; a positive supplied field is not net equity, and settling or minting yield against it distributes value that does not exist (Monetrix C4 M-01, https://code4rena.com/reports/2026-04-monetrix).

## Real incidents (examples)
- **Iron Finance (2021)**: a partially collateralized algorithmic stablecoin entered a death spiral during a run; the governance token went to zero.
- **Terra UST (2022)**: the algorithmic peg failed under massive selling pressure; LUNA hyperinflation spiral.
- **Cashio (2022, Solana)**: missing validation of the collateral account's origin; forged collateral minted unlimited CASH.
- **Beanstalk (2022)**: a flash loan gained a governance majority and executed a malicious proposal to move reserves (see the governance page).
- **Deus DEI (2022)**: price oracle manipulation affected minting/lending.
- **Platypus USP (2023)**: `emergencyWithdraw` checked collateral but not debt; the attacker borrowed and then retrieved the collateral.

## Audit first
1. Mint path: which collateral is accepted → how it is valued → whether the ratio can change. 2. Redemption order and capacity. 3. Whether liquidation stays profitable under stress. 4. Who can change parameters and how fast they take effect. 5. At a 10% depeg, whether the mechanism pulls back or amplifies. 6. Whether redemption can hit an under-collateralized vault and let it escape liquidation, and whether stability-pool deposits can enter just before a liquidation and leave right after (W3-73).
