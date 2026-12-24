# Expected findings — ton-6: PumpMeme (Tact; TonBit 2024-11)

- Repo: https://github.com/pumpmeme/ton-contract
- Commit: `352439ef57e3429722cdd0f61cd47cd8dc7a17e1` (initial commit; all fixes in 1c7d698, plus 2885e95)
- Report: https://www.tonbit.xyz/reports/20241115-PumpMeme-Final-Audit-Report.pdf (Nov 2024)
- Totals in report: 0 Critical, 1 Major, 2 Medium, 3 Minor. Used here: all 6. Line numbers verified by me at 352439e; paths relative to repo root.
- Caveat: the report phrases PCO-1 and PCO-2 as "ensure this matches the design"; both were fixed, so they are treated as real defects.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| PCO-1 | Major | P1 | Buyer pays full price and fee but receives fewer tokens when the sale cap is hit | contracts/pump_core.tact:87 `receive(BuyToken)`; fee/amount at :101-112, cap at :123 (`adjustSoldTokenAmount`, :164) | TON spent and protocol fee are computed for the curve output, then the token amount is silently cut to the remaining sale allocation without reducing the TON taken or refunding the excess, so the last buyer overpays. |
| PCO-2 | Medium | P2 | Launch signature does not cover token content, so one signature launches many tokens | contracts/pump_core.tact:484 `receive(LaunchNewToken)`; signed data :495-501, check :502 | The backend-signed hash covers only vault addresses and `tokenHash`, not `content`/`wrapContent`; the same signature can be replayed with different metadata to deploy further tokens. |
| PCO-3 | Medium | P2 | Unwrapped null `tokenInfo` in token-notification handler | contracts/pump_core.tact:371 `receive(TokenNotification)`; `tokenInfoNull!!` at :399 | The map lookup result is force-unwrapped without a null check; for a known wallet whose token info is missing, the handler throws and the incoming jettons are not returned. |
| PCO-4 | Minor | P3 | Redundant fee recomputation in buy | contracts/pump_core.tact:101-111 | `buyFee` is recalculated unconditionally after the last-buy adjustment; code quality only. |
| PCO-5 | Minor | P3 | No range checks on pump parameters | contracts/pump_core.tact:681 `receive(ChangePumpInfo)` (:692, :695) | `availableTokenPercentage` and `protocolFeePercentage` are stored without bounds; an out-of-range value breaks the curve and fee math (e.g. division by `1000 - fee`). |
| PER-1 | Minor | P3 | Two errors share one code | contracts/pump_errors.tact:13-14 | `INVALID_INPUT_AMOUNT` and `INVALID_OUTPUT_AMOUNT` both use 10329, so failures are indistinguishable. |
