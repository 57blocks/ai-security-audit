# sec-web3-soroban protocol page: governance

Chain-agnostic principles (snapshots, quorum, timelocks, flash-loan voting, proposal mechanics) live in [sec-web3-common proto-governance](../../sec-web3-common/refs/proto-governance.md) and W3-77..79, W3-94. This page covers governors, votes tokens and timelocks on Soroban. Back to [SKILL.md](../SKILL.md).

## Typical architecture on Soroban
- **Votes token**: a SEP-41 token (or a wrapper that locks an underlying token) that records voting-power checkpoints per ledger sequence, with delegation (soroban-governor votes contracts, OZ `packages/governance/src/votes`).
- **Governor**: `propose` → voting delay → vote period → close/queue → timelock → execute, with a grace period after which a passed proposal expires. Script3 soroban-governor proposals carry a `ProposalAction`: `Calldata` (a contract call executed by the governor with `authorize_as_current_contract` for sub-auth), `Upgrade(wasm_hash)`, `Settings`, `Council(address)` and `Snapshot` (signal only). OZ governor measures `voting_delay` and `voting_period` in ledgers and computes `quorum(ledger)` from the snapshot.
- **Security council / guardian** that can cancel proposals; the governed contracts hold the governor (or a timelock contract) as admin.
- Timing is in ledger sequence numbers; real time per ledger drifts (roughly 5–6 s), so "days" are approximations.
- The governor is a long-lived contract whose instance and checkpoint entries must stay live for the whole proposal lifetime.

## Invariants to write down
1. Voting power and quorum for a proposal come from checkpoints at its snapshot ledger, never from live balances or live supply.
2. A proposal can be executed only after the vote ends, after the timelock, before expiry, once, and only if it met quorum and the counting rule.
3. Each proposal action type is executable only by the role meant to propose it (for example upgrades only through the council or a stricter path).
4. Token holders can always remove a malicious council or guardian through some proposal type.
5. Every entry read at `close` or `execute` (proposal, votes, supply checkpoints, settings) outlives vote delay + vote period + timelock + grace.

## Checks
- **Proposer authentication**: `propose` must call `creator.require_auth()` and check the proposal threshold at the snapshot. (SOR-01, SOR-02; W3-77)
- **Zero or tiny windows**: reject `vote_period == 0`, `grace_period == 0` (every proposal expires) and timelock 0 in settings proposals; settings changes must not shorten windows of live proposals. (W3-78, W3-94)
- **Ledger vs timestamp**: vote windows in ledgers, timelocks in seconds, and conversions that assume 5 s ledgers; check each comparison uses one unit. (SOR-73; W3-78)
- **Checkpoint storage**: total-supply and vote checkpoints in temporary storage with a fixed TTL expire before `close()` when vote + grace exceeds that TTL; `vote_ledgers` must be sorted if read with binary search. (SOR-18, SOR-21, SOR-22; W3-79)
- **Instance and settings TTL**: the governor's instance and settings keys need extension on every path, or the governor archives between proposals. (SOR-22)
- **Votes token accounting**: self-transfer, transfer to the governor, burn and mint paths must all update checkpoints; a default `burn` that skips the votes hook drifts supply. (W3-95, W3-26, W3-86; SOR-70)
- **Quorum source**: quorum from checkpointed supply at the snapshot, and any quorum override used by the snapshot read as well. (W3-77)
- **Upgrade proposals**: limit `Upgrade` actions to the intended proposer; the timelock must cover `update_current_contract_wasm` in governed contracts, or an instant upgrade by the same key voids it. (SOR-16, SOR-12; W3-09)
- **Calldata execution auth**: the governor authorizes sub-invocations with `authorize_as_current_contract`; entries must name the exact function and arguments and leave nothing usable after the call. (SOR-10, SOR-56)
- **Execution outside governance**: a permissionless executor that does not hold the auth itself forces the target's auth into a separate top-level entry anyone can run. (SOR-03)
- **Council powers**: the council can cancel but must not be able to cancel its own removal or settings changes that limit it; holders must be able to replace it. (W3-05, W3-94)
- **Renounce and admin transfer**: renouncing while a transfer is pending, and pending transfers in temporary storage that anyone can extend. (SOR-15, SOR-21; W3-05)
- **Execution budget**: a proposal whose calls exceed the network limits can never execute; check before queueing. (SOR-75; W3-94)

## Known findings
- Soroban Governor OtterSec: OS-SGR-ADV-00 (votes self-transfer mints tokens), ADV-01 (unsorted `vote_ledgers` with binary search), ADV-02 (supply checkpoints in temporary storage expire before close), ADV-03 (zero grace period), ADV-04, ADV-05 (council cancels settings proposals): https://github.com/script3/soroban-governor/blob/main/audits/soroban_governor_audit_final.pdf
- soroban-governor fixes d0a9387 (upgrade proposals limited to the security council), b616d59 (holders can remove a malicious council), 99498d3 (storage TTL): https://github.com/script3/soroban-governor
- OZ stellar-contracts v0.7 M-01 (default burn bypasses votes checkpoint), M-04 (quorum override ignored by snapshot), v0.8 M-02; fix 0195180 (renounce rejected while a transfer is pending): https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits
- Reflector DAO Certora L-01..L-05 (one admin for upgrades and operations, no events, duplicate operators): https://www.certora.com/reports/reflector-security-assessment-v1
- Matrixdock XAUm Runtime Verification A1 (timelock delay unset at deploy reads as 0): https://github.com/runtimeverification/publications
- Volta wallet Zellic Disc. 4.4 (an upgrade proposal cannot check on-chain that the WASM hash was uploaded): https://github.com/Zellic/publications
