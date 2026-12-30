# Protocol type: Lending

> Back to [SKILL.md](../SKILL.md). Threat profile rewritten from pashov/skills@eacfc09b x-ray/references/threats.md (MIT); incidents are from public reporting.

## Key invariants
- For every account: `borrow value <= Σ collateral value × LTV`, rechecked after any operation that changes balances/collateral/prices.
- Every position can be liquidated before it becomes bad debt (liquidation threshold > insolvency point), and liquidation is profitable for liquidators (bonus covers gas + slippage).
- Interest accrual is monotonic; `accrue` before reading any rate/exchange rate.
- The exchange rate of deposit receipts (cToken/aToken) cannot be manipulated by donations or empty markets.
- Admin changes to collateral factors/oracles cannot make existing positions instantly liquidatable without warning.

## Main attack patterns
1. **Oracle manipulation → overvalued collateral → borrow everything** (W3-11~15).
2. **Flash-loan price manipulation → liquidate others at a wrong price** to collect the liquidation bonus.
3. **Empty-market exchange rate manipulation**: a newly listed market has a tiny `totalSupply`; donations inflate the exchange rate, then rounding lets the attacker borrow everything (W3-22).
4. **Side-path functions missing health checks**: e.g. "donate to reserves", "transfer collateral receipts", "self-liquidate" paths that do not check health.
5. **Reentrancy**: when a borrow sends native coin/ERC777, reenter and borrow again before the borrow is recorded (EVM-01~04).
6. **Bad debt accumulation**: dust positions not worth liquidating, oracle lag, liquidations paused while interest keeps accruing (W3-40, W3-49).
7. **Interest rate model precision**: interest on small principals truncates to 0, or utilization is manipulated instantly with large deposits/withdrawals.

## Real incidents (examples)
- **Lendf.Me (2020)**: imBTC (ERC777) callback reentrancy; collateral balances were double counted.
- **Cream Finance (2021, October)**: donated to the yUSD vault to inflate its price, then used it as collateral to borrow everything.
- **Inverse Finance (2022)**: the price on a low-liquidity pool was manipulated and used for collateral valuation.
- **Euler Finance (2023)**: `donateToReserves` lacked a health check, creating bad debt that could be profitably self-liquidated.
- **Hundred Finance (2023) / Sonne Finance (2024)**: Compound fork empty-market exchange rate manipulated by donations; rounding allowed borrowing everything.
- **Radiant Capital (2024, October)**: multisig signers' devices compromised and used to sign a malicious upgrade (key management, W3-48).
- **Mango Markets (2022, Solana)**: manipulated the price of a thin-liquidity perpetual to inflate collateral value, then borrowed everything.

## Audit first
1. Price pipeline: reading → normalization → collateral value → health. 2. Whether borrow → manipulate → liquidate can happen in one transaction. 3. Liquidation math and bonus. 4. Exchange rate when `totalSupply == 0`. 5. Which parameters admins can change instantly. 6. Whether a position at the minimum debt can still be liquidated, and whether debt left after all collateral is seized is written off rather than left in the exchange rate (W3-73).
