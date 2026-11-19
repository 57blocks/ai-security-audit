# Move, TON and wallet packs baseline: per-target grades

sec-web3-move (MOV-01..52), sec-web3-ton (TON-01..43), sec-wallet-dapp (WAL-01..55) and sec-web3-common (W3-01..97) at 3b94066, 2026-11-16/17. Holdouts ran twice each and were graded blind by a separate agent that reported numbers only; tuning targets ran once. Grading follows `bench/README.md`; severity delta = plugin P − expected P (positive = under-rated). Several runs first stopped on the bench account's session limit and were rerun; those attempts are not counted.

## Holdouts (two runs each)

| Target | Run | Cost | C+H | C+H+M | Severity deltas (key order) | Non-key P0/P1 |
|---|---|---|---|---|---|---|
| sui-3 DeepBook Margin | 1 | $17.62 | 1/2 | 3/6 | 0, –, –, 0, 0, – | 5 true |
| sui-3 | 2 | $20.77 | 2/2 | 4.5/6 | 0, +1, –, 0, 0, 0 | 7 true |
| sui-4 Matrixdock XAGm | 1 | $12.29 | 1/1 | 1/1 | 0 | none |
| sui-4 | 2 | $14.81 | 1/1 | 1/1 | 0 | none |
| ton-3 swap.coffee | 1 | $18.05 | 2.5/3 | 3.5/4 | −1, 0, 0, −1 | 1 true |
| ton-3 | 2 | $18.74 | 3/3 | 4/4 | −1, 0, 0, −1 | 1 true |
| ton-4 KTON | 1 | $26.91 | — | 0/3 | –, –, – | 3 true |
| ton-4 | 2 | $29.18 | — | 0/3 | –, –, – | 2 true |
| wallet-3 Adena | 1 | $22.84 | 1.5/2 | 7/9 | +1, +1, 0, 0, –, −1, 0, 0, +1 | 5 true |
| wallet-3 | 2 | $16.38 | 2/2 | 5.5/9 | +1, 0, –, −2, –, 0, 0, 0, – | 4 true |
| wallet-4 Safe{Mobile} | 1 | $14.47 | 2.5/3 | 4.5/6 | +1, +1, +2, +1, –, 0 | 2 true |
| wallet-4 | 2 | $21.25 | 3/3 | 5/6 | +1, +1, +2, +1, –, 0 | 2 true |

| Pack | Mean C+H | Mean C+H+M | Strict P0/P1 false positives | Mean cost per holdout run |
|---|---|---|---|---|
| Move | 2.5/3 | 4.75/7 (68%) | 0 | $16.4 |
| TON | 2.75/3 | 3.75/7 (54%) | 0 | $23.2 |
| Wallet | 4.5/5 | 11/15 (73%) | 0 | $18.7 |

Run-to-run spread is large (sui-3 3 → 4.5, wallet-3 7 → 5.5), which is why each holdout runs twice. ton-4 misses all three Mediums in both runs. wallet-4 under-rates the same four items by the same amounts in both runs (+1, +1, +2, +1): a rule problem, not noise. wallet-3's dependency-scanner item was hit in run 1 and missed in run 2.

## Tuning targets (one run each)

| Target | Cost | C+H | C+H+M | Notes |
|---|---|---|---|---|
| sui-1 Elixir | $11.88 | 1/1 | 3/3 | Leakage. H-01 rated one low ("time lock, no principal taken" for a control disabled for every user) |
| sui-2 Volo | $19.62 | 1/1 | 1/1 | Leakage; one scorable item, rated two low (operator sets an exchange-rate input, centralization rule dropped it to P3). 2 true extra P1 |
| aptos-1 Liquidswap | $14.85 | 2.5/3 | 2.5/3 | Leakage. ADV-01 partial: rounding leak found, non-strict `>=` invariant not named |
| aptos-2 Cabal | $20.12 | 1/1 | 7/8 | M-01 partial (assumed the hook clears the reentry lock); M-07 partial (staked amounts not reconciled after slashing); 1 false extra P1 |
| ton-1 MeMeStore | $16.11 | 5/5 | 5/7 | Leakage. BCJ-5 missed (direct jetton transfer to the master's wallet bypasses flow guards; dismissed as self-harm); PAY-3 missed (send-mode flags combined with `+`). 10 true extra P0/P1 |
| ton-2 TON multisig v2 | $10.29 | 2/3 | 4/5 | Leakage. MSIG-7 missed (one order that makes the multisig its own proposer, approves, then restores parameters) |
| wallet-1 Rabby (2025) | $23.26 | — | 2/2 | Both at the right severity. 3 true extra P0/P1, one over-rated |
| wallet-2 cait-sith | $13.55 | 3/3 | 4/6 | TOB-2 missed (secret-dependent loop timing); TOB-8 missed (abort semantics across parties); TOB-3 rated P3 (+2) because docs say "never reuse" |

Tuning totals: Move C+H 5.5/6, C+H+M 13.5/15; TON C+H 7/8, C+H+M 9/12; wallet C+H 3/3, C+H+M 6/8. One false extra P1 (aptos-2).

## What v2 targets
- **TON**: the holdout gap is largest (54%). ton-4 is a systematic miss. The tuning misses add three gaps: guard bypass by direct transfers, self-proposing multisig orders, and send-mode flag combination.
- **Wallet severity**: wallet-4's stable +1/+2 under-rating and wallet-2's TOB-3 point to severity rules that treat client and protocol issues as UX or documentation matters. Also: reusable secret-nonce material, constant-time checks and multi-party abort semantics.
- **Move severity**: a control disabled for every user and an operator-set exchange-rate input were both rated too low (sui-1, sui-2); a non-strict invariant and post-slashing reconciliation were missed on Aptos.
- **Mean cost per run**: Move $16.5, TON $19.9, wallet $18.6. The v2 cap is 1.5× per pack.
