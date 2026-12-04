# Protocol type: Options / Structured products

> Back to [SKILL.md](../SKILL.md). Written by 57blocks from the gap analysis in `docs/sec-web3-evm-coverage.md` (OWASP SCSVS and Cyfrin audit-checklist used as checklists, link only); incidents are from public reporting.

## Key invariants
- Collateral locked ≥ the maximum payoff of written options (fully collateralized), or margin is checked at all times.
- Settlement uses a manipulation-resistant price at expiry, not spot.
- Each option is exercised at most once and only inside its window.
- Vault rounds: deposits and withdrawals take effect only at round boundaries, at the round's price.

## Main attack patterns
1. **Settlement-price manipulation** around expiry.
2. **Premium or implied volatility** taken from on-chain spot or a manipulable volatility oracle.
3. **Strike and decimals rounding** across 6/8/18-decimal assets (W3-20).
4. **Round-transition sandwich**: deposit just before premium is booked and withdraw right after (W3-37).
5. **Exercise twice or after expiry** through a batch or a cross-function path (W3-85).

## Real incidents (examples)
- **Opyn ETH puts (2020)**: exercising several vaults in one call reused the same `msg.value`, so the attacker exercised puts without paying for each.

## Audit first
1. Collateral vs maximum payoff. 2. Settlement price source. 3. Exercise window and single-use. 4. Round transitions. 5. Decimals in strike and premium math.
