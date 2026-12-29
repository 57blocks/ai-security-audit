# Security Audit Report — Walrus Move contracts

**Prepared by** 57Blocks · **For**  · **Date** 2026-12-29 · **Commit** `a45e0124f3c2`

## 1. Summary

Scan level: full. The whole scope was read line by line.

We audited the Walrus Move contracts in walrus/sources (31 files, 5,970 lines: staking pools and committee selection, storage reservation and blob certification, epoch changes and upgrade governance) at commit a45e012. This copy publishes 1 Critical, 6 High, 8 Medium and 5 Low findings. Risk concentrates in staking: withdrawn stake keeps counting toward committee selection, so anyone can take over the committee and the upgrade quorum without locking any WAL (SEC-001); merged withdrawals steal other stakers' rewards (SEC-002); and several unchecked values and stale entries let one node halt every epoch change. Every published Critical and High finding was reproduced by a unit test; the BLS certificate checks, message parsing and capability binding held up. Further findings from this run are withheld from this published copy while they are coordinated with the maintainers: 1 High and 4 Medium.

| Severity | Found | Fixed | Acknowledged | Open | Of which unverified |
|---|---|---|---|---|---|
| Critical (P0) | 1 | 0 | 0 | 1 | 0 |
| High (P1) | 6 | 0 | 0 | 6 | 0 |
| Medium (P2) | 8 | 0 | 0 | 8 | 1 |
| Low (P3) | 5 | 0 | 0 | 5 | 0 |

Fix first:

- **SEC-001** Withdrawn stake is never removed from committee selection, so anyone can capture the committee and the upgrade quorum with no WAL locked (Critical · Verified by test)
- **SEC-002** Joining two withdrawing StakedWal objects keeps the older activation epoch and pays the newer stake rewards it never earned (High · Verified by test)
- **SEC-003** A committee pool whose balance has dropped to zero aborts every epoch change when it receives a reward (High · Verified by test)
- **SEC-004** Registration accepts a commission rate above 100%, which aborts every epoch change once the pool earns rewards (High · Verified by test)
- **SEC-005** An unbounded node-capacity vote overflows the vote calculation and blocks every voting_end (High · Verified by test)
- **SEC-006** A stored deny-list size larger than the shrinking used capacity underflows and aborts every epoch change (High · Verified by test)
- **SEC-008** Node operators can raise commission to 100% with notice equal to the withdrawal delay, so stakers cannot avoid one epoch at the new rate (High · Verified by test)

## 2. Scope and limitations

- Paths in scope: `walrus/sources`
- Commit: `a45e0124f3c2ee5ae9b2934cae06bce2a9c0f3db`
- Out of scope: walrus/tests; wal; wal_exchange; subsidies; testnet-contracts; crates
- Build artifacts: the package was compiled with Sui CLI 1.79.0 against the current mainnet framework in a copy (the pinned testnet-v1.40.1 framework does not run under this CLI); no deployed addresses were given, so no bytecode comparison with a deployment was made.
- Scan level: full. The whole scope was read line by line.
- Coverage: 31 of 31 files read in full (100.0% of in-scope lines); 50 of 50 entry points reviewed; one review shard; 0 files not read in full.
- Methodology: automated analysis (gitleaks, osv-scanner, deps-manifest, suppressions, sui move build --lint, sui move test) + AI-assisted multi-perspective manual review + adversarial verification of every Critical/High finding.
- The audit's working records (coverage, review tables, dismissed candidates) are not published with this example.

### Limitations

- Tools that did not run successfully: osv-scanner.
- 1 findings are traced in code but depend on facts outside the repository and are marked as needing verification: SEC-015.
- Unit tests and PoCs ran in a copy of the package with the Sui framework dependency made implicit (current mainnet framework), because Sui CLI 1.79 cannot run tests against the pinned testnet-v1.40.1 framework; production sources were identical. Framework behaviour differences between the two versions were not examined.
- SEC-001 was demonstrated up to capture of more than two thirds of the committee shards; the subsequent upgrade authorization was traced in code, not executed.
- Off-chain behaviour that some findings depend on (which deny-list sizes honest nodes sign, SEC-006) cannot be seen in this repository.
- Safety-system stops: none seen in the main agent; none reported by sub-agents.

### Invariant tests

Randomized multi-staker sequences on one staking pool (stake, request withdrawal, withdraw, epoch advance with rewards; up to 40 operations each, 500 runs with sui move test --rand-num-iters 500). Properties that held: an epoch advance never aborted while the pool had stake; total paid out never exceeded total staked plus rewards credited to stakers; no withdrawal paid less than its principal. Fuzzing found no counterexample on these honest paths, which does not prove the properties; the join path and tiny-balance states were covered by the dedicated tests behind SEC-002 and SEC-014. Test: security-audit/poc/sec_prop_pool.move.

