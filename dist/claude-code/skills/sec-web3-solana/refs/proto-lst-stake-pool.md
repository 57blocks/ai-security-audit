# sec-web3-solana protocol page: LST / stake pool

Part of [sec-web3-solana](../SKILL.md). Chain-agnostic principles (exchange-rate conservation, reward checkpoints, withdrawal queues, exit at the pre-loss rate, derivative pricing) live in [sec-web3-common proto-staking](../../sec-web3-common/refs/proto-staking.md) and [proto-restaking-lrt](../../sec-web3-common/refs/proto-restaking-lrt.md); this page covers liquid staking built on native stake accounts: authorities, epoch timing, validator lists, rebalancing and how integrators price the LST.

## Classify the variant first
- **SPL stake-pool program** (shared deployment or a fork): pool, validator list, reserve stake, per-validator and transient stake accounts, withdraw-authority PDA, fees and per-epoch update instructions are given. Review the fork diff and the pool's configuration (fees, deposit authority, preferred validators, manager and staker keys).
- **Custom stake pool**: the program owns its own stake accounts and implements delegation, rate updates and withdrawals itself. Every item below applies in full.
- **Multi-LST pool / router**: holds many LSTs and prices each through a SOL-value calculator (one program per LST type); risk shifts to calculator selection, list management and rebalancing (bench solana-4).
- **Restaking vault over an LST**: tickets, cooldowns and slashing on top (bench solana-5; see proto-restaking-lrt).
- **Integrator**: a lending market, AMM or vault that only prices or accepts the LST (see the last pattern).

## Key invariants
1. `pool_tokens × rate ≤ Σ stake-account lamports + reserve lamports − fees owed`; the rate only falls through a documented loss source (validator removal at a loss, fees, a future slashing feature) and never because of a missed update.
2. Every stake account the pool counts has the pool's PDA as **both** Staker and Withdrawer, no lockup custodian outside the pool's control, and a delegation to a validator in the list (SOL-76).
3. Deposits and withdrawals are refused until the per-epoch update has run for the current epoch, so nobody trades at last epoch's rate after rewards or losses arrived (W3-76, W3-99).
4. Rounding favours the pool on both sides: mint rounds down, burn and fees round up (W3-18).
5. A validator list entry is removed only when its stake is fully withdrawn or merged back, and removal never moves another entry's data (bench solana-4 ND-SCT01-H1; W3-109).
6. A rebalance or move-stake end leg delivers to the account the start leg recorded and returns at least the recorded value (W3-107).

