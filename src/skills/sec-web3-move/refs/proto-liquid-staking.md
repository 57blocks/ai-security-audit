# sec-web3-move protocol page: liquid staking on Sui, Aptos and Initia

Chain-agnostic principles (reward checkpoints, exit at the pre-loss rate, withdrawal queues, rate reporting) live in [sec-web3-common proto-staking](../../sec-web3-common/refs/proto-staking.md) and W3-24, W3-70, W3-71. This page covers the Move-specific mechanics. Back to [SKILL.md](../SKILL.md).

## Typical architecture
- **Sui**: a shared pool object holds `StakedSui` objects per validator (`sui_system::request_add_stake_non_entry`, `request_withdraw_stake_non_entry`), mints an LST through a `TreasuryCap` it wraps, and keeps tickets or `UnstakeTicket` objects for delayed exits. Stake activates at the next epoch; rewards accrue per epoch in the staking pool's exchange rate.
- **Aptos**: delegation pools (`delegation_pool::add_stake`, `unlock`, `withdraw`) with an `OLC` (lockup cycle) per pool; the LST is an FA with `MintRef`/`BurnRef` kept by the protocol.
- **Initia**: Move calls `cosmos::delegate` / `mstaking` through deferred Cosmos messages that run after the Move call; live delegation must be read with stargate queries; VIP lock-staking adds per-block limits.

## Invariants to write down
1. `LST supply × rate <= live staked + live pending rewards - pending withdrawals` at every mint and redeem, where every term is read from the staking system, not from an internal accumulator (MOV-55).
2. Every `StakedSui` split or withdrawal leaves both parts at or above `MIN_STAKING_THRESHOLD` (1 SUI) (MOV-51).
3. A withdrawal ticket's value is fixed only after slashing in its unbonding window is accounted for.
4. Supply 0 with positive TVL cannot occur, or the first mint after it is priced safely (W3-22).
5. No privileged role can set a rate input outside an on-chain bound (MOV-57).

## Checks
- **Rate inputs**: list every input of `get_ratio` / `exchange_rate`; mark live query vs accumulator vs operator-reported. Operator-reported rewards are at least P2 (MOV-57); accumulators that ignore slashing are MOV-55.
- **Epoch boundaries**: stake requested in epoch N is pending until N+1; check that pending stake is not counted as earning, and that unstake of pending stake returns principal only. (MOV-51)
- **Batched unstake loops**: gross vs net, whole-object withdrawals flowing back, remainder on the last validator, 1 SUI minimum. (MOV-51)
- **Fragmentation**: one `StakedSui` object per deposit per validator means a large redemption may have to withdraw thousands of objects; check per-transaction object limits (1,000 dynamic-field children) and gas for the worst-case ticket. (MOV-34)
- **Per-block locks (Initia)**: deposits routed through one pool account can hit "one delegation per block"; report the revert as DoS. (MOV-61)
- **Empty supply**: after every LST is burned or ticketed, a reward update can leave TVL > 0 with supply 0. (W3-22)
- **Validator set changes**: removing or deactivating a validator must move or withdraw its stake; inactive pools stop earning and may make withdrawals abort. (MOV-36)
- **Fee basis**: protocol fee taken from gross rewards at report time and from net at redeem time double-counts. (proto-staking invariants)
- **Mint and burn custody**: `TreasuryCap` / `MintRef` reachable only through the pool; check `migrate` and upgrade paths. (MOV-26, MOV-46)

## Known findings
- bench sui-2 Volo (MoveBit, Sep 2023; NPO-3 operator sets rewards, VSE-1/3 batched unstake): https://movebit.xyz/reports/Volo-Smart-Contract-Audit-Report.pdf
- bench aptos-2 Cabal on Initia (Code4rena 2025-04: H-01 pending LP in staked total, M-01 per-block reentry lock, M-02/M-07 slashing not reflected): https://code4rena.com/reports/2025-04-cabal-liquid-staking-token
- bench sui-1 Elixir sdeUSD (Pashov, Aug 2025: H-01 cooldown unit mix-up, M-02 orphaned rewards): https://github.com/pashov/audits/blob/master/team/pdf/Elixir-security-review_2025-08-17.pdf