## 3. System overview and trust model

Assets: WAL staked in per-node pools (principal held in StakedWal objects, accounting in each pool), pool reward and commission balances, storage payments held in a future-accounting ring buffer until paid to the committee at each epoch change, SharedBlob tip-jar funds, Storage and Blob objects. Roles: anyone can register a storage node (receiving a StorageNodeCap) and stake; a quorum (2f+1 shards) of the committee certifies blobs and deny lists and authorizes package upgrades; the holder of the EmergencyUpgradeCap can authorize upgrades alone; the InitCap holder initializes once. External dependencies: the Sui framework (BLS12-381 verification, Clock, dynamic fields) and the WAL coin package in this repository. There are no price oracles; storage and write prices and capacity are voted by the committee, weighted by stake.

## 4. Critical and High findings

### SEC-001 — Withdrawn stake is never removed from committee selection, so anyone can capture the committee and the upgrade quorum with no WAL locked

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| Critical (P0) | Verified by test | Open | Access control / governance capture | `walrus/sources/staking/staking_inner.move:466-482` |

#### Description

**Rule that breaks:** the stake each pool has in the active set (the input to committee selection and shard apportionment) must equal the stake that will actually be locked in the next epoch.

Writers of the active set: only `stake_with_pool` (staking_inner.move:439) and epoch advance for pools that are in the rewards map or newly joined (staking_inner.move:629, 636).

The three exits never touch it: `request_withdraw_stake` (staking_inner.move:446-461), `withdraw_stake` including the one-step early path that returns the full principal when the next committee is not yet selected (staking_inner.move:466-482 -&gt; staking_pool.move:335-337), and the one-step withdrawal for inactive nodes (staking_pool.move:340-355).

The doc comment of `staking::request_withdraw_stake` (staking.move:298-300) says the request removes the amount from the node's stake weight; the code does not.

**Trigger condition:** any time before `voting_end` in an epoch, a caller stakes into a pool and withdraws again (or requests withdrawal). The pool keeps the full amount in the active set. Because the principal comes back immediately, the same coin can be staked into any number of pools in one transaction.

`voting_end` is permissionless (staking_inner.move:206) and `apportionment`/`dhondt` read the stale values (staking_inner.move:513-520). Pools outside the committee are never refreshed at epoch change, so the phantom stake persists until someone stakes into that pool again.

#### Other locations

- `walrus/sources/staking/staking_inner.move:446-461`
- `walrus/sources/staking/staking_inner.move:423-441`
- `walrus/sources/staking/staking_pool.move:335-337`
- `walrus/sources/staking/staking_inner.move:206-232`
- `walrus/sources/upgrade.move:91-144`

#### Impact

An attacker with temporary access to X WAL (its own, or borrowed for one transaction) and k self-registered pools obtains committee weight as if it had locked k\*X WAL, while locking nothing. In the PoC, 3 honest pools with 3,000,000 locked receive 36 of 300 shards and 7 attacker pools with 0 locked receive 264 of 300 shards.

With at least 2f+1 shards the attacker: authorizes an arbitrary package upgrade through `vote_for_upgrade` / `authorize_upgrade` (upgrade.move:91-144), which can then move every WAL held by the System and Staking objects and all pools; signs any blob certificate, deny-list update or invalidation; controls the price and capacity votes; and collects nearly all epoch rewards by keeping 1 unit of real stake in each pool.

It can also evict honest nodes from the 100-slot active set (active_set.move:100-115). Honest stakers who request withdrawal hit the same staleness without any attacker, so committee weight drifts away from real stake over time.

#### Exploit scenario

**Preconditions:** none beyond holding X WAL for the duration of one transaction; registration of pools is permissionless (staking.move:69).

1. Register k storage-node candidates (staking::register_candidate, staking.move:69).
2. In epoch E, before voting_end, in one PTB for each pool i: staking::stake_with_pool(X, pool_i) (staking_inner.move:439 writes X into the active set), then staking::withdraw_stake (staking_pool.move:335-337 returns X because can_withdraw_early holds, staked_wal.move:98-99).
3. Call staking::voting_end (staking.move:245) once the clock allows; the next committee is apportioned from the stale active set.
4. In epoch E+1 the attacker's pools hold &gt;= 2f+1 shards; each pool's governance address calls upgrade::vote_for_upgrade with a malicious digest, then upgrade::authorize_upgrade and commit_upgrade.

**Result:** arbitrary code upgrade of the Walrus package and control of all funds it holds, with no capital at risk.

