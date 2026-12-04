# sec-web3-solana protocol page: multisig / transaction executor

Part of [sec-web3-solana](../SKILL.md). Chain-agnostic principles (threshold bounds, distinct approvals, executor holding its own privileges, batch ordering, stuck funds in child objects, expiry) live in [sec-web3-common proto-multisig](../../sec-web3-common/refs/proto-multisig.md) and [proto-governance](../../sec-web3-common/refs/proto-governance.md). This page covers programs on Solana that store a transaction message and later execute it with a PDA signer: Squads-style multisig vaults, DAO governance executors, timelocks and custom "admin multisig" programs, plus the operational side of who holds the approvals.

## Classify the variant first
- **Executor shape**: (a) stores a full message (account keys, header flags, compiled instructions, optional ALT lookups) and replays it with `invoke_signed` from a vault PDA; (b) stores a fixed set of typed actions (add member, change threshold, set config); (c) both, as in Squads v4 (vault transactions vs config transactions).
- **Config authority**: autonomous (config changes need a proposal and quorum) or controlled (a single `config_authority` key changes members and threshold directly, bypassing votes).
- **Members and permissions**: per-member roles (initiate, vote, execute), weights or a plain list; whether execution itself is permissioned.
- **Delay**: time lock between approval and execution, or none. Record the actual value deployed, not the default in code.
- **Extras**: spending limits (members, destinations, mint, period), batches, transaction buffers for large messages, ephemeral signer PDAs, rent collector.
- **What it governs**: program upgrade authorities, protocol admin keys, treasury. The blast radius sets severity.

## Key invariants
1. `1 ≤ threshold ≤ total vote weight of distinct members with vote permission` (the member count when unweighted), no duplicate members, after every config change (W3-05, W3-66).
2. A stored transaction executes exactly once, only after the summed weight of distinct approving members reaches `threshold`, and only after the time lock elapsed from the moment approval completed.
3. The executed instruction list, account keys and their signer/writable flags are exactly what members approved; the executor adds no signer or writable privilege beyond the stored message (SOL-24).
4. A config change makes every proposal created before it stale (cannot be approved or executed under the new member set).
5. A vault-signed instruction cannot change the multisig's own members, threshold or time lock except through a proper config proposal (no self-administration bypass).
6. Spending limits are cumulative per period, keyed by mint and destination, and cannot be reset by the members they limit.

## Main attack patterns
1. **Arbitrary invoke with the vault PDA as signer**: the executor CPIs a program id from the stored message without restricting it; fine for a vault by design, but the same PDA must not also be the authority of something the message should not touch (another vault, the program's own config). If the executor lets the message call the multisig program itself, check that this cannot approve or execute other proposals without quorum (SOL-23, SOL-24, W3-06).
2. **Privilege escalation in replay**: the executor takes `remaining_accounts` and passes their `is_signer`/`is_writable` straight into the CPI, or does not compare each key and flag against the stored message; an executor caller marks an extra account writable or substitutes an account at the same index. Loaded ALT addresses must be re-derived from the lookup table, not taken from the caller (SOL-08, SOL-24, SOL-46).
3. **Pre-signed approvals with no freshness**: members sign approval or execute transactions against a durable nonce, so the signed transaction stays valid indefinitely and can be submitted whenever whoever holds it chooses; combined with a zero time lock, two leaked pre-signed approvals are enough to execute an admin change at once. Drift (2026-04-01, about $280M by public reporting) lost its admin this way: two durable-nonce pre-signed approvals on a 2-of-5 Squads multisig with no time lock, then `UpdateAdmin` and the markets were drained (SOL-65, W3-31).
4. **Threshold and member changes**: removing members below the threshold; threshold 0 accepted; a member added twice; controlled multisig whose `config_authority` is a single hot key, making the quorum decorative (W3-05, W3-66, W3-03).
5. **Stale proposals**: proposals approved under the old member set stay executable after a member is removed (the removed member's approval still counts), or old approved-but-unexecuted transactions survive a threshold increase (W3-47).
6. **Time lock gaps**: time lock measured from proposal creation instead of final approval; time lock can be set to zero by a config transaction that itself is not delayed; time lock applies to vault transactions but not config transactions or spending limits (SOL-65, W3-78).
7. **Spending limits**: period computed in slots (SOL-68); limit reset when the config changes; limit not keyed by mint, so a cheap mint's limit spends an expensive one; destination list empty meaning "any" (W3-96, W3-02).
8. **Transaction buffers**: a buffer can be extended or rewritten after members approved its hash, or is finalized without checking the final hash and size; buffer close returns rent to an unchecked account (SOL-19, W3-30).
9. **Cancellation and stuck rent**: cancelled, rejected or stale proposals cannot be closed, or rent goes to any caller; execute fails permanently (account no longer exists) and the proposal can never be cleaned up (W3-75, SOL-19).
10. **Executor CU and size limits**: large messages exceed CU or account limits at execution and can never run, which matters for emergency actions (SOL-45, SOL-62).

## Per-instruction worksheet
| Instruction | Check |
|---|---|
| `create_proposal` / `create_transaction` | Creator has initiate permission; transaction index monotonic; message stored in full (keys, flags, ALT references); creation is not approval. |
| `approve` / `reject` / `cancel` | Signer is a current member with vote permission; one vote per member; proposal not stale (index > stale index); status transitions one-way. |
| `execute` | Status approved; time lock elapsed since approval; accounts and flags match the stored message key by key; vault PDA seeds include the multisig and vault index; ephemeral signers derived from this transaction; status set to executed before or atomically with CPIs; no reliance on the CPI to fail for safety. |
| `config` changes | Threshold bounds and member dedup after the change; stale index bumped; time lock change itself delayed; controlled-mode authority documented. |
| `spending_limit_use` | Member and destination allowed; amount within remaining period limit; period in seconds from `Clock::unix_timestamp`; mint matched; token program matched (SOL-33, SOL-35). |
| Off-chain process | Approvals signed against a recent blockhash, not durable nonces, for admin actions; time lock non-zero for anything that holds upgrade or admin authority (SOL-65). |

## What to audit first
1. The execute path: key and flag comparison between stored message and passed accounts, ALT handling, PDA signer seeds.
2. Config changes: bounds, dedup, stale index, whether time lock covers them.
3. The deployed configuration: threshold, members, time lock, config authority, which authorities the vault holds.
4. Durable-nonce and pre-signing practice for admin approvals.
5. Spending limits and buffers.

## Sources
- Squads v4 program: https://github.com/Squads-Protocol/v4
- Drift 2026-04-01 admin takeover: BlockSec analysis (no full official post-mortem at the time of writing); see SOL-65.
- Durable nonces: https://solana.com/developers/guides/advanced/introduction-to-durable-nonces