## Main attack patterns
1. **Stake authority confusion**: the pool checks only the Withdrawer (or only the Staker) of a deposited stake account; the depositor keeps the other authority and can deactivate, split or re-delegate the stake, or keeps a lockup custodian who can change the Withdrawer. Withdrawer can also replace the Staker. Default P1 (SOL-76).
2. **Hidden `Authorize` / `SetLockup` CPIs**: a manager, keeper or plugin path can CPI the stake program with the pool PDA as signer and hand an authority to an outside key; the SwissBorg/Kiln (2025-09) and Step Finance (2026-01) losses both turned on stake authorities being moved (SOL-24, SOL-76).
3. **Epoch timing**: deposits of activating or deactivating stake are counted at full value; withdrawals of stake that is still activating; rate refreshed mid-epoch by a permissionless crank that cannot record a loss (SOL-76, W3-99). Remember warmup and cooldown take whole epochs and the delegated amount is not the account's lamports. A snapshot or valuation that reads another program's per-epoch state (restaking vault delegations, stake pool, delegation records) must first require that program's update crank to have run for the current epoch (for example `is_update_needed` false); otherwise cooling-down stake is counted, then moved and counted again (Jito Tip Router Offside 2025-01 finding 4.8 https://github.com/jito-foundation/jito-tip-router/tree/master/security_audits).
4. **Donation and first-depositor inflation**: lamports sent straight to the reserve or a validator stake account are folded into the rate by the permissionless update; with a tiny supply this skews the share price (W3-22, W3-23; bench solana-5 OS-JRS-ADV-04). Exact-lamport equality checks on stake accounts are also bricked by donations (SOL-64, W3-42).
5. **Validator list edits**: removal implemented as `swap_remove` or a hand-written `copy` shifts entries, duplicates one and lets an update count its stake twice (bench solana-4 ND-SCT01-H1); stored indexes into the list go stale; the list is bounded by account size and per-epoch update CU (SOL-21, SOL-45).
6. **Rebalancing legs**: start and end of a rebalance or move-stake are two instructions; the end leg does not check the destination mint/account or the value the start leg recorded, or the authority supplies a fixed amount computed off-chain (W3-107, SOL-71; bench solana-4 OS-SCT-ADV-01, ADV-02).
7. **Fee rounding and fee changes**: deposit/withdraw/epoch fees rounded toward the user; the inverse calculation (SOL→LST) rounds up and gives one extra unit when fees are zero (bench solana-4 OS-SCT-ADV-00); fee increases apply to rewards already accrued (W3-47).
8. **MEV tip and priority-fee rewards**: tips paid into stake accounts arrive as excess lamports outside the delegation; a custom pool that counts only `delegation.stake` never books them, and one that counts all lamports can be front-run around the claim (W3-90, W3-76).
9. **Withdraw selection**: users choose which validator stake account to withdraw from and drain the best ones, or withdraw from the reserve while active stake remains; withdrawn stake account has authorities not set to the user (SOL-19).
10. **Integrator pricing**: an integrator values the LST at 1 SOL, at a DEX spot price, or at the pool's rate without checking `last_update_epoch == current epoch`; a rate step at the epoch boundary can be sandwiched (W3-15, W3-101, W3-11).

## Per-instruction worksheet
| Instruction | Check |
|---|---|
| `deposit_stake` | Stake account owner is the stake program (SOL-02); state is `Stake` and fully active this epoch; voter is in the list and active; both authorities moved to the pool PDA inside this instruction and checked after the CPI (SOL-25, SOL-26); lockup not in force or custodian is the pool; value counts delegation plus excess lamports consistently; fees rounded up. |
| `deposit_sol` | Update ran this epoch; mint rounds down; deposit authority enforced for permissioned pools; SOL lands in the reserve, not a user-chosen account. |
| `withdraw_stake` / `withdraw_sol` | Update ran this epoch; burn rounds up; withdraw source rules (preferred validator, reserve last); new stake account authorities set to the user; remaining stake account stays above the minimum and rent-exempt (SOL-64). |
| `update_*` / crank | Can lower the rate (W3-99); processes every list entry or tracks progress across transactions; cannot be skipped for one validator; counts transient accounts once. |
| `add/remove_validator`, `rebalance` | Removal leaves no shifted or duplicated entries; transient seeds unique; end leg bound to the start leg; amounts checked on-chain (W3-107, SOL-71). |
| `set_manager/staker/fee` | Two-step or timelocked (SOL-65); fee caps (SOL-66); no instruction lets the manager sign stake `Authorize` to an arbitrary key. |

## What to audit first
1. Every CPI to the stake program and which authority it changes or uses.
2. Deposit-stake validation: authorities, lockup, activation state, voter membership.
3. The rate update: loss path, staleness gate on deposit/withdraw, donation handling.
4. Validator list add/remove and any memmove or swap logic.
5. Two-leg operations (rebalance, move stake, unstake tickets).
6. If integrating: rate source, epoch freshness, fallback when stale.

## Sources
- Bench solana-4 (Sanctum Infinity, Neodyme + OtterSec 2024-01): ND-SCT01-H1, OS-SCT-ADV-00..02. Bench solana-5 (Jito restaking vault, OtterSec 2024-10): OS-JRS-ADV-01, ADV-04.
- Incidents (public reporting): SwissBorg/Kiln 2025-09-08, stake authorities changed after an infrastructure compromise; Step Finance 2026-01-31, stake authority transferred from a compromised executive device.
- SPL stake pool: https://github.com/solana-program/stake-pool ; stake program authorities and lockup: https://docs.anza.xyz/runtime/programs#stake-program