#### Proof

security-audit/poc/sec_poc_phantom_stake.move (run in security-audit/raw/sui-build/walrus: sui move test sec_poc_phantom). Success criterion written before running: after the attacker withdrew every unit (coin back to 3,000,000), the next committee gives its 7 pools &gt;= 201 of 300 shards; give up after two failed approaches.

**Result:** PASS, attacker 264 shards with 0 WAL locked, honest pools 36 shards with 3,000,000 WAL locked (output in security-audit/poc/sec_poc_phantom_stake.out). The upgrade step (4) is traced in code, not executed.

#### Recommendation

Update the active set on every path that changes the stake expected for the next selection: after `request_withdraw_stake` and after every branch of `withdraw_stake`, write `pool.wal_balance_at_epoch(...)` for the same epoch `stake_with_pool` uses (E+1 before voting_end, E+2 after).

As defence in depth, have `select_committee` recompute each active-set entry from `wal_balance_at_epoch` instead of trusting cached values, and add a test that stake + withdraw in one transaction leaves committee weight unchanged.

```diff
--- a/walrus/sources/staking/staking_inner.move
+++ b/walrus/sources/staking/staking_inner.move
@@ fun request_withdraw_stake
     self
         .pools[node_id]
         .request_withdraw_stake(...);
+    self.update_active_set_stake(node_id);
@@ fun withdraw_stake
-    self
-        .pools[node_id]
-        .withdraw_stake(...)
-        .into_coin(ctx)
+    let coin = self.pools[node_id].withdraw_stake(...).into_coin(ctx);
+    self.update_active_set_stake(node_id);
+    coin
+
+fun update_active_set_stake(self: &mut StakingInnerV1, node_id: ID) {
+    let wctx = &self.new_walrus_context();
+    let pool = &self.pools[node_id];
+    let balance = match (self.epoch_state) {
+        EpochState::NextParamsSelected(_) => pool.wal_balance_at_epoch(wctx.epoch() + 2),
+        _ => pool.wal_balance_at_epoch(wctx.epoch() + 1),
+    };
+    self.active_set.borrow_mut().insert_or_update(node_id, balance);
+}
```

#### Why this severity

Raised from the item default P1 to P0 under the severity.md P0 definition: the flaw lets any unprivileged address make the contract upgradable by itself (an example the P0 definition names) and so take all funds, with no special conditions: the capital is returned within the same transaction, so the attack is not limited by the attacker's funds (flash-loanable capital is not a condition), and needs no victim action.

Verified up to committee capture by PoC; the upgrade step is the code path upgrade.move:91-144.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-002 — Joining two withdrawing StakedWal objects keeps the older activation epoch and pays the newer stake rewards it never earned

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Staking rewards accounting | `walrus/sources/staking/staked_wal.move:155-163` |

#### Description

**Rule that breaks:** a StakedWal must be paid rewards only for the epochs in which its own principal was active.

`staked_wal::join` (public, staked_wal.move:140) checks for two Staked objects that both have the same activation epoch (:146-147), but for two Withdrawing objects it only checks that their withdraw epochs match (:158-159) and keeps the target's `activation_epoch`.

At withdrawal, `staking_pool::withdraw_stake` computes rewards as `calculate_rewards(principal, activation_epoch, withdraw_epoch)` (staking_pool.move:366, 702-715) over the merged principal. The pool, however, recorded each object's shares separately at request time with each object's own activation rate (staking_pool.move:312-316).

The extra rewards are paid out of the pool's shared `rewards_pool`, and the `min(rewards_pool)` clamp (:374) hides the shortfall, which falls on the stakers who withdraw later.

**Reachable through:** staked_wal::join (public, any holder of two StakedWal of the same pool) followed by staking::withdraw_stake (staking.move:311).

**Trigger condition:** the attacker holds an old, small stake and a new, large stake in the same pool and requests withdrawal of both so that they share a withdraw epoch (both normal requests in the same epoch, or a pre-active request combined with a normal one, staking_pool.move:290-317).

#### Other locations

- `walrus/sources/staking/staking_pool.move:362-377`
- `walrus/sources/staking/staking_pool.move:702-715`

#### Impact

Theft of other stakers' accrued rewards from any pool. The attacker's payout grows with the size of the new stake times the rate growth since the old stake's activation, bounded only by the pool's whole `rewards_pool`. In the PoC the attacker deposits 1 + 1,000 WAL-units (honest payout 1,011) and withdraws 11,011, while a staker who earned 10,000 units of rewards on 1,000 receives only her 1,000 principal.

The attack can be repeated every withdrawal cycle and against every pool.

#### Exploit scenario

