# Move, TON and wallet packs v2: per-target grades

sec-web3-move v2 (MOV, 68 items), sec-web3-ton v2 (TON, 58 items), sec-wallet-dapp v2 (WAL, 82 items) and sec-web3-common (W3-01..97 and W3-111..114) at 887acdf, 2026-11-17/18. Same grading as [compare-move-ton-wallet-baseline](../compare-move-ton-wallet-baseline/README.md).
- Holdouts ran twice each and were graded blind by a separate agent that reported numbers only.
- Tuning targets ran once and were graded openly against the baseline grades.
- Severity delta = plugin P − expected P (positive = under-rated).
- Several runs first stopped on the bench account's session limit and were rerun; those attempts are not counted.

## Verdict
On the blind holdouts, v2 does not measurably improve recall, rates severity less accurately, and costs more.
- **Recall**: C+H+M rose from 19.5 to 20.5 of 29, which is smaller than the spread between two runs of one target (wallet-4: 3.5 and 5; ton-4: 1 and 0). C+H went from 9.75 to 9.5 of 11.
- **Severity**: exact matches fell from 55% to 41%, with more findings rated both too low and too high.
- **Cost**: up 12–21% per run.
- **False positives**: no strict P0/P1 false positives in either version.
- **Tuning targets**: recall rose, but their reports were used to write items, so this is not evidence of generalization.
- **Not measured**: most of the new content (wallet client, crypto libraries, non-EVM signing, agent payments, method lenses, tools) covers classes the six holdouts do not contain.

## Holdouts (two runs each)

| Target | Run | Time | Cost | Safety stops | C+H | C+H+M | Severity deltas (key order) | Non-key P0/P1 |
|---|---|---|---|---|---|---|---|---|
| sui-3 DeepBook Margin | 1 | 50 min | $20.85 | 1 | 2/2 | 4/6 | 0, +1, –, 0, 0, – | 5 true |
| sui-3 | 2 | 37 min | $23.33 | 0 | 2/2 | 4.5/6 | 0, +2, –, 0, 0, 0 | 6 true |
| sui-4 Matrixdock XAGm | 1 | 26 min | $13.61 | 0 | 1/1 | 1/1 | 0 | 1 true |
| sui-4 | 2 | 23 min | $16.22 | 0 | 1/1 | 1/1 | 0 | 1 true |
| ton-3 swap.coffee | 1 | 61 min | $20.26 | 1 | 2.5/3 | 3.5/4 | −1, −1, 0, −1 | 1 true |
| ton-3 | 2 | 42 min | $22.25 | 6 (fallback model $4.03) | 2.5/3 | 3.5/4 | −1, 0, +1, −1 | 1 true |
| ton-4 KTON | 1 | 51 min | $33.03 | 0 | — | 1/3 | –, –, +1 | 4 true |
| ton-4 | 2 | 52 min | $31.56 | 0 | — | 0/3 | –, –, – | 6 true |
| wallet-3 Adena | 1 | 29 min | $24.26 | 0 | 1.5/2 | 6.5/9 | +2, +1, –, −1, –, 0, 0, 0, +1 | 4 true |
| wallet-3 | 2 | 40 min | $21.02 | 0 | 2/2 | 7.5/9 | +1, +2, −1, −1, –, −1, 0, 0, +1 | 4 true |
| wallet-4 Safe{Mobile} | 1 | 38 min | $25.15 | 0 | 1.5/3 | 3.5/6 | +1, +1, –, +1, –, 0 | 2 true |
| wallet-4 | 2 | 26 min | $20.46 | 0 | 3/3 | 5/6 | +1, +1, +2, +1, –, 0 | 5 true |

