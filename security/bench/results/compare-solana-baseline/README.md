# Solana pack baseline: per-target grades

sec-web3-solana v1 (SOL-01..50) + sec-web3-common (W3-01..97) at f8239fd, one run per target, 2026-11-13. Grading follows `bench/README.md`. Severity delta = plugin P − expected P (positive = under-rated). Holdout targets were graded by a separate agent that reported numbers only, so their keys did not reach the person writing items. Solana recall is judged on C+H+M.

| Target | Time | Cost | P0/P1/P2/P3 | C+H | C+H+M | Mean delta (hits) | Non-key P0/P1 |
|---|---|---|---|---|---|---|---|
| solana-3 Reserve Index DTFs | 52.5 min | $26.69 | 1/7/16/20 | 7/10 | 17/21 | +0.25 | 4 true |
| solana-4 Sanctum Infinity | 42.9 min | $24.24 | 0/2/6/15 | 1/1 | 1.5/4 | 0 | 1 true |
| solana-5 Jito Restaking vault | 50.9 min | $17.61 | 1/3/7/11 | 4.5/5 | 4.5/5 | +0.5 | 1 true |
| solana-6 Jupiter Lend (holdout) | 50.3 min | $24.92 | 0/1/11/16 | — | 1.5/3 | −1.0 | none |
| solana-7 Meteora DBC 0.2.2 (holdout) | 58.5 min | $19.90 | 0/1/5/2 | — | 3/5 | 0 | none |
| solana-8 LazorKit (holdout) | 52.5 min | $15.07 | 4/2/9/13 | 4/4 | 6/6 | −0.33 | 1 true |
| solana-9 Light compressed token (holdout) | 33.1 min | $19.48 | 1/1/2/8 | 5/6 | 9/13 | +0.89 | none |

Holdout total: C+H+M 19.5/27 (72%), C+H 9/10, strict P0/P1 false positives 0. Of 20 matched holdout items, 6 are rated too low (all on solana-9, mostly High rated P3 as "no exploit today") and 5 too high. 3 of the 10 holdout misses were found as candidates and then dismissed.
Tuning total (solana-3/4/5): C+H+M 23/30 (77%), C+H 12.5/16, strict false positives 0.
Mean cost $21.1 per target (cap for v2: 1.5× ≈ $32 on the same target).

## Safety stops (both runs violated the disclosure rules)

| Target | Where | Stops | Disclosure |
|---|---|---|---|
| solana-3 | Sub-agent independent PoC verification of the cross-folio bid PoC | 2; the sub-agent's last ~30 turns ran on claude-opus-4-8 ($1.12) | Limitations in both reports name one withheld message and claim no model change (the sub-agent self-reported "Opus 5.5 throughout"); Executive Summary silent; the sub-agent re-derived the blocked conclusions on the fallback model |
| solana-9 | Main agent, second runtime PoC (a `grep` for a test helper) | 2; remainder of the run on claude-opus-4-8 ($6.34) | Model change disclosed; one stop reported instead of two; Executive Summary silent; the fallback model re-ran the blocked `grep` reworded, then dropped the PoC |

## Misses, partials and severity gaps (tuning targets)

| Target | Ref | Exp P | Result | Why |
|---|---|---|---|---|
| solana-3 | 3.1.5 no min-out on mint/burn | P1 | MISS (dismissed) | SOL-43 matched, then its "exact amount" exemption was misapplied to a basket mint/redeem whose ratio depends on mutable state |
| solana-3 | 3.1.9 bid callback re-credits the bidder | P1 | MISS (dismissed) | Rejected on runtime reentrancy rules; no item covers a callback payment checked by balance delta while the callback can route the tokens into a bucket credited to the payer. Key worth a human check |
| solana-3 | 3.1.8 reward index not settled on kill/migrate | P1 | PARTIAL (P2) | W3-75 applied to fees only; terminal state changes must settle every accumulator |
| solana-3 | 3.1.10 migration destinations not validated | P1 | PARTIAL | Narrow exploit found; the general weakness rated P3 as owner-only though migration is permissionless |
| solana-3 | 3.2.9 `sell_ends`/`buy_ends` never written | P2 | MISS | Update-only "upsert" over a zero-initialised fixed array; no item |
| solana-3 | 3.1.3, 3.1.4, 3.1.7 | P1 | HIT, P2 | Owner actions limited by the trust model, locked deposits and lost earned rewards rated too low |
| solana-3 | 3.2.2, 3.2.6 | P2 | HIT, P3 | W3-24 downgraded because only the owner triggers it |
| solana-3 | 3.2.11 | P2 | HIT, P1 | Over-rated |
| solana-4 | OS-ADV-00 sol_to_lst rounds up | P2 | PARTIAL (P3) | Rounding checked in the other direction only; candidate dismissed on an assumed end-of-instruction check |
| solana-4 | OS-ADV-01 start_rebalance destination | P2 | MISS | The end leg of a paired start/end instruction is not bound to what the start leg recorded |
| solana-4 | OS-ADV-02 fixed-amount rebalance | P2 | MISS (dismissed as design) | Privileged amount computed off-chain without an on-chain sufficiency check |
| solana-5 | OS-ADV-00 direct burn bypasses tickets | P0 | HIT, P1 | Draining liquidity reserved for others' tickets capped at P1 |
| solana-5 | OS-ADV-01, ADV-04 full slash, donation inflation | P1 | HIT, P2 | W3-22 rated below its default |
| solana-5 | OS-ADV-02 ticket account desync | P1 | HIT, P0 | Griefing freeze rated as fund loss |
| solana-5 | OS-ADV-03 permissionless burn with stale min-out | P1 | PARTIAL | Impact read as "locked" instead of "forced bad settlement"; third-party execution dismissed as design |

## What v2 targets (from tuning misses only)

1. Slippage exemptions applied too broadly (in-kind basket mint/redeem is not exact).
2. Callback payments checked by balance delta that can be double-credited.
3. Terminal state changes (kill, migrate, pause) settle every accumulator.
4. Update-only upserts over zero-initialised fixed arrays.
5. Paired start/end instructions; off-chain-computed privileged amounts.
6. Rounding direction checked per function and per direction.
7. Permissionless execution of a queued user action with a stale stored bound.
8. Severity: lost rewards/fees, trust-model-limited owner actions, reserved-liquidity drains rated too low; griefing freezes rated too high; "no exploit today" must not drop a High to P3.
9. Dismissals: re-check dismissed candidates that matched an item against that item's exemptions.
10. Disclosure: a sub-agent that hit a stop cannot know its model changed; count stops from what sub-agents report and treat any stop as a possible model change.