**Preconditions:** an old stake S1 (any amount, activation a0) and the funds for a new stake S2 in the same pool.

1. Keep S1 staked since epoch a0 while the pool earns rewards.
2. Stake S2 later (activation a1 &gt; a0).
3. In one epoch, call staking::request_withdraw_stake on S1 and on S2 so both get the same withdraw_epoch (staking_pool.move:303-317).
4. Call staked_wal::join(S1, S2) (staked_wal.move:140); the merged object keeps activation a0.
5. After withdraw_epoch, call staking::withdraw_stake; rewards are computed for S1+S2 from a0 (staking_pool.move:366) and taken from rewards_pool.

**Result:** the attacker receives rewards for S2 over epochs it was not staked; the remaining stakers' withdrawals are clamped at staking_pool.move:374.

#### Proof

security-audit/poc/sec_poc_join_withdrawing.move (sui move test sec_poc_join).

**Success criterion:** attacker payout &gt; 1,011 + 5,000 and honest staker payout &lt; 11,000 - 5,000.

**Result:** PASS, attacker 11,011, honest staker 1,000 (security-audit/poc/sec_poc_join_withdrawing.out). The test drives staking_pool directly with the same functions staking_inner calls.

#### Recommendation

Require equal activation epochs when joining Withdrawing objects (or store the share amount recorded at request time in the Withdrawing state and pay from it).

```diff
--- a/walrus/sources/staking/staked_wal.move
+++ b/walrus/sources/staking/staked_wal.move
@@ public fun join(sw: &mut StakedWal, other: StakedWal) {
     assert!(sw.is_withdrawing() && other.is_withdrawing(), EMetadataMismatch);
     assert!(sw.withdraw_epoch() == other.withdraw_epoch(), EMetadataMismatch);
+    assert!(sw.activation_epoch == other.activation_epoch, EMetadataMismatch);
```

#### Why this severity

Item default P1 kept. Only rewards are taken, but the High-vs-Medium P2 bullet does not apply: the attacker reopens the window at will every cycle, against every pool, and can take a pool's entire accrued rewards_pool, which is other stakers' earned value that then becomes unclaimable for them.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:N/VI:H/VA:N/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-003 — A committee pool whose balance has dropped to zero aborts every epoch change when it receives a reward

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Denial of service | `walrus/sources/staking/staking_pool.move:389-390` |

#### Description

**Rule that breaks:** an epoch change must always complete.

`staking_pool::advance_epoch` asserts `rewards.value() == 0 || pool.wal_balance > 0` (staking_pool.move:390). `staking_inner::advance_epoch` calls it for every pool in the old committee with that pool's reward (staking_inner.move:626-630); the system pays a reward to every committee member with non-zero weight whenever there was used capacity (system_state_inner.move:128-157).

A committee pool can reach `wal_balance == 0`: because withdrawal requests do not lower the active set (SEC-001), a pool whose stakers all requested withdrawal before voting_end is still selected for the next committee, and when that epoch starts its withdrawal is processed and its balance becomes 0. Stake added later sits in pending_stake, which is only flushed after the assert, so nothing unblocks the pool.

**Reachable through:** staking::request_withdraw_stake (staking.move:301) by the pool's own stakers (including an honest operator leaving), or SEC-001's stake-and-withdraw with no real stake left, followed by the permissionless staking::initiate_epoch_change (staking.move:251).

#### Other locations

- `walrus/sources/staking/staking_inner.move:626-630`
- `walrus/sources/staking/staking_inner.move:446-461`

#### Impact

`initiate_epoch_change` aborts permanently: no epoch advances, no rewards are paid, storage is never reclaimed, prices stay frozen, and two-step withdrawals whose withdraw epoch has not been reached stay locked until a package upgrade (quorum or emergency cap) changes the code. An honest node operator who fully exits its own pool can trigger it by accident.

#### Exploit scenario

**Preconditions:** a pool in the current committee whose only staker is the attacker (e.g. its own node).

1. In epoch N, before voting_end, call staking::request_withdraw_stake for the whole stake (withdraw_epoch N+1, staking_pool.move:303-309).
2. voting_end selects the pool again from the stale active-set entry (SEC-001).
3. At the N -&gt; N+1 change the pool processes the withdrawal and its wal_balance becomes 0.
4. At the N+1 -&gt; N+2 change the pool receives its reward for N+1; staking_pool.move:390 aborts and initiate_epoch_change reverts.

**Result:** permanent halt of epoch changes.

#### Proof

security-audit/poc/sec_poc_epoch_halt.move, test poc_zero_balance_committee_pool_halts_epoch_change (sui move test sec_poc_epoch_halt).