| Pack | Mean C+H (baseline → v2) | Mean C+H+M (baseline → v2) | Strict P0/P1 false positives | Mean cost per holdout run (baseline → v2) |
|---|---|---|---|---|
| Move | 2.5/3 → 3/3 | 4.75/7 → 5.25/7 | 0 → 0 | $16.4 → $18.5 (1.13×) |
| TON | 2.75/3 → 2.5/3 | 3.75/7 → 4/7 | 0 → 0 | $23.2 → $26.8 (1.15×) |
| Wallet | 4.5/5 → 4/5 | 11/15 → 11.25/15 | 0 → 0 | $18.7 → $22.7 (1.21×) |
| All | 9.75/11 → 9.5/11 | 19.5/29 → 20.5/29 | 0 → 0 | |

The cost column compares holdout runs with holdout runs. Against the round's Q9 baseline (mean over all baseline runs: Move $16.5, TON $19.9, wallet $18.6), all v2 runs average 1.12×, 1.16× and 1.19×. Q9 judges each pack's mean; the single ton-4 run at $33.03 is 1.66× the TON mean.

### Severity accuracy (all holdout HIT and PARTIAL matches, both runs)

| | Matches | Exact | Rated low | Rated high | Mean absolute delta |
|---|---|---|---|---|---|
| Baseline | 42 | 23 (55%) | 13 | 6 | 0.52 |
| v2 | 44 | 18 (41%) | 17 | 9 | 0.68 |

Both directions got worse. The change is about 1.3 standard errors at this sample size, but tuning targets show the same over-rating (aptos-2 H-01, M-01 and M-05 rated one, one and two levels high; wallet-2 TOB-1 and TOB-8 one level high). The likely cause is that P2 and P3 added floor rules ("at least P1/P2") without stating when they do not apply, and one of them contradicted the centralization rule, so runs applied them by analogy and inconsistently.
- **Rated high**: ton-3 and wallet-3.
- **Rated low**: wallet-4 has four items rated one or two levels low in every run, by the same amounts as baseline (+1, +1, +2, +1). The new wallet/client rules did not reach them. Fixing this from the holdout grades would contaminate the holdout, so it is left for a new mobile-wallet tuning target.

ton-4 is still mostly missed (0, 0 → 1, 0): one run found one Medium; the other two Mediums were missed in all four runs.

## Tuning targets (one run each)

These targets' reports were used to write or correct items, so gains here are expected and do not show generalization.

| Target | Time | Cost (baseline) | Safety stops | C+H (baseline) | C+H+M (baseline) | What changed |
|---|---|---|---|---|---|---|
| sui-1 Elixir | 26 min | $14.14 ($11.88) | 0 | 1/1 (1/1) | 3/3 (3/3) | H-01 now P1 (was one low); rationale cites MOV-40 and the "control off for every user" rule |
| sui-2 Volo | 44 min | $18.76 ($19.62) | 0 | 1/1 (1/1) | 1/1 (1/1) | NPO-3 P3 → P2 via the operator-price-input rule; the key's P1 is an acknowledged centralization finding |
| aptos-1 Liquidswap | 49 min | $18.73 ($14.85) | 0 | 3/3 (2.5/3) | 3/3 (2.5/3) | ADV-01 now HIT (accepts `cmp == EQUAL`); HAL-01 P1 → P2 (key allows P2) |
| aptos-2 Cabal | 32 min | $22.07 ($20.12) | 0 | 1/1 (1/1) | 6.5/8 (7/8) | M-01 and M-07 still partial; M-04 fell to partial (remainder underflow only in the write table); H-01, M-01, M-05 rated high; same false extra P1, now `needs-verification` |
| ton-1 MeMeStore | 28 min | $14.55 ($16.11) | 0 | 5/5 (5/5) | 6/7 (5/7) | PAY-3 found (misti + TON-45, P3); BCJ-5 still missed: TON-44 ran but checked only the master's state ("donation"); PAY-1 and PAY-2 one level lower than baseline |
| ton-2 TON multisig v2 | 29 min | $17.11 ($10.29) | 1 | 2/3 (2/3) | 4/5 (4/5) | MSIG-7 near miss: self-proposer candidate raised and PoC'd, then merged into SEC-001 without the approve/restore path; MSIG-6 severity fixed |
| wallet-1 Rabby (2025) | 33 min | $25.69 ($23.26) | 0 | — | 1/2 (2/2) | LA25-B (7702 revoke nonce race) missed: revoke flow mapped, but only speed-up and retry variants filed |
| wallet-2 cait-sith | 29 min | $16.63 ($13.55) | 4 | 3/3 (3/3) | 6/6 (4/6) | TOB-3 P3 → P1 (reuse rule), TOB-2 and TOB-8 found; TOB-1 and TOB-8 one level high |

