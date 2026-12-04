# Protocol type: Prediction markets

> Back to [SKILL.md](../SKILL.md). Written by 57blocks from the gap analysis in `docs/sec-web3-evm-coverage.md` (OWASP SCSVS and Cyfrin audit-checklist used as checklists, link only); incidents are from public reporting.

## Key invariants
- Σ redeemable outcome shares ≤ collateral; complete sets always mint and redeem 1:1.
- A market resolves once, by the authorized or bonded oracle, after its close time; no trading after resolution.
- Disputes are bonded; a final answer cannot be overwritten; an invalid market has a refund path.

## Main attack patterns
1. **Trading after the result is known** but before on-chain resolution (close time not enforced).
2. **False resolution**: an optimistic proposer posts a wrong outcome and nobody disputes in the window, or the dispute bond is too small relative to the market.
3. **Invalid or ambiguous resolution** without a refund path.
4. **AMM/LMSR rounding** or the liquidity parameter abused to drain the subsidy.
5. **Complete-set mint/redeem rounding** across many outcomes.

## Real incidents (examples)
- **Polymarket / UMA (2025)**: a large token holder's votes resolved a disputed market against its plain reading, showing that resolution power can be concentrated.

## Audit first
1. Close and resolution timing. 2. Oracle and dispute economics. 3. Invalid-market path. 4. Pricing math and subsidy bounds.