**Success criterion:** the E2 -&gt; E3 change aborts with staking_pool::EIncorrectEpochAdvance after the pool was re-selected.

**Result:** PASS (security-audit/poc/sec_poc_epoch_halt.out).

#### Recommendation

Never abort the epoch change on this condition: when a pool has `wal_balance == 0`, credit the reward to the pool's commission or return it to the next epoch's accounting instead of asserting. Fix SEC-001 as well, so empty pools are not selected.

```diff
--- a/walrus/sources/staking/staking_pool.move
+++ b/walrus/sources/staking/staking_pool.move
@@ public(package) fun advance_epoch(
-    assert!(rewards.value() == 0 || pool.wal_balance > 0, EIncorrectEpochAdvance);
+    if (rewards.value() > 0 && pool.wal_balance == 0) {
+        // nobody to distribute to: keep the reward as commission instead of aborting
+        pool.commission.join(rewards.withdraw_all());
+    };
```

#### Why this severity

Item default P1 kept (the P0 variant needs every withdrawal blocked; early and already-due withdrawals still work). Griefing cap allows P1 because it stops the whole protocol until an upgrade.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:N/VI:N/VA:H/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-004 — Registration accepts a commission rate above 100%, which aborts every epoch change once the pool earns rewards

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Denial of service | `walrus/sources/staking/staking_pool.move:160-230` |

#### Description

**Rule that breaks:** a pool's commission rate must be at most 100% (10,000 basis points), the bound `set_next_commission` enforces (staking_pool.move:476).

`staking::register_candidate` (staking.move:69) passes `commission_rate` straight to `staking_pool::new` (staking_pool.move:160-230), which stores it without a check. At each epoch advance the pool splits `total_rewards * commission_rate / 10000` from the reward balance (staking_pool.move:402); with a rate above 10,000 this asks for more than the balance and `balance::split` aborts.

Because this runs inside `initiate_epoch_change` for every committee pool, the whole epoch change aborts.

**Reachable through:** staking::register_candidate by anyone; the pool needs at least one shard (a small real stake, or SEC-001) and any used capacity in that epoch.

#### Other locations

- `walrus/sources/staking.move:69-106`
- `walrus/sources/staking/staking_pool.move:401-403`

#### Impact

Permanent halt of epoch changes (no rewards, no storage reclamation, pending withdrawals locked) until a package upgrade, triggered cheaply by anyone who registers a node and gets one shard; the attacker's own stake can be withdrawn early afterwards.

#### Exploit scenario

1. Call staking::register_candidate with commission_rate = 65535 (staking.move:69).
2. Stake enough for at least one shard (or use SEC-001) before voting_end.
3. At the next epoch change the pool receives a reward; staking_pool.move:402 splits 6.5x the reward and aborts.

**Result:** initiate_epoch_change reverts every time.

#### Proof

security-audit/poc/sec_poc_epoch_halt.move, test poc_commission_over_100pct_aborts_advance_epoch.

**Success criterion:** the second epoch advance aborts in sui::balance (ENotEnough).

**Result:** PASS.

#### Recommendation

Validate `commission_rate <= 100_00` in `staking_pool::new` (the same check as `set_next_commission`).

```diff
--- a/walrus/sources/staking/staking_pool.move
+++ b/walrus/sources/staking/staking_pool.move
@@ public(package) fun new(
+    assert!(commission_rate <= 100_00, EIncorrectCommissionRate);
```

#### Why this severity

Item default P1 kept; griefing with no gain to the attacker, but it stops the whole protocol until an upgrade, which the griefing cap allows at P1.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:N/VI:N/VA:H/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-005 — An unbounded node-capacity vote overflows the vote calculation and blocks every voting_end

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Denial of service | `walrus/sources/staking/staking_inner.move:253` |

#### Description

**Rule that breaks:** epoch parameter selection must complete for any vote values.

`calculate_votes` computes `pool.node_capacity() * (self.n_shards as u64)` in u64 for every member of the next committee (staking_inner.move:253). `node_capacity` is set without bound at registration (staking.move:82) and by `set_node_capacity_vote` (staking.move:193 -&gt; staking_pool.move:491-493). A value above u64::MAX / n_shards aborts the multiplication.

`voting_end` calls `select_committee` and then `calculate_votes` in the same function (staking_inner.move:224-225), so the abort reverts the whole call and the same committee is computed again next time.

**Reachable through:** staking::set_node_capacity_vote or staking::register_candidate by any node operator whose pool gets at least one shard in the next committee.

#### Other locations

- `walrus/sources/staking/staking_pool.move:491-493`
- `walrus/sources/staking.move:193`

