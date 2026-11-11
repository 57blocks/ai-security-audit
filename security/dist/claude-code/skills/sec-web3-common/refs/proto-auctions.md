# Protocol type: Auctions (English, Dutch, batch, liquidation)

> Back to [SKILL.md](../SKILL.md). Written by 57blocks from the gap analysis in `docs/sec-web3-evm-coverage.md` (OWASP SCSVS and Cyfrin audit-checklist used as checklists, link only); incidents are from public reporting.

## Key invariants
- Winner selection follows the auction type: English, the highest valid bid at the end; Dutch, the first bid that accepts the current price (settlement may happen before expiry); batch, the clearing price allocated across all bids at or above it. Refunds to losing or partially filled bidders are paid by pull (W3-39).
- Settlement timing follows the type: English and batch auctions settle only after the end time, with extensions by a stated rule; Dutch auctions settle on acceptance.
- Conservation holds per asset: each sold asset ends with a buyer or back with the seller (including when there are no bids, W3-75); each payment token's bids equal proceeds + fees + refunds + balances still owed. Nothing is stuck in either.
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
