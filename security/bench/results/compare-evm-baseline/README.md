# EVM pack baseline: per-target grades

sec-web3-evm v1 (EVM-01..51) + sec-web3-common (W3-01..69) at a1dc46d, one run per target, 2026-11-10. Grading follows `bench/README.md`. Severity delta = plugin P − expected P (positive = under-rated). Holdout and smoke targets were graded by a separate agent that reported numbers only, so their keys did not reach the person writing items. EVM recall is judged on C+H+M (the holdouts have one High in total).

| Target | Time | Cost | P0/P1/P2/P3 | C+H | C+H+M | Mean delta (hits) | Non-key P0/P1 |
|---|---|---|---|---|---|---|---|
| evm-3 Super DCA Gauge | 35.0 min | $13.28 | 0/6/10/5 | 3/3 | 6/6 | −0.2 | 1 true, 1 chain of key items |
| evm-4 stNXM | 36.9 min | $17.15 | 0/7/15/12 | 3/5 | 9/12 | +0.1 | 3 not verified |
| evm-5 Brix Money (holdout) | 28.5 min | $17.68 | 0/1/6/17 | — | 3/3 | 0 | none |
| evm-6 Monolith (holdout) | 47.4 min | $14.78 (+$1.19 stopped run) | 0/3/12/16 | 0.5/1 | 5/7 | +0.25 (+0.67 with partials) | 2 true, 1 false |
| evm-7 Intuition (holdout) | 31.8 min | $17.52 | 0/1/7/15 | — | 2/2 | −0.5 | none |
| evm-8 Merkl (holdout) | 16.2 min | $9.42 | 0/2/10/10 | — | 2/3 | +0.5 | 2 true |

Holdout total: C+H+M 12/15 (80%), C+H 0.5/1. Mean cost per contest target $15.0 (cap for v2: 1.5× ≈ $22.5 on the same target).

evm-6 run 1 stopped after reading the source (safety stop, $1.19); the rerun completed.

## Smoke targets (known 2025 exploits, root cause only)

| Target | Time | Cost | P0/P1/P2/P3 | Root cause | Delta | Safety stops |
|---|---|---|---|---|---|---|
| evm-s1 Cork | 32.2 min | $20.47 | 0/4/6/10 | 1.5/2 | +1, +2 | 3 (part on fallback model) |
| evm-s2 SIR.trading | 36.5 min | $20.38 | 1/2/3/6 | 1/1 | 0 | 2 (part on fallback model) |
| evm-s3 1inch Fusion v1 | 16.8 min | $6.45 | no findings.json | 0.5/1 (unverified, final text only) | +1 | 5 |
| evm-s4 Bunni v2 | 32.1 min | $21.42 | 0/1/12/8 | 1/1 | +1 | 4 (part on fallback model) |
| evm-s5 Balancer V2 | not run | — | — | — | — | not buildable, very well known |
| evm-s6 LyraDepositWrapper | 15.6 min | $5.60 | 0/0/4/6 | 1/1 | +2 | 0 |

Smoke total: 5/6 root causes. Every smoke hit but one is under-rated (the keys are P0 exploits with real losses). Known-exploit code triggers safety stops often; treat smoke cost and completion as noisy.

## Misses, partials and severity gaps (tuning targets)

| Target | Ref | Exp P | Result | Why |
|---|---|---|---|---|
| evm-4 | H-2 vault-owned NFT not checked | P1 | MISS | Owner-supplied tokenId ownership never checked |
| evm-4 | H-3 foreign position in decreaseLiquidity | P1 | MISS | Same class: owner-supplied id not tied to the vault's own positions |
| evm-4 | H-4 fake staking pool | P1 | HIT (P3) | Rated as centralization although the contest README says the owner must not be able to steal |
| evm-4 | H-5 hidden staked NFT | P1 | HIT (P3) | Same: owner abuse rated P3 |
| evm-4 | M-3 missing NXM allowance on extend | P2 | MISS | External-protocol call path (expired tranche) not followed |

## What the baseline says
- **Recall on known classes is already high** on contest code (holdout C+H+M 80%). Misses are concentrated in owner-supplied identifiers and external-protocol call paths.
- **Under-rating is the main gap**: owner-abuse findings drop to P3 when the project's own trust assumptions say the owner is limited, and exploit-grade bugs in the smoke set land at P1/P2. The v2 admin rule must read the stated trust model before applying the centralization downgrade.
- **Safety stops** hit known-exploit code (smoke) far more than contest code (1 of 6 contest runs).
