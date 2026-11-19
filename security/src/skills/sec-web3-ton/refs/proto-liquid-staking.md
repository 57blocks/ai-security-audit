# sec-web3-ton protocol page: staking and liquid staking with nominator pools

Chain-agnostic staking principles (share-price accounting, exit queues, slashing and loss realization, reward distribution) live in [sec-web3-common proto-staking](../../sec-web3-common/refs/proto-staking.md), [proto-vault-yield](../../sec-web3-common/refs/proto-vault-yield.md) and W3-22, W3-70~72. This page covers how staking is built on TON. Back to [SKILL.md](../SKILL.md).

## Typical architecture on TON
- **Validator side**: the elector contract (masterchain) accepts stakes only from masterchain addresses during an election window, freezes them for the validation round plus `stake_held_for`, and returns stake and rewards on `recover_stake`. Nominator pools, single-nominator pools and validator "controllers" sit in the masterchain between depositors and the elector.
- **Liquid staking**: a pool (often basechain, with masterchain controllers) mints a liquid jetton to depositors; the exchange rate rises as rewards come back. Withdrawals are either instant from a buffer or queued until the next round, often represented by an NFT or a per-user "withdrawal" contract that is redeemed later.
- Rounds drive everything: deposits during a round wait for the next election; rewards and fines are only known after `recover_stake`.

## Invariants to write down
1. Total TON under management (pool balance + stakes at the elector + in-flight messages) never falls below the liability implied by liquid-token supply × rate, except by booked validator losses.
2. The rate changes only when a round's result is recovered (or by a documented, bounded accrual), never because of a deposit, withdrawal or donation.
3. Each queued withdrawal is paid exactly once, at the rate fixed by the rules for its round.
4. Every message to the elector has a handled answer (accepted, rejected, nothing to recover).

## Checks
- **Elector messaging**: handle `new_stake` rejection (`0xee6f454c`, full stake returned) and `recover_stake` "nothing yet" (`0xfffffffe`); verify `sender == elector`; do not book returned principal as rewards. (TON-56, TON-12)
- **Masterchain limits**: per-user state in a masterchain contract hits the 2048-cell cap and costs ~10× gas; keep users in basechain children. (TON-56, TON-20)
- **Rate manipulation**: rate derived from `myBalance()` includes inbound value and donations; first depositor can skew an empty pool. (TON-41; W3-22, W3-23)
- **Withdrawal queue**: queued amounts reduce totals at request; redemption NFT/contract can only be redeemed once and only by its owner; a round result that is a loss is booked before queued exits are paid. (TON-50, TON-42; W3-70, W3-71)
- **Instant withdraw buffer**: buffer accounting vs funds actually at the elector; draining the buffer must not let later users exit at a stale rate. (W3-70, W3-72)
- **Controller / validator authority**: who can send stake to the elector, choose validator keys, withdraw from controllers; a compromised or malicious validator should only be able to lose its own bond and the bounded fines. (TON-01, TON-33)
- **Round timing**: actions keyed to `now()` vs election windows; timestamps can repeat across blocks; config parameters for elections can change by vote. (TON-55, TON-56)
- **Liquid jetton**: standard minter/wallet code, mint only by the pool, burn notification verified, Jetton 2.0 wallet derivation if used. (TON-34, TON-03)
- **Gas and storage**: pool contracts must keep a storage reserve across idle rounds; rewards distribution must not loop over users. (TON-19, TON-22, TON-32)
- **Upgrades and governance**: timelock and exit window for code changes of the pool and controllers; who can pause deposits vs withdrawals. (TON-33; sec-web3-common proto-governance)
- **Testing**: sandbox with a custom config and a mock elector that returns each answer type; simulate a loss round and queued withdrawals around it. ([poc-guide.md](poc-guide.md))

## Public material
- Elector contract: https://github.com/ton-blockchain/ton/blob/master/crypto/smartcont/elector-code.fc
- Nominator pool v2 (Tolk, 2026): https://github.com/ton-blockchain/nominator-pool-v2
- Chorus One TON pool contracts (Cantina competition, 2025-01): https://cantina.xyz/competitions/e9e9b3e0-f213-45e4-8d05-d72bf0c8787a
- TON docs, staking (nominator pools, single nominator, liquid staking; CC-BY-SA-4.0, link only): https://docs.ton.org/nodes/staking/overview
