# Protocol type: Auctions (English, Dutch, batch, liquidation)

> Back to [SKILL.md](../SKILL.md). Written by 57blocks from the gap analysis in `docs/sec-web3-evm-coverage.md` (OWASP SCSVS and Cyfrin audit-checklist used as checklists, link only); incidents are from public reporting.

## Key invariants
- The highest valid bid wins; refunds equal Σ losing bids and are paid by pull (W3-39).
- Settlement is possible only after the end time; extensions follow a stated rule.
- Proceeds plus unsold assets equal the deposited assets; nothing is stuck, including when there are no bids (W3-75).
- A liquidation auction starts from a manipulation-resistant price and cannot clear below a floor.

## Main attack patterns
1. **Bidder-blocking DoS**: the previous bidder's refund is pushed and reverts.
2. **Last-block sniping and block stuffing** with no anti-snipe extension (W3-91).
3. **Dutch price decay or rounding** lets a buyer pay below the floor.
4. **Liquidation auctions** that start from a manipulable oracle, or that the borrower can bid on to recover collateral cheaply.
5. **Zero-bid clearing** when the network is congested and keepers cannot bid.

## Real incidents (examples)
- **MakerDAO "Black Thursday" (2020)**: during network congestion, collateral auctions cleared at zero DAI bids because few keepers could bid.

## Audit first
1. Refund mechanism. 2. End and extension rules. 3. Price curve and floor. 4. No-bid and congestion behaviour. 5. Who may bid in liquidation auctions.
