# sec-web3-soroban protocol page: smart-wallet

Chain-agnostic principles (validation vs execution, modules and policies, session keys, recovery, paymasters) live in [sec-web3-common proto-aa-wallets](../../sec-web3-common/refs/proto-aa-wallets.md). This page summarizes custom accounts on Soroban; the item details are SOR-06..08 and SOR-58..63. Back to [SKILL.md](../SKILL.md).

## Typical architecture on Soroban
- A **custom account** is a contract with `__check_auth(env, signature_payload: Hash<32>, signatures, auth_contexts: Vec<Context>)`. The host calls it whenever `account.require_auth()` runs anywhere in the tx; it must verify signatures over `signature_payload` and decide per `Context` (contract call, contract creation) whether the signers present are enough.
- **OZ smart accounts** (`stellar-contracts/packages/accounts`): context rules select which signers and policies apply to which contexts; signers are `Signer::Delegated(Address)` (another account's `require_auth`, CAP-71 delegation) or `Signer::External(verifier, key_bytes)` checked by an ed25519, secp256k1 or WebAuthn verifier contract; policies (simple and weighted threshold, spending limit) are separate contracts; the signature argument is `AuthPayload { signers, context_rule_ids }`.
- **passkey-kit** (kalepail): a smart wallet whose signers are secp256r1 passkeys, ed25519 keys or policy contracts, each with an optional expiration, per-signer limits (which contracts and keys it may touch) and persistent or temporary storage (temporary signers act as session keys); admin functions call `env.current_contract_address().require_auth()`.
- **Factories** deploy one wallet per user from a pinned WASM; **relayers or fee sponsors** (OZ Relayer / Channels, launchtube-style services, fee-forwarder contracts) submit the user's signed auth entries and pay fees.

## Invariants to write down
1. Every field of the signature argument that selects rules, signers, verifiers or deadlines is bound by what the signers signed.
2. Each auth context is authorized by a rule whose signers actually signed this payload; unknown functions and context types are denied by default.
3. One key counts once toward any threshold, whatever its encoding.
4. Signer and rule changes keep the account controllable (no empty rule that allows everything, no lockout, thresholds ≤ signer count) and are authorized by the account itself before any state is written.
5. A sponsor or relayer never authorizes anything with its own account by submitting the user's transaction.

## Checks
- **Payload verification**: signatures checked against `signature_payload`, not against a value inside the signature argument. (SOR-06)
- **Unsigned selector fields**: rule ids, signer hints, verifier addresses and `valid_until` in the signature argument must be inside the signed digest (OZ fix: hash `signature_payload` with the rule ids). (SOR-58)
- **Context coverage**: policies keyed on `fn_name` must default to deny; `ContractContext.args` has no Env slot, so check argument indices against real host contexts; handle `CreateContractHostFn` and `CreateContractWithCtorHostFn` contexts. (SOR-07, SOR-62)
- **Delegation**: CAP-71 delegated signers come from the transaction and must be checked against the stored signer set; the host authorizes the direct caller implicitly, so a delegated signer or policy equal to the caller, or a delegation cycle, passes without keys. (SOR-08, SOR-51)
- **Canonical keys**: compressed vs uncompressed points, padded or truncated key bytes and duplicate entries must not count twice; enforce low-S and use the hash the verifier expects. (SOR-60)
- **WebAuthn**: challenge equals the payload, `type` is `webauthn.get`, `rpIdHash` and UP/UV flags checked, P-256 key validated, verifier contract pinned. (SOR-63)
- **Rule and signer lifecycle**: removing the last signer must not leave an empty rule that allows everything; threshold policies must be updated when signers change; bound the number of rules and signers and reclaim ids. (SOR-61; W3-05)
- **Self re-entrancy**: admin functions must call `current_contract_address().require_auth()` before writing storage; `__check_auth` must not rely on instance-storage writes (host bug fixed in protocol 25). (SOR-59)
- **Spending policies**: limits must be cumulative over a ledger window, cover zero-amount and `transfer_from`/`approve` paths, and use the right ledger count for a "day". (SOR-62, SOR-73)
- **Session keys**: temporary-storage signers expire with their TTL, which anyone can extend; store an explicit expiry and check it. (SOR-21, SOR-18)
- **Relayers and fee sponsors**: the sponsor must never be the source account of a tx whose auth tree includes `require_auth` for the sponsor (source-account credentials pass automatically); fee forwarders must approve exact amounts and leave no allowance before calling a user-chosen target. (SOR-54, SOR-56)
- **Resource limits**: one verifier call per signer and signer lists in one entry must fit the network limits (check `stellar network settings`). (SOR-75, SOR-20)
- **Implementation differences**: passkey-kit authorizes through per-signer limits on contract addresses; OZ through context rules and policy contracts. Do not apply one model's guarantees to the other when a wallet mixes code from both. (SOR-07, SOR-58)
- **Wallet upgrades**: `upgrade` must require the account's own auth, and factories must deploy only a pinned WASM hash so a wallet cannot be created with a weaker `__check_auth`. (SOR-12, SOR-65)
- **Testing**: confirm wallet findings with the real `__check_auth` and `env.set_auths(..)` signed entries; `mock_all_auths()` skips the code under review (see [poc-guide.md](poc-guide.md)). (SOR-06, SOR-07)

## Known findings
- OZ stellar-contracts audits (https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits): v0.5 C-03 (truncated verifier key aliases signers), H-02 (spending limit ignores authenticated signers), H-03 (empty rule allows all), M-05, M-08, M-11/M-13; v0.5 re-audit H-01 (rule id counter capped); v0.7 H-01 (rule selection downgrade via unsigned `context_rule_ids`), M-05, M-06 (attacker-chosen verifiers called).
- GHSA-jpg9-m7w4-c7wc (delegated signer passes when it is the direct caller): https://github.com/OpenZeppelin/stellar-contracts/security/advisories/GHSA-jpg9-m7w4-c7wc ; fixes 239a2a7 (key canonicalization), 4529d70 (auth payload digest), 980a8ae (context argument indices), ce548e0 (zero transfer), d09765f (delegation cycles).
- passkey-kit 0563520 (cumulative rolling-window allowance in the sample policy): https://github.com/kalepail/passkey-kit/commit/0563520
- SDF fee-bump bug disclosure (sponsor confused deputy): https://stellar.org/blog/developers/fee-bump-bug-disclosure ; authorization docs on source-account credentials: https://developers.stellar.org/docs/learn/fundamentals/contract-development/authorization
- Peridot Halborn HAL-34 (policy checks only `fn_name == "borrow"`), HAL-57 (no signer dedup), bench soroban-3: https://halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc
- Volta wallet Zellic 3.1, Disc. 4.3: https://github.com/Zellic/publications