#### Impact

No call to voting_end can succeed while the attacker's pool would be in the next committee, so no epoch change can happen: rewards, storage reclamation and two-step withdrawals stop until a package upgrade. Honest stakers can only remove the attacker by out-staking it below one shard, which the attacker can counter by adding stake.

#### Exploit scenario

1. Register a node (or use an existing one) and stake enough for one shard.
2. Call staking::set_node_capacity_vote(cap, u64::MAX) (staking.move:193).
3. Every staking::voting_end aborts at staking_inner.move:253.

#### Proof

security-audit/poc/sec_poc_voting_dos.move, tests control_voting_succeeds and poc_capacity_vote_overflow_aborts_voting.

**Success criterion:** calculate_votes aborts with an arithmetic error in staking_inner with a capacity of u64::MAX/100 and 300 shards, while the control with normal values succeeds.

**Result:** PASS.

#### Recommendation

Compute the capacity vote in u128 and clamp it to u64::MAX (or bound `node_capacity` at input).

```diff
--- a/walrus/sources/staking/staking_inner.move
+++ b/walrus/sources/staking/staking_inner.move
-        let capacity_vote = (pool.node_capacity() * (self.n_shards as u64)) / weight;
+        let capacity_vote = ((pool.node_capacity() as u128) * (self.n_shards as u128) / (weight as u128))
+            .min(std::u64::max_value!() as u128) as u64;
```

#### Why this severity

Item default P1 kept; griefing that stops the whole protocol until an upgrade (griefing cap allows P1).

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:N/VI:N/VA:H/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-006 — A stored deny-list size larger than the shrinking used capacity underflows and aborts every epoch change

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Denial of service | `walrus/sources/system/system_state_inner.move:146-147` |

#### Description

**Rule that breaks:** an epoch change must always complete.

`update_deny_list` stores each node's certified deny-list size in `deny_list_sizes` (system_state_inner.move:614-619); nothing ever lowers, clamps or removes it except a new certificate from the same node. At each epoch change, used capacity is first reduced by the storage that expires (:124), and then the reward loop computes `self.used_capacity_size - deny_list_size` for every member of the old committee (:146-147).

When a size that was valid when certified is now larger than the remaining used capacity, the subtraction underflows and `advance_epoch` aborts.

**Reachable through:** the permissionless staking::initiate_epoch_change (staking.move:251) -&gt; system::advance_epoch, once any committee node has a stored deny-list size above the current used capacity.

**Trigger condition:** network usage shrinks (storage expires) after a node's deny-list update, or a node certifies a size while usage is low; that node (byzantine or simply offline) never submits a new update.

#### Other locations

- `walrus/sources/system/system_state_inner.move:614-619`
- `walrus/sources/system/system_state_inner.move:124`

#### Impact

Permanent halt of epoch changes (rewards, storage reclamation, pending withdrawals, prices) until either that same node submits a new quorum-certified update or a package upgrade changes the code; no other party can clear the entry. A single byzantine committee member, which the protocol is meant to tolerate, can keep the network halted.

#### Exploit scenario

**Preconditions:** a committee node with a quorum-certified deny-list size D, and used capacity that later drops below D.

1. The node gets a deny-list update certified through system::update_deny_list (system.move:177) while used capacity &gt;= D.
2. Storage expires; at an epoch change used capacity falls below D (system_state_inner.move:124).
3. staking::initiate_epoch_change aborts at system_state_inner.move:147 and keeps aborting while the node stays silent.

#### Proof

security-audit/poc/sec_poc_deny_list_underflow.move (sui move test sec_poc_deny).

**Success criterion:** with 2,000 bytes stored for one epoch and a deny-list size of 1,000 written as update_deny_list writes it, the epoch change aborts with an arithmetic error in system_state_inner, while the same scenario without the entry succeeds.

**Result:** PASS for both.

#### Recommendation

Clamp the deny-list size to the used capacity in the reward loop (`used - min(deny, used)`), and remove a node's entry when it leaves the committee.

```diff
--- a/walrus/sources/system/system_state_inner.move
+++ b/walrus/sources/system/system_state_inner.move
-        let deny_list_size = deny_list_sizes.try_get(&node_id).destroy_or!(0);
+        let deny_list_size = deny_list_sizes.try_get(&node_id).destroy_or!(0).min(self.used_capacity_size);
```

#### Why this severity

Item default P1 kept. It needs no attacker (usage shrinking is enough), a single node within the byzantine bound can make it permanent, and it stops the whole protocol until an upgrade.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:P/PR:L/UI:N/VC:N/VI:N/VA:H/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-008 — Node operators can raise commission to 100% with notice equal to the withdrawal delay, so stakers cannot avoid one epoch at the new rate

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Staking rewards accounting | `walrus/sources/staking/staking_pool.move:471-477` |

