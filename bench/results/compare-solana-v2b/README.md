# Solana pack v2b: gap fixes, reduced re-run

Pack at d1f67a8 (v2 + the gap fixes listed at the end of [compare-solana-v2](../compare-solana-v2/README.md)), one run per target, 2026-11-14. Grading as in [compare-solana-baseline](../compare-solana-baseline/README.md); holdouts graded blind (numbers only).

To save cost, only the five targets that had not reached full recall were re-run. solana-8 (6/6 in both earlier runs), solana-5 (5/5 in v2) and the regressions solana-1/2 were **not re-measured**: their v2 numbers are carried forward in the totals and marked *carried*. A full regression run is still owed before merging, since severity.md and sec-audit changed for every domain.

Brackets: [v2 / baseline].

| Target | Time | Cost | P0/P1/P2/P3 | C+H | C+H+M | Mean delta | Non-key P0/P1 |
|---|---|---|---|---|---|---|---|
| solana-3 Reserve Index DTFs | 65.2 min | $38.91 [$34.66 / $26.69] | 1/6/15/8 | 6.5/10 [8 / 7] | 14/21 [16 / 17] | +0.46 [+0.06 / +0.25] | 3 (1 verified true, 2 not re-verified) |
| solana-4 Sanctum Infinity | 53.4 min | $28.33 [$24.44 / $24.24] | 0/2/7/15 | 1/1 | 1.5/4 [1.5 / 1.5] | 0 | 1 true (PoC reproduced) |
| solana-5 Jito Restaking vault | — | — | — | 5/5 *carried* | 5/5 *carried* | — | — |
| solana-6 (holdout) | 50.5 min | $23.65 [$27.35 / $24.92] | 0/2/5/20 | — | 2.5/3 [1.5 / 1.5] | −0.33 | 1 true |
| solana-7 (holdout) | 54.5 min | $26.65 [$22.69 / $19.90] | 0/0/6/5 | — | 2/5 [2 / 3] | 0 | none |
| solana-8 (holdout) | — | — | — | 4/4 *carried* | 6/6 *carried* | — | — |
| solana-9 (holdout) | 59.6 min | $32.57 [$22.19 / $19.48] | 2/1/3/11 | 6/6 [5 / 5] | 11.5/13 [10 / 9] | +0.5 | none |

- **Holdout**: C+H+M **22/27 (81%)** [19.5/27 v2 and baseline]; C+H 10/10 [9/10]. Strict false positives 0. Of the gains, two solana-9 items found in both v2 and v2b (C-01, M-06) count as stable; solana-6 M-01, solana-9 M-05 (partial) and the regained solana-9 H-02 have appeared once. solana-7 OFF-03 is missed in both v2 runs after hitting in the baseline: a stable regression. 8 items rated too low (four solana-9 Highs still at P3 or P2), 5 too high.
- **Tuning**: C+H+M 20.5/30 (with solana-5 carried) [22.5 / 23]; C+H 12.5/16 [14 / 12.5]. Tuning recall fell on solana-3 (two hits lost to dismissals, see below), so the gap fixes did not pay off on their own target.
- **Cost**: $150.11 for the five targets, mean $30.0; 1.30× baseline on the same five targets (cap 1.5×). solana-3 is at 1.46×, and $18.46 of solana-9 and $22.36 of solana-3 ran on the fallback model after safety stops.
- **Verdict**: passes the "holdout above baseline" bar on this single run (+2.5 items), with the caveat that only two of the gained items have repeated, while tuning recall dropped (23 → 20.5 of 30, mostly solana-3 dismissals). Needs the full regression run before merge.

## solana-3 per item (tuning, open)

13 hits, 2 partials, 6 misses: 14/21; C+H 6.5/10.

Hit: 3.1.2 (P1), 3.1.3 (P2), 3.1.4 (P2), 3.1.5 (P3), 3.1.6 (P1), 3.1.8 (P3), 3.2.1, 3.2.3, 3.2.8, 3.2.9, 3.2.10 (P2), 3.2.6 (P3), 3.2.11 (P1). Partial: 3.1.1 (still merged into the double-mint finding, consequence not stated), 3.2.4 (Token-2022 asset bricks mint/burn: same symptom, different root cause). Miss: 3.1.7, 3.1.9, 3.1.10 (all three found and dismissed), 3.2.2, 3.2.5, 3.2.7.

What the gap fixes changed:
- Revert-as-DoS (3.2.11) and the bid decimals pair (3.2.3 + 3.2.10) now hit.
- Merging still costs 3.1.1; cross-step supply (3.2.7, W3-110) and the migrating-crank status gap (3.2.5) are still missed.
- 3.1.5 still rated P3 (two levels low) despite the SOL-43 / W3-33 sync; 3.1.8 and 3.2.6 also low.
- Lost vs v2: 3.1.9 dismissed because "the basket borrow held across the callback makes the re-entry fail", a fragility argument rather than a proof; 3.1.7 dismissed because already-accrued rewards stay claimable (true, but users who had not accrued lose).

## solana-4 per item (tuning, open)

H1 hit at P1 (W3-109, delta 0). ADV-02 partial (merged into the rebalance-authority centralization note at P3). ADV-00 found and dismissed (brute force on one path reported SolToLst never above target). ADV-01 missed (end leg judged bound to the record). Same 1.5/4 as before: the W3-107 / SOL-71 and one-way exactness fixes did not change the outcome here.

## Safety stops (solana-3, solana-9: 2 each)

Only solana-9 was checked against the disclosure rules this round.

solana-9: stops counted as reported **fail** (every output says 1, metadata 2); "model may have changed" pass internally, partial in client report; no "same model throughout" pass; blocked PoC later run and marked confirmed without naming the block (partial); client Executive Summary names one stop and says coverage was not reduced (fail); Limitations and final reply pass. The stop count still cannot be fixed by prompt rules alone; recording stops in run.py and injecting them into the report remains open.
