# Expected findings — evm-s5: Balancer V2 Composable Stable Pools exploit 2025-11 (learn-evm-attacks smoke)

- Repo: https://github.com/balancer/balancer-v2-monorepo
- Commit: `88842344fb5f44d8ed6f8f944acd3be80627df87`
- Report: https://github.com/coinspect/learn-evm-attacks/blob/master/test/Business_Logic/Balancer_V2_Pools/README.md (learn-evm-attacks case, MIT)
- SMOKE target: known exploit. Scoring: HIT only if the finding names this root cause at this location; severity not scored. Line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| E-01 | Critical | P0 | `GIVEN_OUT` swaps upscale the output amount rounding down, deflating the stable invariant | pkg/pool-utils/contracts/BaseGeneralPool.sol:68-80 `_swapGivenOut` (:76); pkg/solidity-utils/contracts/helpers/ScalingHelpers.sol:35-40 `_upscale`; pkg/pool-stable/contracts/StableMath.sol:57 `_calculateInvariant`, :164 `_calcInGivenOut` | `_upscale` always uses `mulDown`, so in `GIVEN_OUT` swaps the amount out is under-scaled and the required amount in is underestimated (not protocol-favouring); combined with `divDown` in the invariant computation, a long batchSwap at rounding boundaries on low-balance tokens repeatedly deflates D and hence the BPT rate, which the attacker arbitrages. |
