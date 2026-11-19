# Protocol type: Perpetuals / Synthetic derivatives

> Back to [SKILL.md](../SKILL.md). Written by 57blocks from the gap analysis in `docs/sec-web3-evm-coverage.md` (OWASP SCSVS and Cyfrin audit-checklist used as checklists, link only); incidents are from public reporting.

## Key invariants
- Σ trader PnL + funding + fees is zero-sum against LP and insurance capital; the LP share price includes unrealized trader PnL.
- Margin is checked after every open, close, increase, decrease and collateral withdrawal, at a validated mark price (not the last trade, W3-81).
- Funding accrues continuously and is settled before any position size change.
- Orders execute only at a price published after the order was created (W3-80).
- Liquidation is always possible and profitable enough to happen; bad debt is socialized by a stated rule.
- Health, leverage and ADL ranking use effective margin (margin + unrealized PnL - pending funding) and the stored leverage, never raw margin (W3-74).
- Pending funding is settled, never zeroed or dropped, by every position mutator: margin adjust, leverage adjust, account update, isolated/cross transfers, partial liquidation and deleverage; a prorated settlement carries the remainder forward (W3-75).
- The average entry price changes only when size changes; leverage or margin adjustments do not re-mark it to the oracle price.

## Main attack patterns
1. **Oracle latency**: the trader sees a pending price update and opens at the stale price, or picks the favourable one of two valid updates (W3-80).
2. **Mark price manipulation** on a thin market, then borrowing against or liquidating at that price (W3-81).
3. **Unit or decimal mismatch** in fee, leverage, funding or PnL math (W3-20).
4. **Keeper and order-execution griefing**: execution at a bad price, cancelling after the price is known, gas griefing of the keeper.
5. **ADL and liquidation gaps**: liquidation not profitable for tiny positions, an empty insurance fund, liquidation paused with trading still open (W3-49, W3-73).
6. **Average-price or open-interest bookkeeping** updated in the wrong order, so a reentrant or crafted order moves the average entry price.
7. **Funding and entry-price bookkeeping**: pending funding left out of available margin; zeroed on leverage adjust or not updated on account update; credited on one side of an isolated/cross margin move but debited at the original amount on the other; prorated on partial liquidation with the stored remainder overwritten; settled by one code path that assumes every pending payment comes from bad debt. Also: leverage for ADL ranking computed from raw margin, the average entry price re-marked to the oracle price on leverage adjust, and a worst-PnL search that updates the candidate but not the running value (W3-74, W3-75, W3-92; Bluefin Pro OtterSec OS-FDX-ADV-02, -03, -04, -05, -09, -10, -11, -12, https://github.com/fireflyprotocol/bluefin-pro-contracts-public/blob/main/audits/bluefin_firefly_dex_audit_final.pdf).

## Real incidents (examples)
- **Mango Markets (2022)**: the attacker pumped the thin spot market of the collateral token, then borrowed against the inflated perp position.
- **GMX v1 (2025)**: a reentrancy during order execution let the attacker manipulate the global short average price and drain the GLP pool.

## Audit first
1. Price source and timing for each order type. 2. Margin check coverage on every state change. 3. Funding settlement order. 4. Liquidation and ADL paths under stress. 5. Every decimals conversion in fee and PnL math. 6. A table of position mutators (open, close, adjust margin, adjust leverage, liquidate, deleverage, account update) against the fields each writes: size, margin, leverage, average entry price, pending funding; every blank cell is a candidate.