#### Description

**Rule that breaks:** the doc of `staking::set_next_commission` (staking.move:122-123) promises that a new commission takes effect one epoch after it is set, "to allow stakers to react".

`set_next_commission` accepts any rate up to 100% (staking_pool.move:476) and schedules it for epoch E+2 (:477). A staker who reacts in epoch E after voting_end, when the pool is in the next committee, can only get withdraw_epoch E+2 (staking_pool.move:303-304). The rewards earned in E+1 are split at the start of E+2 with the new rate (staking_pool.move:395-403), before the staker's withdrawal is processed.

The operator can repeat this every epoch.

**Reachable through:** staking::set_next_commission by the holder of the pool's StorageNodeCap, a role anyone obtains through register_candidate (staking.move:69).

#### Other locations

- `walrus/sources/staking/staking_pool.move:395-403`
- `walrus/sources/staking/staking_pool.move:303-304`
- `walrus/sources/staking.move:122-123`

#### Impact

Stakers cannot avoid at least one full epoch of rewards at a commission of up to 100% after any increase; an operator can take a whole epoch of all its stakers' rewards each time it raises the rate. Principal is not affected.

#### Exploit scenario

1. The operator calls staking::set_next_commission(cap, 10000) right after voting_end in epoch E (staking.move:124).
2. A staker sees the change and calls staking::request_withdraw_stake in epoch E; withdraw_epoch = E+2 (staking_pool.move:303-304).
3. At the E+2 advance the pool applies the 100% rate (staking_pool.move:395-397) and splits all E+1 rewards into commission (:402).
4. The staker withdraws principal only; the operator collects the commission (staking.move:130).

#### Proof

security-audit/poc/sec_poc_commission_notice.move (sui move test sec_poc_commission_notice).

**Success criterion:** the staker who requested withdrawal in the same epoch as the change receives only her 1,000 principal although the pool earned 1,000 in rewards while she was staked, and commission == 1,000.

**Result:** PASS.

#### Recommendation

Apply a new commission only after the longest withdrawal delay (schedule it for E+3), or limit how much one update can raise it; keep the doc in line with the code.

```diff
--- a/walrus/sources/staking/staking_pool.move
+++ b/walrus/sources/staking/staking_pool.move
-    pool.pending_commission_rate.insert_or_replace(wctx.epoch() + 2, commission_rate as u64);
+    // stakers who react now can exit at E+2 at the latest; apply the new rate after that
+    pool.pending_commission_rate.insert_or_replace(wctx.epoch() + 3, commission_rate as u64);
```

#### Why this severity

The matched checklist item's own variant applies (a privileged role sets a rate input): P1 when the bound can be raised to 100%, which it can (staking_pool.move:476). The operator role is obtainable by anyone (staking.move:69), so the trust-model rule does not lower it. It is also a spec defect against the doc at staking.move:122-123.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:N/VI:H/VA:N/SC:N/SI:N/SA:N`

**Resolution** — Open.

## 5. Medium findings

Each Medium finding in brief: where it is, what goes wrong, and the fix.

### SEC-009 — The first committee keeps nodes with zero shards, and the vote calculation then divides by zero

`walrus/sources/staking/committee.move:36-51` · Denial of service · Open

At genesis the first committee keeps nodes that received zero shards, and the vote calculation divides by their weight, so a 1-unit stake into one's own pool before the first voting_end stops the network from leaving epoch 0.

**Fix** — Drop zero-shard nodes in committee::initialize and skip zero-weight entries in calculate_votes.

### SEC-010 — The node that completes an event-blob quorum chooses the recorded checkpoint, so one committee member can stop event-blob certification for good

`walrus/sources/system/system_state_inner.move:425-466` · Denial of service · Open

Event-blob attestations are counted per blob id only, so the committee member whose attestation completes the quorum chooses the stored checkpoint; a value of u64::MAX permanently stops event-blob certification.

**Fix** — Count attestation weight per (blob id, checkpoint) pair and record only the checkpoint that reached quorum.

### SEC-011 — Extending a blob whose storage was split by epoch takes another epoch's capacity release, so other users' blob extensions abort

`walrus/sources/system/system_state_inner.move:344-355` · Denial of service · Open

split_by_epoch leaves a storage piece's capacity release in the original end slot, and extend_blob then subtracts from the slot of other reservations, so their later extend_blob calls underflow and abort.

**Fix** — Move the capacity-release record when splitting a Storage by epoch, or store the release epoch in Storage.

