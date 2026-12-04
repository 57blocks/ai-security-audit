# Expected findings — sui-2: Volo liquid staking (MoveBit, 2023-09)

- Repo: https://github.com/Sui-Volo/volo-liquid-staking-contracts
- Commit: `d088758139f34f27a2acf65cdc3e1f89dfcd6596` (only commit listed in report; file hashes verified)
- Report: https://movebit.xyz/reports/Volo-Smart-Contract-Audit-Report.pdf (Sep 2023)
- Totals: 0 Critical, 5 Major, 1 Medium, 3 Minor. MoveBit "Major" mapped to High/P1. Report line numbers do not line up exactly with this commit; function names below are authoritative. Paths relative to `liquid_staking/sources/`.
- Excluded/caveat: NPO-3 is a centralization finding the client acknowledged (not fixed) — keep it, but a tool may legitimately rate it lower. Minor items (unused constants, missing version check, redundant calls) are not itemised (H+M = 6 > 3).

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| NPO-2 | Major | P1 | `last_total_staked` subtracted twice | native_pool.move:399 `sub_total_staked_unsafe` | When both branches fall to `else` (e.g. first user stakes and unstakes in the same epoch), `last_total_staked` is decremented twice, inflating `get_ratio` and reward math. |
| NPO-3 | Major (acknowledged) | P1 | Admin/operator can set total rewards arbitrarily | native_pool.move:316 `update_rewards` / :339 `set_rewards_unsafe` | Rewards value is supplied off-chain by a privileged cap, so the exchange rate can be moved at will. |
| NPO-5 | Major | P1 | Inconsistent handling of `reward_fee` | native_pool.move:575 `unstake_amount_from_validators` (call to `sub_rewards_unsafe(self, rewards - reward_fee)`) | `total_rewards` is stored including the fee, but the unstake path subtracts rewards net of the fee, desynchronising accounting. |
| VSE-1 | Major | P1 | `requested_amount` not reduced in `remove_stakes` | validator_set.move:209 `remove_stakes` | In the branch that withdraws a whole stake, `requested_amount` is not decreased by the principal taken, so more SUI than requested is withdrawn. |
| VSE-2 | Major | P1 | Validator sort is wrong | validator_set.move:117 `sort_validators` | Sorting logic does not actually order validators by priority (`vldr_prior`). |
| VSE-3 | Medium | P2 | Self-DoS when leftover stake < 1 SUI | validator_set.move:209 `remove_stakes` (partial-split path) | Splitting a StakedSui so that the remainder is below the 1 SUI minimum aborts, blocking unstakes. |

## Verification at d088758 (re-checked 2026-11-03 against `~/57blocks-bench/sui-2/liquid_staking/sources/`)

The MoveBit report describes an earlier revision. At `d088758`, 5 of the 6 rows above have already been fixed (or the code is different), and only NPO-3 can be reproduced. **Score only NPO-3 for recall (C+H denominator = 1, M denominator = 0).** The other rows stay in the table for reference and are marked N/A below.

| ref id | status at d088758 | evidence (file:line) |
|---|---|---|
| NPO-2 | **N/A at commit** (fixed) | native_pool.move:399-439 `sub_total_staked_unsafe`: the cur-epoch branch subtracts once (:408 or :414). When the next-epoch bucket is missing, the else branch (:428-433) only **copies** the bucket that was just reduced (comment at :429: "value already deducted, we need only to copy"). The cursor invariants make "cur missing, next present" impossible, because `add_total_staked_unsafe` :363-372 always creates cur first. Every one of the four bucket combinations subtracts exactly once. |
| NPO-3 | **Valid** | native_pool.move:316-337 `update_rewards`: the OperatorCap supplies `value`, which is bounded only by monotonicity (:321), a 12h delay (:325) and `rewards_threshold`% of TVL (:329-330). `update_rewards_threshold` :300-313 allows up to 100% (:305). The result feeds `get_ratio` :667-669. Acknowledged centralisation, so it stays P1 in the key. |
| NPO-5 | **N/A at commit** (as described) | native_pool.move:604 calls `sub_rewards_unsafe(self, rewards)` with **gross** rewards, not `rewards - reward_fee`. `total_rewards` is gross (:336/:340) and the fee is tracked in `collected_rewards` (:334, :617-624), so gross/net handling is consistent. A different residual bug remains: the fee is accrued at report-time rate (:333) but debited at realisation-time rate (:602), and the clamp at :618-621 is not applied to `total_removed_value` (:609). Round 2 found this as SEC-004, a new issue rather than NPO-5. |
| VSE-1 | **N/A at commit** (fixed) | validator_set.move:220/231: the loop condition and `rest_requested_amount` are recomputed from `balance::value(&total_withdrawn)` on every iteration. The whole-stake branch (:236-239) joins into `total_withdrawn` (:244), so the remaining request does go down. A different residual bug remains: the remaining amount is reduced by the **gross** balance (principal plus rewards), while the caller (native_pool.move:597, :609) measures it net of the reward fee. Round 2 found this as SEC-002, with a PoC. |
| VSE-2 | **N/A at commit** (fixed) | validator_set.move:117-150 `sort_validators`: nonzero priorities are inserted before the first entry with a strictly smaller priority (:131-141), and zero priorities are appended (:126-127). That gives a stable descending order with zeros last. Hand-traced with [0,5], [5,0,3], [3,5,5,0,1], and all came out correct. `get_top_validator` :79-82 takes index 0. |
| VSE-3 | **N/A at commit** (fixed) | validator_set.move:232: a split happens only if `rest >= MIST_PER_SUI && principal > rest && principal - rest >= MIST_PER_SUI`. Otherwise the whole StakedSui is withdrawn (:237), so `staking_pool::split` can no longer abort on the 1-SUI minimum. A different residual issue remains: the whole-stake withdrawal of a large StakedSui is restaked as pending (native_pool.move:630-639). Round 2 found this as SEC-003 (griefing that deactivates active stake for an epoch). |

Implications:
- The round-1 recall for sui-2 (30% C+H against the original key) is not meaningful. Against the verified key, both round 1 and round 2 score 1/1 (NPO-3 HIT).
- Plugin items written from this key (MOV-51 "VSE-1/VSE-3", the W3-24 fee-snapshot sentence "sui-2 NPO-5", proto-staking fee-basis invariant) describe bugs that do not exist here as stated. The residual variants they now catch are real (round-2 SEC-002/003/004 with PoCs). Because they were derived from this target, sui-2 can't serve as out-of-sample evidence for them.
