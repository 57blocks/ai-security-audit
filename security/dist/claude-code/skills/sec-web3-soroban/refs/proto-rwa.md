# sec-web3-soroban protocol page: rwa

There is no separate sec-web3-common protocol page for real-world-asset tokens; the chain-agnostic principles are W3-01, W3-46 (privileged movement of user funds), W3-86 (checks on every path) and W3-75 (two-sided flows), plus [proto-stablecoin](../../sec-web3-common/refs/proto-stablecoin.md) for mint and redeem against off-chain reserves. This page covers regulated and permissioned assets on Stellar and Soroban. Back to [SKILL.md](../SKILL.md).

## Typical architecture on Soroban
- **Classic regulated asset + SAC**: the issuer account sets `AUTH_REQUIRED` and `AUTH_REVOCABLE` (often `AUTH_CLAWBACK_ENABLED`) and authorizes each holder's trustline; on Soroban the asset is used through its Stellar Asset Contract, where `authorized(id)`, `set_authorized`, `clawback` and `set_admin` map to the classic flags. SEP-8 adds an off-chain **approval server** that signs or revises each transaction before it can be submitted (https://github.com/stellar/stellar-protocol/blob/master/ecosystem/sep-0008.md).
- **OZ RWA token** (`stellar-contracts/packages/tokens/src/rwa`, a T-REX style port): a SEP-41 token with an identity verifier (identity registry, claim topics and trusted claim issuers), a compliance contract with modules registered per hook (`Transferred`, `Created`, `Destroyed`; e.g. country allow/restrict, max balance, supply limit, lockup, time-based transfer limits), operator functions `mint`, `burn`, `forced_transfer`, `recover_balance`, `set_address_frozen`, `freeze_partial_tokens`, and batch variants.
- **Issuer flows**: request-to-mint and request-to-redeem with off-chain settlement, NAV or price feeds, and a timelocked admin (e.g. Matrixdock XAUm).

## Invariants to write down
1. No balance moves, is created or is destroyed without the identity check and the compliance hook for that path, except on documented privileged paths (`forced_transfer`, `recover_balance`) that are access-controlled and evented.
2. Frozen addresses cannot send or receive; `balance - frozen_tokens` bounds what an address can move, on `transfer` and `transfer_from` alike.
3. Compliance module state (holder counts, per-period volumes, lockups) equals what the token's history implies.
4. Each mint or redeem request is executed at most once and can be cancelled or refunded if not executed.
5. Recovery moves everything tied to the lost account (balance, frozen amount, locks, identity) to the new one exactly once, and `lost != new`.

## Checks
- **Hooks on every path**: list `transfer`, `transfer_from`, `mint`, `batch_mint`, `burn`, `burn_from`, `forced_transfer`, `recover_balance` and SAC-admin mints; confirm each runs identity verification and the right compliance hook, or is a documented privileged bypass. (W3-86; SOR-40)
- **`authorized` only on transfer**: a custom token that checks `authorized` or the blocklist on `transfer` but not on `transfer_from`, `burn_from` or the spender. (W3-86; SOR-42)
- **Partial freeze**: transfers must respect `frozen_tokens`; recovery and forced transfer must move or clear the frozen amount consistently. (W3-24, W3-86)
- **Recovery**: `recover_balance(old, new)` with `old == new` must not double the balance; compliance and freeze state must survive recovery; expired locks pruned before merging. (W3-95, W3-26; SOR-70)
- **Identity registry and claims**: claim signatures bound to issuer, network and expiry; a missing claim from one issuer should not abort the whole check; duplicate registry entries handled. (SOR-09, SOR-60; W3-29, W3-85)
- **Compliance module storage**: per-holder and per-period counters in temporary storage expire mid-window; module lists and registry vectors grow without bound in one entry. (SOR-18, SOR-20, SOR-34)
- **SAC admin and issuer**: residual issuer signers, SAC admin handover order and clawback powers are trust assumptions to state; a token that mints through the SAC admin must update its own supply cap. (SOR-79, SOR-40; W3-86)
- **Request flows**: mint or redeem requests keyed by `hash(receiver, amount, nonce)` must keep a used-marker after execution, validate price and slippage, and offer cancel or refund. (W3-25, W3-75; SOR-24)
- **Timelocks and defaults**: delays read with `unwrap_or(0)` and never set at deploy give no protection. (SOR-23; W3-78)
- **SEP-8 integration**: the approval server is off-chain; on-chain code must still enforce authorization (trustline auth via SAC) rather than trust that every tx passed the server; wallets must show revised transactions. (SOR-40)
- **Privacy**: plaintext personal data in claims or registry entries is public forever. (W3-51)
- **Compliance module caller**: state-mutating module hooks (`on_transfer`, `on_created`, `on_destroyed`) can be called directly by anyone with a forged `token` argument; each must look up the compliance contract bound to that token and call `require_auth()` on it, because the token is not the module's direct caller. (SOR-02, SOR-01; W3-45)
- **Operator RBAC**: every privileged function takes an `operator`; confirm `operator.require_auth()` and a role check on the operator, not just one of them. (SOR-01, SOR-02)
- **Batch variants**: `batch_mint`, `batch_transfer`, `batch_forced_transfer` and batch freezes must check equal vector lengths and run the per-item checks of the single call for each item. (W3-85; SOR-35, SOR-34)
- **Swapping verifier or compliance contracts**: `set_compliance` and `set_identity_verifier` change the rules for every holder at once; require a timelock and events with old and new values. (SOR-16, SOR-46; W3-47)
- **Events**: forced transfers, freezes, partial freezes and recoveries must emit events carrying the amounts and both addresses, since they are the audit trail regulators read. (SOR-46)

## Known findings
- OZ stellar-contracts v0.5 C-01 (recovery with `lost == new` doubles balance), C-02, H-04 (identity check aborts on first missing claim), H-05 (claim signature lacks domain separation), M-01, M-03, M-15 (recovery clears freeze and compliance state), v0.5 re-audit M-02 (claims lack expiry), v0.3 M-01 (blocklist not enforced on spender), v0.7 M-02 (cap read from local supply while minting through SAC admin): https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits ; fix c98fb34 (prune expired locks before merging on recovery).
- Matrixdock XAUm Runtime Verification A1 (delays unset at deploy), A2 (request deleted after execution, re-mint possible), A3 (no cancel or refund), B1/B2: https://github.com/runtimeverification/publications
- soroban-invariant-fuzzer RWA demo (`authorized` checked on `transfer` but not `transfer_from`): https://github.com/robustfengbin/soroban-invariant-fuzzer
- OZ RWA compliance module notes (hook arguments are forgeable; authenticate the bound compliance contract): https://github.com/OpenZeppelin/stellar-contracts/tree/main/packages/tokens/src/rwa/compliance/modules
- SEP-8 Regulated Assets: https://github.com/stellar/stellar-protocol/blob/master/ecosystem/sep-0008.md
