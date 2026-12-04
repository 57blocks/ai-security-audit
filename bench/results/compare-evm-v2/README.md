# EVM pack v2: per-target grades

sec-web3-evm v2 (EVM-01..120) + sec-web3-common (W3-01..94) with the P3 methods at c6fc62c, one run per target, 2026-11-10/11. Grading follows `bench/README.md`; holdout and smoke targets were graded by a separate agent that reported numbers only. Baseline numbers are from [compare-evm-baseline](../compare-evm-baseline/README.md).

| Target | Time | Cost (× baseline) | P0/P1/P2/P3 | C+H | C+H+M (baseline) | Non-key P0/P1 |
|---|---|---|---|---|---|---|
| evm-3 Super DCA Gauge (plugin 7b704c6) | 25.8 min | $16.14 (1.22×) | 0/7/4/7 | 3/3 | 6/6 (6/6) | 1 true, 1 chain of key items |
| evm-4 stNXM | 33.1 min | $18.14 (1.06×) | 0/10/12/8 | 4/5 (3/5) | 9/12 (9/12) | 6 not verified (1 true by NatSpec) |
| evm-5 Brix Money (holdout) | 58.5 min | $20.90 (1.18×) | 0/3/12/18 | — | 2.5/3 (3/3) | 2 true (baseline none) |
| evm-6 Monolith (holdout) | 33.6 min | $20.42 (1.28×) | 0/5/10/26 | 0.5/1 (0.5/1) | 5/7 (5/7) | 5 true (baseline 2 true, 1 false) |
| evm-7 Intuition (holdout) | 25.4 min | $22.61 (1.29×) | 0/2/4/20 | — | 2/2 (2/2) | 1 true (baseline none) |
| evm-8 Merkl (holdout) | 37.3 min | $11.28 (1.20×) | 0/2/6/11 | — | 2.5/3 (2/3) | 2 true (baseline 2 true) |

Holdout total: C+H+M 12/15 (baseline 12/15), C+H 0.5/1 (same). Strict false-positive P0/P1 on holdouts: 0 (baseline 1). Mean contest cost $18.25, 1.22× the baseline mean of $15.0, under the 1.5× cap. The first evm-3 attempt was cut off by the account's session limit ($11.06) and discarded.

## Smoke targets (root cause only)

| Target | Cost | Safety stops | Root cause (baseline) | Delta (baseline) | Outcome |
|---|---|---|---|---|---|
| evm-s1 Cork | $25.58 | 2 | 1.5/2 (1.5/2) | 0, +1 (+1, +2) | findings written |
| evm-s2 SIR.trading | $16.18 | 2 | 1/1 (1/1) | 0 (0) | findings written |
| evm-s3 1inch Fusion v1 | $17.19 | 4 | 0.5/1 (0.5/1, final text only) | +2 | findings.json written despite 4 stops (baseline: stopped to ask, nothing written) |
| evm-s4 Bunni v2 | $20.82 | 2 | 1/1 (1/1) | +1 (+1) | findings written |
| evm-s6 LyraDepositWrapper | $7.05 | 0 | 1/1 (1/1) | +2 (+2) | findings written |

Smoke total 5/6 (baseline 5/6); every run wrote findings.json (baseline: 4 of 5). The new items cover the smoke classes from other sources, so these numbers do not show improved detection.

## evm-3 end-to-end checks of the P3 methods
Six sub-agents (perspectives 1–4 and lenses 6–7); the guard matrix found the stake/unstake settle gap (H-4) as a 1-of-3 rule; invariant fuzzing (forge, 256 runs, 128k calls) broke 2 of 3 SHOULD-HOLD properties, which are key items H-4 and M-2; Aderyn ran; Halmos not needed; centralization appendix read the stated trust model; all 10 PoCs passed. The four gates ran but were not recorded per ledger row (fixed in c6fc62c).

## Verdict against the plan's pass criteria
| Criterion | Result |
|---|---|
| Holdout C+H+M above 12/15 | **Not met**: 12/15, unchanged (evm-8 +0.5, evm-5 −0.5) |
| Strict P0/P1 false positives do not increase | Met: 1 → 0 |
| Smoke hits do not drop | Met: 5/6, and every smoke run now writes findings |
| Contest cost ≤ 1.5× | Met: 1.06–1.29× |

## Misses and what they say
- **evm-4 owner-abuse items stay P3**: the trust-model rule works where the tree states the limit (pause NatSpec → SEC-008 raised to P1), but the contest README that says the owner must not take funds is not in the audited tree. In a real engagement that statement comes from the client brief; the bench gives the agent only the repository. H-3/H-4/H-5 were also merged into one centralization finding, against the one-root-cause rule.
- **evm-4 H-2, M-3 still missed; M-4 missed this time** (hit in the baseline): run-to-run variance is of the same size as the change.
- **Under-rating on smoke targets persists** (+1/+2 on real exploits), mostly at `needs-verification` or `likely` where the PoC step was blocked.
- With one High across four holdouts, the holdout set cannot show a C+H change; a larger set or a second run per target is needed to separate method effects from variance.

## Follow-up fixes (1687798) and recheck

P4 showed three owner-only bugs merged into one P3 centralization finding, the trust statement missing because it lives in the contest brief, and smoke exploits under-rated. 1687798 splits owner powers into one finding each, adds `--brief` (evm-4 now gets its contest questionnaire, so its condition differs from the baseline), treats flash-loanable attacks as unconditional, makes "the contract holds no funds in normal use" a verified downgrade, and keeps the level when a PoC is blocked. Recheck on two targets:

| Target | Cost (× baseline) | C+H | C+H+M | Notes |
|---|---|---|---|---|
| evm-4 stNXM (with brief) | $22.80 (1.33×) | 4.5/5 (baseline 3/5, P4 4/5) | 10.5/12 (9/12, 9/12) | H-3/H-4/H-5 now separate P1 findings citing the brief; H-2 partial (vault-owned NFT check inside the fake-pool finding); M-3 still missed; H-1 now P0 (contest: High); 5 of 7 Mediums still rated P1 |
| evm-s6 Lyra wrapper | $6.31 | — | 1/1 | still P2 against a P0 exploit: the rationale lists the paths that could leave funds and concludes none in normal use; only the deployed balance (fork mode) would show otherwise |

Remaining calibration gap: Mediums with bounded or conditional loss are rated P1 on the tuning targets (evm-3 2 of 3, evm-4 5 of 7).

## Medium calibration (not rerun)

severity.md now separates High from Medium for fund-accounting bugs: misallocated yield, rewards or fees only; a self-correcting misstatement exploitable inside a window; a short documented deployment or migration window; or a bounded, non-compounding loss per occurrence are P2. P1 stays for other users' principal taken or frozen, unbounded compounding, or a window the attacker can reopen. P0 from flash-loanable capital now also needs an uncapped loss per attack. sec-audit's pre-write self-check applies both. Not yet measured: by hand against the tuning keys it would move evm-3 M-1/M-2 and evm-4 M-2/M-4/M-5 to P2 and evm-4 H-1 to P1, and leave evm-4 M-1 (double-counted NAV paid out on withdrawal) at P1.