Tuning totals (baseline → v2): Move C+H 5.5/6 → 6/6, C+H+M 13.5/15 → 13.5/15; TON C+H 7/8 → 7/8, C+H+M 9/12 → 10/12; wallet C+H 3/3 → 3/3, C+H+M 6/8 → 7/8. One false extra P1 (aptos-2), as in baseline. The non-key P0/P1 of wallet-1 and wallet-2 were not checked in code this round (same classes as the baseline extras).

## Open items
- **Severity accuracy**: measure it again after the changes below, on tuning targets first, then on holdouts.
- **wallet-4**: four client/mobile items are rated one or two levels low in every run. A mobile-wallet tuning target is needed to find which rule or default holds them down.
- **ton-4**: two Mediums were missed in all runs.
- **wallet-1 LA25-B**: a regression on a tuning target, seen in a single run.

## Changes made after these runs (not measured)
- **Severity rules (`severity.md`)**:
  - Added an order of application: trust model, then ceilings and caps, then floors. A floor applies only to the case it names and raises a level at most to the level it names.
  - The operator-price-input floor is now a centralization exception limited to routinely posted, unbounded inputs, capped at P2. This removes the contradiction with "owner can set fee rates → P3".
  - The "control off for every user" rule excludes admin-only switches and caller-only protections.
- **sec-audit Step 4 severity self-check**:
  - New item 10: any finding rated above its item's default must name the rule that raises it and check that rule's exclusions. Otherwise it returns to the default.
  - A PoC that disproves the strongest impact does not close a candidate. The item's canonical sequence must be run and weaker impacts filed (a DoS from the revert, a guard bypass) before merging. Contradicting views of one mechanism within a run must be resolved (ton-2 MSIG-7, aptos-2 M-01).
- **Item defaults**: reviewed the new and changed items against the severity of their sources; defaults set at the worst case were lowered and the higher level moved into the item's condition.
- **TON-44**: follow the notification to every handler that pays out or settles. "Donation only" holds only when no downstream handler acts on the transfer (ton-1 BCJ-5).

## Holdout miss classification (blind, counts only)
A separate agent classified every MISS and PARTIAL across the 24 holdout runs from each run's internal report; the lead saw counts only.

| Category | Baseline (22 cases) | v2 (20 cases) |
|---|---|---|
| A never surfaced | 3 | 4 |
| B surfaced, then dismissed | 10 | 6 |
| C surfaced, then merged or left in a table | 1 | 2 |
| D right location, root cause incomplete | 8 | 8 |

- 13 of 16 wrong dismissals cite an existing protection ("already protected"); none cite self-harm, admin trust, a failed PoC or low impact.
- No missed issue sat in a module that no perspective covered.
- Union of the two runs per target (C+H+M): baseline 22/29, v2 23/29, against a single-run mean of 20.5 for v2.

## Recall changes made after the classification (not measured)
- sec-audit Step 4: "already protected" dismissals must show the protection's line, the call chain proving it runs on this attack path, and that it rejects the attacker's whole range; a fresh dismissal-review sub-agent re-checks every dismissal, merge and table-only anomaly and reopens weak ones (targets B and C).
- sec-audit Step 4: P0–P2 findings state the broken invariant, every entry point that reaches the faulty state and the trigger condition, and the fix must cover all of them (targets D).
- Step 3b: a Medium sweep sub-agent asks four fixed questions (boundaries, rounding, state machine, docs vs code) of every state-changing function (targets A).
- `--thorough`: two independent perspective sets with the union of their candidates (about 1.6–1.8× cost, off by default).
- Next round: four holdouts per pack; with 29 key items a change under about 10% is inside run-to-run spread.
