# sec-web3-soroban items: custom accounts and smart wallets

Part of [sec-web3-soroban](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOR-06 `__check_auth` does not verify `signature_payload` · default P0
- **What to look for**: the `__check_auth` of a custom account (smart wallet/multisig/passkey) verifies a custom message, a fixed string, or a hash carried in the signature arguments, rather than the `signature_payload` passed by the host; or the verification result is ignored (a hand-written check returns `bool` but it is not checked).
- **Also check**: the `signatures` argument and the CAP-71 delegated-signer list are supplied by whoever assembles the transaction, so only `signature_payload` (and what is hashed together with it) is signed; any selector inside `signatures` must be bound as in SOR-58 (OpenZeppelin/stellar-contracts@4529d70). With delegation, nested delegates receive the top-level account's `signature_payload` and contexts, not a payload of their own (rs-soroban-env@0c99950e `auth.rs:1026-1060` `delegate_account_auth`).
- **How to confirm**: whether a signature for operation A can pass authorization for operation B.
- **False positives**: uses the SDK `ed25519_verify` / `secp256r1_verify` (traps on failure) directly on `signature_payload`.
- **Fix**:
  ```rust
  fn __check_auth(env: Env, payload: Hash<32>, sig: BytesN<64>, ctx: Vec<Context>) -> Result<(), AccError> {
      let pk: BytesN<32> = env.storage().instance().get(&DataKey::Owner).ok_or(AccError::NoOwner)?;
      env.crypto().ed25519_verify(&pk, &payload.into(), &sig); // must be the payload
      enforce_policy(&env, &ctx)?;
      Ok(())
  }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §11, development.md "Custom accounts"

### SOR-07 `__check_auth` ignores `auth_contexts` or its policy can be bypassed · default P1
- **What to look for**: a wallet claiming limits/allowlists/session keys does not iterate `auth_contexts` to check `Context::Contract(ContractContext { contract, fn_name, args })`; only checks the first context; allows the deployment contexts `Context::CreateContractHostFn` or `Context::CreateContractWithCtorHostFn` by default (or `continue`s past them); calls `require_auth` on the account itself inside `__check_auth`; no cap on the number of signers (verification cost adds up on every transaction).
- **Also check**: (a) since soroban-sdk 28 the `executable` in both deployment contexts can be `ContractExecutable::ExternalRef` (CAP-85, protocol 28): an exhaustive `match` needs a new arm and an explicit decision on whether to authorize deployments from executable references; accounts built with an older SDK panic when unpacking it (rs-soroban-sdk@bd6cc60f `_migrating.rs` v27→v28 item 6). (b) `ContractContext.args` holds only the call's arguments, with no `Env` slot; index checks written against hand-built test contexts are off by one (OpenZeppelin/stellar-contracts@980a8ae). (c) Policies must check which signers actually authenticated, not only amounts (OZ stellar-contracts v0.5.0 audit H-02). (d) The contract and function names in contexts are chosen by the caller; deny unlisted functions (SOR-62).
- **How to confirm**: sign an authorization containing multiple contexts with a restricted session key, and see whether the second context, or a deployment context, escapes the limit.
- **False positives**: the wallet is by design single-signer with full authority, and this is documented.
- **Fix**: match on every context and every `ContractExecutable` variant -> return `Err` for anything not explicitly allowed; cap `signers.len() <= MAX_SIGNERS`; accumulate limits across contexts rather than judging each one alone.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §11, §10; development.md "Custom accounts"; rs-soroban-sdk@bd6cc60f `soroban-sdk/src/auth.rs:146-150` (`Context` variants), `lib.rs:1279-1284` (`ContractExecutable`)

### SOR-08 CAP-71 delegated signers not validated · default P0
- **What to look for**: since protocol 27 (CAP-71-01), `env.custom_account().get_delegated_signers()` (host fn `get_delegated_signers_for_current_auth_check`) returns the delegate addresses from the transaction's auth entry, unsanitized user input; calling `env.custom_account().delegate_auth(&addr)` (host fn `delegate_account_auth`) on them without checking membership lets anyone choose "who signs for me". Both may only be called inside `__check_auth`.
- **Also check**: what the host does and does not guarantee: the list is sorted with no duplicate addresses, each delegate can be used once per `__check_auth`, and `delegate_auth` panics if the address was not supplied; it does not check that the delegate belongs to the account, that enough distinct delegates were used to meet a threshold, or that the delegate is not the account itself, a context contract or a partner that delegates back (SOR-51, GHSA-jpg9-m7w4-c7wc). Delegates nest: a C-address delegate's own `__check_auth` runs with the top-level payload and contexts.
- **How to confirm**: the attacker supplies their own address as a delegate in the transaction (`SorobanAddressCredentialsWithDelegates` built with `env.set_auths`); does `__check_auth` pass?
- **False positives**: every address is first compared against the registered delegate set in storage, and the threshold counts distinct registered delegates.
- **Fix**:
  ```rust
  let mut used = 0u32;
  for d in env.custom_account().get_delegated_signers().iter() {
      if !is_registered_delegate(&env, &d) || d == env.current_contract_address() {
          return Err(AccError::UnknownDelegate);
      }
      env.custom_account().delegate_auth(&d);
      used += 1;
  }
  if used < threshold(&env) { return Err(AccError::Threshold); }
  ```
- **Source**: rs-soroban-sdk@bd6cc60f `soroban-sdk/src/custom_account.rs:255-326`; rs-soroban-env@0c99950e `auth.rs:1026-1110`, 2092-2125, 2238-2270; CAP-71-01 https://github.com/stellar/stellar-protocol/blob/master/core/cap-0071-01.md

### SOR-58 `__check_auth` trusts unsigned fields of its `signatures` argument (rule ids, signer lists, verifier addresses, deadlines) · default P1 (P0 when the downgrade moves funds without the required signatures)
- **What to look for**: a `signatures` value that is a struct (`AuthPayload`, `Signatures { context_rule_ids, signers, .. }`) whose fields pick the rule or policy, the set of counted signers, the verifier contract to call, or a `valid_until` deadline, while signers sign only `signature_payload`; `verifier.verify(..)` calls made for every supplied signer before filtering to the signers the selected rule needs. Why it works: `signature_payload` hashes network id, nonce, expiration and the invocation tree, never the `signatures` value. A fee sponsor, relayer or anyone holding the signed entry can swap the selector fields after signing (pick a weaker rule, drop a deadline) and append junk signers whose verifier contracts run arbitrary code inside the auth path (SOR-50).
- **How to confirm**: build a real entry with `env.set_auths`, signed under rule R1 (2-of-3); change only `context_rule_ids` to R2 (1-of-1 session key) and resubmit. Success confirms it.
- **False positives**: the signed digest is `sha256(signature_payload ‖ to_xdr(selectors))` and every signer signs that digest; unknown signers are rejected before any external call.
- **Fix**:
  ```rust
  let digest = env.crypto().sha256(&(payload.to_bytes(), sigs.rule_ids.clone()).to_xdr(&env));
  let rule = load_rule(&env, &sigs.rule_ids)?; // allowed signers come from storage
  for s in sigs.signers.iter() { if !rule.has(&s.id) { return Err(AccError::UnknownSigner); } }
  for s in sigs.signers.iter() { verify(&env, &s, &digest)?; } // external calls only after filtering
  ```
- **Source**: OZ stellar-contracts v0.7.0 RC audit H-01, M-06 https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits (fix OpenZeppelin/stellar-contracts@4529d70); RV Moonlight 1093 (`valid_until_ledger` not provider-signed, Stellar Security Portal)

### SOR-59 Smart-account self-reentry: `__check_auth` runs inside the account's own half-executed function · default P0 (wallets that mutate before self-auth; P2 for instance writes in `__check_auth` that rely on pre-protocol-25 behaviour)
- **What to look for**: self-admin functions (`add_signer`, `set_threshold`, `add_policy`, `upgrade`) that write storage and only then call `env.current_contract_address().require_auth()`; `__check_auth` that reads signer sets or limits the outer function may already have changed; `__check_auth` that writes counters, nonces or spending totals to instance storage. Why it works: re-entry is blocked for every contract on the stack with one exception: the host calls `__check_auth` with `ContractReentryMode::SelfAllowed` (rs-soroban-env@0c99950e `builtin_contracts/account_contract.rs:160-168`), and for an immediate self re-entry it first runs `persist_instance_storage()` so the re-entered call sees the outer frame's instance changes (`host/frame.rs:1163-1168`). So `fn add_signer(e, k) { save(k); e.current_contract_address().require_auth(); }` lets an attacker add their key and then authenticate with it. Protocol 25 fixed two host bugs here (SDF, 2025-12): `__check_auth` instance writes could be lost when the outer function also wrote instance storage, and a re-entered `__check_auth` could see stale instance data. The current host persists before re-entry and reloads parent frames of the same contract when the inner frame flushes (`frame.rs:577-590`, `maybe_reload_instance_storage_on_frame_pop` 1302-1325).
- **How to confirm**: use the real `__check_auth`, not `mock_all_auths`: call `add_signer(attacker_key)` with an entry for the wallet signed only by `attacker_key` via `env.set_auths`; success confirms it. For instance-storage state, check which protocol the target network runs.
- **False positives**: `require_auth` is the first statement and nothing it reads was written earlier in the same invocation.
- **Fix**: authenticate first, mutate after; keep counters and nonces used by `__check_auth` in persistent entries keyed per signer, and write them only after verification has succeeded.
- **Source**: rs-soroban-env@0c99950e (paths above); SDF stellar-dev announcement 2025-12-03/04 https://groups.google.com/g/stellar-dev/c/7AWzZjrNbH8

### SOR-60 Signer identities not canonicalized or deduplicated; malleable verification · default P1 (P0 when aliasing meets a multisig threshold)
- **What to look for**: external signer keys stored as raw `Bytes` with no length check or canonical form (extra bytes silently truncated, compressed vs uncompressed P-256 points, padding); uniqueness checked on encoded bytes; a `Vec` of signatures counted toward a threshold without deduplicating keys; replay markers keyed on signature bytes instead of the message hash; non-standard pre-hashing (keccak before ed25519 or P-256); normalization such as lowercasing a recovered 20-byte address; `CryptoHazmat::secp256k1_recover` or `secp256r1_verify` (feature `hazmat-crypto`) on a caller-supplied 32-byte digest rather than a hash the contract computed. Why it works: one physical key registered or presented N times counts N times. The host's `secp256r1_verify` and `secp256k1_recover` reject high-S signatures and recovery ids above 3 (rs-soroban-env@0c99950e `crypto/mod.rs:186`, 215-235; `host.rs:3057`, 3072), and `ed25519_verify` traps on failure; verifiers written in contract code, or Ethereum-style `v` in 27..=30 mapped by hand, get none of that. ECDSA recovery on a digest the attacker chooses lets them forge signatures.
- **How to confirm**: register the same key twice in two encodings, or submit the same `(key, sig)` twice, and check whether the threshold is met; feed a high-S or `v = 29` signature to any hand-written verifier.
- **False positives**: keys are canonicalized and length-checked at registration, the signer set is a `Map` keyed by canonical key, and verification uses host functions on a contract-computed hash.
- **Fix**: canonicalize and bound key size on registration; dedupe signers before counting; key replay markers on the message hash; hash with SHA-256 the way the signing device does; avoid hazmat crypto on untrusted digests.
- **Source**: OZ stellar-contracts v0.5.0 audit C-03, M-11, M-13; v0.5.0 Re-Audit M-01 (https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits); OpenZeppelin/stellar-contracts@239a2a7; Pyth Pro Stellar Zellic 2026-08 3.4; LayerZero Stellar C4 2026-04 NC-09 https://code4rena.com/reports/2026-04-layerzero-stellar-endpoint; bench soroban-3 Peridot Halborn HAL-57; rs-soroban-sdk@bd6cc60f `crypto.rs:169-190`, 340-350

### SOR-61 Rule, signer and policy lifecycle breaks account invariants · default P1
- **What to look for**: config changes (add or remove signer, policy or rule; change expiry or threshold) checked only at creation: a rule with zero signers and zero policies that matches everything by vacuous truth; a threshold policy stored as N that is not updated when signers are added (N-of-M silently weakens) or removed (permanent lock); removing or letting expire the last rule; unbounded or duplicate rules that push `__check_auth` over budget; rule-id counters never reclaimed against a hard maximum; policies (separate contracts) not notified of signer changes. Why it works: all account administration goes through the account's own `__check_auth`, so any state that makes it unsatisfiable is unrecoverable, and any state that makes it vacuous gives the account away.
- **How to confirm**: script the lifecycle in tests: create a rule, remove all its signers, then authorize a transfer with no signatures; remove signers until `threshold > signers.len()` and try to add one back; add rules until `cost_estimate()` of a `__check_auth` call exceeds limits.
- **False positives**: every mutation re-validates `threshold <= signers.len()`, non-empty rules and a minimum of one admin path; counts are bounded.
- **Fix**: enforce the invariants on every mutation, not on creation only; reject empty rules; keep thresholds relative or recompute on change; bound rule and signer counts; never allow removing the last admin rule.
- **Source**: OZ stellar-contracts v0.5.0 audit H-02, H-03, M-08; v0.5.0 Re-Audit H-01; v0.8.0 RC audit L-02 (https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits)

### SOR-62 Policy semantics: allow-by-default function names, wrong `args` indices, missed deployment contexts, per-call caps, zero-amount paths · default P1
- **What to look for**: policies that inspect only listed `fn_name`s (only `borrow` is checked, so `withdraw` / `transfer` / `approve` pass); `ContractContext.args[i]` indexed as if slot 0 were `Env`; loops that `continue` (or `return Ok(())`) on `CreateContractHostFn`, `CreateContractWithCtorHostFn`, `ExternalRef` executables or contexts with empty `args`; spending limits enforced per call instead of per window (repeat the capped call); windows counted in ledgers with a wrong ledgers-per-day constant; zero-amount or negative-amount paths that skip accounting. Why it works: `auth_contexts` lists every contract call and deployment the entry authorizes, chosen by the caller; any context the policy does not positively validate is approved.
- **How to confirm**: with a session key limited to `transfer <= 100`, authorize (a) `transfer(150)` split as two contexts, (b) `approve(spender, i128::MAX)`, (c) a `CreateContractWithCtorHostFn` deploy; each should fail. Use real contexts from a recorded run, not hand-built ones.
- **False positives**: the policy is default-deny for unknown contracts, functions and context types, and limits accumulate in storage per window.
- **Fix**: default-deny; decode args by the callee's real signature; reject deployment contexts unless explicitly allowed; cumulative windowed limits keyed by timestamp or ledger with a checked constant.
- **Source**: bench soroban-3 Peridot Halborn HAL-34, Stellar Security Portal 1051, 1074; RV Moonlight 1095; OpenZeppelin/stellar-contracts@980a8ae, @ce548e0; kalepail/passkey-kit@0563520, @ba8ff78

### SOR-63 WebAuthn / passkey verification gaps · default P1
- **What to look for**: a passkey verifier (in the account or an external verifier contract) that does not check that `clientDataJSON.challenge` equals base64url(`signature_payload`) (or the SOR-58 digest); does not check `type == "webauthn.get"`; ignores the UP / UV flags in `authenticatorData`; does not validate the 65-byte uncompressed P-256 public key at registration (any 65 bytes accepted locks the wallet); trusts a verifier contract address taken from the signature or from a mutable registry. Why it works: the host only checks the P-256 signature over the hash the contract passes in; everything that ties the WebAuthn assertion to this Soroban payload and this user is contract logic. Both reference verifiers deliberately skip `origin` and `rpIdHash` and rely on the authenticator's RP binding, and passkey-kit requires UP but not UV; these are accepted trade-offs only when the wallet documents them, so do not report them as bugs by themselves.
- **How to confirm**: replay one assertion with a different `signature_payload` (challenge mismatch); flip the UV bit; register a key that is not on the curve; point the signer at a verifier contract that always returns true.
- **False positives**: the verifier is a pinned, audited contract (or library) that performs these checks, and the verifier address is fixed per signer at registration with admin auth.
- **Fix**: check challenge, type and the UP (and UV where required) flags; validate the point at registration; pin verifier addresses in storage; document the RP-binding assumption if `rpIdHash` and `origin` are not checked.
- **Source**: OpenZeppelin/stellar-contracts@c98fb34 `packages/accounts/src/verifiers/webauthn.rs` (checks and documented omissions); kalepail/passkey-kit@3095374 `contracts/smart-wallet/src/verify.rs`; RV Moonlight 1086 (unvalidated P-256 key, Stellar Security Portal)
