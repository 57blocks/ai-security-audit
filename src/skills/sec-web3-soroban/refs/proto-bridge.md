# sec-web3-soroban protocol page: bridge

Chain-agnostic principles (source verification, replay, encoding, finality, rate limits) live in [sec-web3-common proto-bridge](../../sec-web3-common/refs/proto-bridge.md) and W3-52..55, W3-88. This page covers bridges and general message passing on Soroban. Back to [SKILL.md](../SKILL.md).

## Typical architecture on Soroban
- **Gateway / endpoint** contract that verifies a signer set or DVN signatures and records approved messages (Axelar `AxelarGateway`, LayerZero endpoint v2), then an **executor** step where an application contract consumes the approval (`validate_message` / `execute`, `lz_receive`).
- **Token service** on top (Axelar Interchain Token Service, Allbridge Core pools, Spectra, HOT locker): lock or burn on one side, mint or release on the other, often deploying a SAC or a custom token per remote token, with flow limits per token.
- **Relayers** submit approvals and executions; a gas service collects fees for the destination. Signer rotation and upgrades go through governance messages from the hub chain.
- Remote addresses are strings or bytes whose format depends on the messenger (strkey for Axelar, 32-byte hex for LayerZero). Stellar addresses carry a kind (account `G…` or contract `C…`), which the wire format may drop.

## Invariants to write down
1. A message executes at most once, and only if its source chain **and** source address are the trusted remote for that application.
2. Every message the source side accepted can be executed on Stellar, or refunded; nothing becomes permanently unexecutable.
3. Minted or released amount = amount locked or burned on the source, after decimal conversion, for every route.
4. Rate-limit semantics (unset, 0, window length, net flow) are identical on both sides, and the window state survives for the whole window.
5. Upgrades and signer rotations cannot run without the migration or the governance path they belong to.

## Checks
- **Source checks**: compare both `source_chain` and `source_address` with the stored trusted remote, in the format of the messenger in use; rotating messengers must not strand in-flight messages. (W3-52; SOR-81)
- **Replies and error callbacks**: a reply, response or error message for a pending request must be bound to the original request on every field: the network it came from and the dApp that sent the request (the reply's `to`), not only the network. An entry point that takes the relaying connection as a `sender: Address` argument must call `sender.require_auth()` before comparing it with the configured connection; otherwise anyone can name the connection and trigger error handling or rollbacks (a refund of a deposit that also completed on the other chain).
- **Approve / execute idempotency**: mark executed before calling the application; deleting the record after execution removes replay protection; never keep replay markers only in temporary storage. (W3-53, W3-25; SOR-24)
- **Executable return type**: `env.invoke_contract::<()>` on an application that returns a value traps; call with `Val` or `try_invoke_contract` and handle the result, or the message is stuck. (SOR-77, SOR-32)
- **Swallowed results**: `let _ = client.try_x(..)` or `let _ = fallible(..)` on an execute path marks the message done without effect. (SOR-32)
- **Inbound validation that cannot be retried**: strict checks (metadata length, ASCII, enum ranges) on payloads already approved upstream must normalize or offer a recovery path. (SOR-88; W3-75)
- **Event size**: events that embed the user payload revert above the network event-size limit (check `stellar network settings`), so execution fails; emit a hash. (SOR-75, SOR-46)
- **Flow limits in temporary storage**: set an explicit TTL ≥ window (with margin), or the counter expires and reads back as 0 mid-window and the limit resets. Never shorten the TTL below the window to fit `max_ttl()` (temporary `extend_ttl` beyond it errors, and a clamped TTL reopens the reset): when the window can exceed the network max TTL, keep the counter in persistent storage or store the epoch id in the value and reject a counter from another epoch on read. Avoid overflow in net-flow maths when the limit is large. (SOR-18, SOR-21, SOR-22; W3-88)
- **Address formats**: reject a `G…` account where a contract sender is required; keep the account/contract tag when encoding a Stellar `Address` for another chain; reject zero recipients and `destination_chain == self`. (SOR-81; W3-54, W3-97)
- **Signature verification cost**: `secp256k1_recover` per signer in a loop can exceed the instruction limit for large signer sets; bound the set or verify a threshold subset. (SOR-75, SOR-60)
- **Signer and message domains**: different payload types (deposit, withdraw, governance) signed by the same keys need distinct domains; nonce windows must match across chains. (SOR-09, SOR-86; W3-29)
- **Upgrade through a wrapper**: an upgrader that does not authenticate its caller turns the target's `upgrade` auth into a separate top-level entry anyone can run without `migrate`. (SOR-03, SOR-13)
- **Bridged token interface**: SAC-compatible tokens must implement `authorized`, `set_authorized` and `clawback` without `todo!()`, or integrators trap. (SOR-42)
- **Fees and refunds**: gas refunds go to the user, not the messenger contract; mutable bridge fees need a user-supplied maximum. (W3-62, W3-47)
- **Remote token deployment**: deploying a SAC for a classic asset that already has one traps, and a pre-deployed SAC can block onboarding; custom bridged tokens must have the token service as their only minter. (SOR-64, SOR-79)
- **Trusted-remote and messenger updates**: changing trusted addresses, messengers or signer sets should be timelocked and emit old and new values. (SOR-46, SOR-16; W3-47)

## Known findings
- Axelar amplifier-stellar OtterSec (bench soroban-8): OS-AXT-ADV-00 (upgrader without caller auth skips migrate), ADV-01 (`invoke_contract::<()>` traps), ADV-02 (event size strands transfers), SUG-00.3: https://github.com/axelarnetwork/audits/blob/main/audits/2025-04%20axelar_cgp_soroban_stellar_audit_final.pdf ; fixes 2c48c5a (return `Val`), 6bcf034 (normalize inbound metadata), 18989f0 (explicit TTL on flow entries), 91533fc (revert on execute error), 53a2fee, de56e86: https://github.com/axelarnetwork/axelar-amplifier-stellar
- Axelar FYEO FYEO-AX-SOR-01, 03, 04: https://github.com/axelarnetwork/audits/blob/main/audits/2025-01%20FYEO_Soroban.pdf
- LayerZero Stellar endpoint C4: L-01, L-05, NC-02/NC-08 (account sender accepted, address kind dropped on the wire), NC-05: https://code4rena.com/reports/2026-04-layerzero-stellar-endpoint
- Spectra Bridge Certora M-01, M-02 (messenger-specific trusted remote), M-03, M-04 (rate-limit 0 semantics), L-06: https://certora.cdn.prismic.io/certora/ail5tAeQX7-eXLdH_Certora-SpectraBridge-AuditReport.pdf
- HOT Bridge Veridise V-HOTB-VUL-001 (no domain separation between deposit and withdraw), 5.3.3, 5.3.4: https://veridise.com/wp-content/uploads/2025/10/VAR_Stellar_250715_HOT_DAO-V2.pdf
- Allbridge Core Quarkslab INFO-2 (user token called before pool mapping check), INFO-6: https://allbridge.io/assets/docs/reports/24-01-1500-REP-Allbridge%20Soroban%20Bridge-v1.2.pdf