### SEC-013 — Commission on a large epoch reward overflows u64 and aborts every epoch change

`walrus/sources/staking/staking_pool.move:401-403` · Denial of service · Open

The commission split multiplies the epoch reward by the rate in u64, so a per-pool reward above about 1.84M WAL at 100% commission aborts every epoch change; reaching it needs a large subsidy the attacker loses.

**Fix** — Compute the commission in u128.

### SEC-014 — A pool whose share count rounds to zero divides by zero and can never advance or accept stake again

`walrus/sources/staking/staking_pool.move:465` · Denial of service · Open

When a pool's share count rounds to zero while one unit of balance remains (full exit plus a 1-unit restake at a share price above 1), the exchange rate divides by zero and the pool can never advance or accept stake again.

**Fix** — Treat a pool with zero shares as empty (reset the rate) and reject a rate with zero shares and a positive balance.

### SEC-015 — A stake worth less than one share gets zero shares, leaving unbacked balance in the pool

`walrus/sources/staking/staking_pool.move:311-316` · Staking rewards accounting · Open

A withdrawal worth less than one share is debited as zero shares while the full principal is paid, leaving unbacked balance that the last stakers of the pool absorb; material only for pools with a very large share price.

**Fix** — Round shares up when debiting a withdrawal so the pool never pays more than it debits.

### SEC-016 — A scheduled commission change is lost if the pool is not advanced in exactly that epoch

`walrus/sources/staking/staking_pool.move:395-398` · Staking rewards accounting · Open

A scheduled commission change is applied only if the pool is advanced in exactly that epoch, so a change scheduled while the node is out of the committee is silently lost.

**Fix** — Apply the latest pending rate whose epoch is not after the current one, and flush older entries.

### SEC-019 — A node evicted from the active set is not re-added at epoch change

`walrus/sources/staking/active_set.move:91-116` · Denial of service · Open

A node evicted from the full active set is not re-added at epoch change, so a transient stake can push honest committee members out until someone stakes into them again.

**Fix** — Use insert_or_update when refreshing pools at epoch change.

## 6. Low findings

| ID | Title | Location | Recommendation | Status |
|---|---|---|---|---|
| SEC-021 | Node governance authority stays with the registering address when the StorageNodeCap is transferred | `walrus/sources/staking/staking_pool.move:227` | Set governance_authorized to the cap object at registration, as is done for the commission receiver. | Open |
| SEC-022 | StorageNodeCap cannot be rotated or revoked | `walrus/sources/staking/storage_node.move:32-43` | Add a cap rotation function authorised by the governance authority. | Open |
| SEC-023 | EmergencyUpgradeCap authorizes any upgrade immediately with no delay or quorum | `walrus/sources/upgrade.move:150-161` | Keep the cap in a multisig with a timelock, and burn it as planned (upgrade.move:60-63). | Open |
| SEC-024 | Storage nodes cannot leave: the withdrawal path is unimplemented | `walrus/sources/staking.move:113-118` | Implement and test node withdrawal before relying on it, or remove the dead code. | Open |
| SEC-025 | A BLS key set between voting_end and the epoch change does not match the next committee | `walrus/sources/staking/staking_inner.move:504-506` | Reject set_next_public_key while the next committee is selected, or apply it to the epoch after. | Open |

### Centralization risks

| Role | Power | If compromised or malicious | Mitigation |
|---|---|---|---|
| EmergencyUpgradeCap holder (the address that calls initialize_walrus) | Authorize any package upgrade immediately, without quorum or delay (upgrade.move:150-161) | A compromised or malicious holder can replace the code and take all staked WAL and storage payments | Hold the cap in a multisig behind a timelock and burn it as the code comment plans (upgrade.move:60-63) |
| Committee quorum (&gt;= 2f+1 shards) | Authorize any upgrade in the same epoch it reaches quorum (upgrade.move:125-144) | Any party controlling a quorum controls the package; SEC-001 shows how it can be obtained without stake | Fix SEC-001; consider a delay between quorum and authorization so stakers can exit |

## 7. Severity classification

| Severity | Meaning |
|---|---|
| Critical (P0) | Direct, irreversible loss of funds, full privilege takeover or large-scale data exposure with no special preconditions. |
| High (P1) | Loss of funds, privilege escalation or sensitive data exposure that needs some precondition (a configuration, timing or routine operation). |
| Medium (P2) | Limited impact, or needs high privileges or several preconditions. |
| Low (P3) | Defense in depth and hardening. |

## 8. Disclaimer

This assessment was performed with AI-assisted tooling and reflects the code at the commit listed above. It is not a guarantee that the code is free of vulnerabilities and does not replace an independent professional audit.
