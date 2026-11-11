# Method: precision and boundaries

Use with [SKILL.md](../SKILL.md), lens 7. Rounding and boundary bugs are found by trying concrete numbers, not by reading.

## Procedure
1. **Rounding table**: for every division, `mulDiv` and fixed-point conversion on a value path, write who benefits from rounding down and who from rounding up. Amounts the user receives (shares minted, assets paid out) round down; amounts the user must pay (assets required for a mint or withdrawal, debt, fees) round up (W3-18, EVM-47). Mark each line that rounds the wrong way.
2. **Scale and decimals**: list every amount's unit (token decimals, 1e18 WAD, 1e27 RAY, X96/X128, bps). Every arithmetic expression must combine compatible units; mixed or hard-coded 1e18 are candidates (W3-20, W3-69).
3. **Boundary values**: for each function on a value path, try 0, 1 wei, the dust that rounds to 0, the cap, the cap ± 1, `type(uintN).max`, an empty pool or zero supply, the first and the last participant, and the equality case of every comparison (W3-19, W3-22, W3-92).
4. **Order of operations**: division before multiplication, narrow-type arithmetic before widening, intermediate products that overflow (W3-17, W3-21, EVM-28).
5. **Repeated small operations**: run deposit/withdraw (or swap back and forth) N = 100 times with dust and compare the result with one aggregate operation. A growing difference in the user's favour is extractable value. A growing loss for the user is a lead: subtract the intended fees and protocol-favouring rounding first, and report only the unintended part (or a broken invariant).
6. **Worst reachable state**: evaluate each candidate at the supply and reserves at attack time, including a near-empty state an attacker can produce (severity.md funds rules).

## Tools
- A Foundry fuzz test per formula with bounded inputs (`bound(x, 1, 1e30)`) asserting the rounding direction.
- [Halmos](method-halmos.md) for a bounded proof that a formula never favours the user, when the fuzz test finds nothing but the formula is critical.

Record the rounding table and every counterexample in the funds/accounting write table.
