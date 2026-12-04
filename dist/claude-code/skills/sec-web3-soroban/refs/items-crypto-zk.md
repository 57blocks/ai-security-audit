# sec-web3-soroban items: cryptography, ZK verifiers and message encoding

Part of [sec-web3-soroban](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOR-83 BN254 / BLS12-381 field and point validation: unreduced `Fr`, unchecked points · default P1 (P0 when the comparison or point gates nullifiers, authorization or minting)
- **What to look for**:
  - equality, map keys or "already used" checks on scalar values from user input: `Fr` compared with `==` on soroban-sdk < 22.0.11, 23.0.0–< 23.5.3, 25.0.0–< 25.3.0 (GHSA-x2hw-px52-wp4m: `Fr` compared raw `U256` values, so `x` and `x + r` were different although equal in the field, while host arithmetic always returns reduced values); on any SDK version, nullifiers, commitments or public inputs stored or compared as `U256` / `BytesN<32>` **before** conversion to `Fr`, where `x` and `x + r` are two keys for one field element;
  - `U256` values passed to `poseidon_permutation` / `poseidon2_permutation` above the field modulus, which the host silently reduces (SOR-85);
  - points taken from input with `G1Affine::from_bytes` / `Bn254G1Affine::from_bytes` (no validation at construction) and then stored, hashed, compared or registered as keys **without** going through a host operation; validation only happens when a host function consumes the point, and a point that is never consumed is never checked;
  - BLS12-381 points produced by `map_fp_to_g1` / `map_fp2_to_g2` (on the curve, not in the subgroup) or accumulated with unchecked adds and stored for later use without `is_in_subgroup` / `checked_add`;
  - the point at infinity accepted as a public key, commitment or verification-key element (an identity key can make an aggregate or pairing check trivially true);
  - non-canonical encodings of the same point or key accepted as distinct entries (SOR-60).
- **How to confirm**: check the SDK version in `Cargo.lock` against GHSA-x2hw; in a test, submit `x + r` for a nullifier or public input already used as `x` and see whether it is accepted; register a point with invalid bytes (or the identity) where the contract stores keys, then use it.
- **False positives**: all scalars are converted to `Fr` on a patched SDK before any comparison or storage, and all points are passed through a host operation or an explicit `g1_is_on_curve` / `is_in_subgroup` check before being stored.
- **Fix**: upgrade the SDK; reduce or reject scalars `>= r` at the boundary (`if v >= r { return Err(..) }`) and key nullifiers by the canonical `Fr` bytes; validate points on registration (`g1_is_on_curve` for BN254 G1, which implies subgroup membership; `is_in_subgroup` for BLS12-381 G1/G2; BN254 G2 has no standalone check in the SDK, so keep G2 elements fixed in the verification key or validate them through `pairing_check`) and reject the identity where it has no meaning.
- **Source**: GHSA-x2hw-px52-wp4m (https://github.com/stellar/rs-soroban-sdk/security/advisories/GHSA-x2hw-px52-wp4m); rs-soroban-sdk@bd6cc60f `src/crypto/bn254.rs`, `src/crypto/bls12_381.rs`; CAP-59, CAP-74 ("No G1 subgroup check"), CAP-80 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0080.md); OpenZeppelin/stellar-contracts@8584761 (unvalidated curve points), @5dc04f4 (non-canonical encodings)

### SOR-84 ZK verifier contracts: statement not checked, replay, curve/system mismatch, non-ZK proofs, setup · default P0 (P1 when the proof gates no funds or identity)
- **What to look for** (chain-agnostic principles in sec-web3-common [refs/proto-zk-privacy.md](../../sec-web3-common/refs/proto-zk-privacy.md); these are the Soroban specifics):
  - the verifier returns `true` and the caller acts without checking what the public inputs mean: whose proof it is (account / recipient / relayer fee bound into the inputs), which Merkle root (from the contract's root history), which action and amount;
  - no nullifier set, or nullifiers kept in temporary storage or deleted after use (SOR-24), so a valid proof is replayed;
  - the verification key passed as a call argument (the official `groth16_verifier` example does this for demonstration) instead of being fixed in the constructor or behind governance;
  - `pub_signals.len() + 1 != vk.ic.len()` not checked;
  - the circuit's curve differs from the verifier's (Circom's default `bn128` is BN254; a BLS12-381 verifier rejects it, a mismatched key/curve pair in a wrapper can be misrouted);
  - Noir/UltraHonk proofs verified with the current `rs-soroban-ultrahonk` verifier, which supports only the **non-zero-knowledge** flavour: private circuit inputs are not hidden, so a privacy feature built on it leaks them;
  - RISC Zero Groth16-wrapped receipts where the image ID and journal are not bound through the receipt-claim digest that forms the public inputs;
  - a Groth16 phase-2 setup with a single contributor (development ceremony) used in production;
  - verifier versions whose audited revision differs from the deployed one, or verifier crates linked through non-optional features (SOR-47).
- **How to confirm**: list the public inputs and, for each, the contract code that checks it against state or the caller; replay a valid proof; submit a valid proof for another recipient; check the toolchain flags (`--oracle_hash keccak`, no `--zk`, `-p bls12381`) against the verifier; read the setup transcript.
- **False positives**: the verifier is called only for a statement with no value attached and the result is advisory.
- **Fix**: fix the verification key at deploy; bind recipient, action, amount, chain/contract and nonce into the public inputs and check each; keep a persistent nullifier set and a bounded root history; use a Groth16 stack for anything that must stay private until the UltraHonk verifier supports the ZK flavour; use a multi-party ceremony.
- **Source**: stellar/stellar-dev-skill@fb63412 skills/zk-proofs/SKILL.md (Pitfalls, Noir walkthrough "Non-ZK only", RISC Zero walkthrough); stellar/soroban-examples groth16_verifier; NethermindEth/rs-soroban-ultrahonk README; OpenZeppelin/stellar-contracts@6ec4dee (ZK registration proof not bound to the account); CAP-74, CAP-80

### SOR-85 Poseidon / Poseidon2: parameters, padding, domain separation, V1 collision · default P1 (P0 when the hash defines nullifiers or Merkle leaves that release funds)
- **What to look for**:
  - direct use of `env.crypto().poseidon_permutation` / `poseidon2_permutation` (CAP-75): these are permutations, not hash functions. The contract must build the sponge or compression itself and pass the field, state size `t`, S-box degree `d`, full and partial round counts, MDS / diagonal matrix and round constants **exactly** as the circuit uses them; any mismatch gives roots that never match the circuit (DoS) or an ad-hoc construction with no security proof;
  - `soroban-poseidon` 25.0.0 `PoseidonSponge` / `poseidon_hash` with fewer inputs than the rate (`inputs.len() < t - 1`): unused rate slots are zero-filled, so `hash([a]) == hash([a, 0])` (GHSA-g2p6-hh5v-7hfm); fixed in 25.0.1 by requiring `inputs.len() == t - 1`; Poseidon2 encodes the length and is not affected;
  - no domain separation between uses (leaf vs internal node, commitment vs nullifier), so a value valid in one role is accepted in another;
  - input elements above the field modulus, which the host reduces silently (two `U256` values collide) (SOR-83);
  - git dependencies on `soroban-poseidon` pinned by branch (SOR-47).
- **How to confirm**: compare every parameter with the circuit source (circomlib or the Noir stdlib version in use) and compute one known test vector on chain and off chain; on 25.0.0, hash `[a]` and `[a, 0]` with the same `t` and compare; check that leaf and node hashing use different tags or arities.
- **False positives**: the contract only compares roots produced and checked inside the SNARK and never hashes on chain.
- **Fix**: use `soroban-poseidon` ≥ 25.0.1 with `t = inputs.len() + 1`, or Poseidon2; pin parameters as constants with a test vector from the circuit toolchain; add a domain tag per use; reject inputs `>= p`.
- **Source**: CAP-75 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0075.md); GHSA-g2p6-hh5v-7hfm (https://github.com/stellar/rs-soroban-poseidon/security/advisories/GHSA-g2p6-hh5v-7hfm); rs-soroban-sdk@bd6cc60f `src/crypto.rs` `poseidon_permutation` docs (silent reduction); stellar/stellar-dev-skill@fb63412 skills/zk-proofs/SKILL.md (Architecture patterns)

### SOR-86 Non-injective message or hash encoding · default P1 (P0 when the collision mints or releases funds)
- **What to look for**:
  - signed or hashed payloads built by appending `Bytes`, `String` or variable-length fields with no length prefix, type tag or separator (`sha256(account || memo || amount_bytes)`), so two different structured messages produce the same bytes;
  - several message kinds (deposit / withdraw, mint / burn, approve / execute) sharing one preimage format with no type discriminator, so a message signed for one kind is accepted as another, or used to consume another kind's nonce;
  - byte-identical messages for distinct actions collapsing into one key or one execution (SOR-71);
  - payloads missing the network passphrase hash (`env.ledger().network_id()`), the verifying contract address, or a nonce (SOR-09, W3-29, W3-30).
- **How to confirm**: write the encoding as a function of the structured fields and look for two inputs with the same output (move bytes between adjacent variable-length fields; reuse a deposit message as a withdrawal); in a test, sign one and submit the other.
- **False positives**: the preimage is the XDR of one `#[contracttype]` struct or enum that includes the message kind, and all fields are fixed-length or length-prefixed.
- **Fix**:
  ```rust
  #[contracttype]
  pub enum Msg { Deposit(DepositMsg), Withdraw(WithdrawMsg) }
  let digest = env.crypto().sha256(&(env.ledger().network_id(), env.current_contract_address(), msg).to_xdr(&env));
  ```
  XDR of a contract type is canonical and tagged; hash that instead of hand-concatenated bytes.
- **Source**: Runtime Verification Moonlight finding 1085 (`hash_payload` not injective), Veridise HOT Bridge findings 506 and 522 (hash collision mints to the attacker; no separation between deposit and withdrawal messages), both via stellarsecurityportal.com; Veridise HOT Bridge report (https://veridise.com/wp-content/uploads/2025/10/VAR_Stellar_250715_HOT_DAO-V2.pdf)

### SOR-87 Hand-written signature checks: algorithm choice and host API semantics · default P2 (P1 when it decides who can move funds)
- **What to look for**:
  - `env.crypto().ed25519_verify`, `secp256r1_verify` and the ML-DSA verifiers **trap** on an invalid signature instead of returning `false`; code written as `if verify(..) { .. } else { .. }` (via a wrapper) or a loop that tries several keys cannot work, and a batch where any submitter can add one bad signature reverts as a whole;
  - `secp256k1_recover`: the host accepts recovery ids 0–3 only; Ethereum-style `v = 27/28` must be mapped, and accepting several aliases of `v` for one signature breaks uniqueness checks; compare the recovered key with the expected one, never "any key that recovers";
  - the host rejects high-S ECDSA signatures (secp256k1 and secp256r1): passkey or HSM signatures must be normalized to low-S off chain, or users are locked out;
  - `CryptoHazmat` (feature `hazmat-crypto`) `secp256k1_recover` / `secp256r1_verify` take a raw 32-byte digest; if the digest comes from the caller instead of being hashed by the contract, signatures can be forged (the SDK's `Crypto` API takes `Hash<32>`, which only its hash functions produce) (SOR-60);
  - ML-DSA (CAP-87, implemented for Protocol 30, not live on mainnet at Protocol 29): the optional context string (≤ 255 bytes) is the signer's domain separation and must match; keys and signatures are large (1312–2592-byte keys, up to 4627-byte signatures), which counts against transaction size and CPU (SOR-75); code must not assume the host functions exist before the network upgrade.
- **How to confirm**: call the path with one bad signature among good ones; with `v = 27` and `v = 0`; with a high-S signature; trace where every digest passed to a hazmat function comes from.
- **False positives**: authorization goes through `require_auth` and account contracts; the custom check is only for off-chain attestations with no value.
- **Fix**: verify only the signatures you need, in a fixed order, and treat a trap as a rejected batch by design; normalize `v`; hash inside the contract; document the algorithm, encoding and context per message type.
- **Source**: rs-soroban-sdk@bd6cc60f `src/crypto.rs` (`ed25519_verify` "Panics", `ml_dsa_*_verify`, `CryptoHazmat` warnings); rs-soroban-env@0c99950e `soroban-env-host/src/crypto/mod.rs` (recovery id bound, low-S check); CAP-87 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0087.md)

### SOR-88 Inbound cross-chain or pre-approved messages rejected with no recovery path · default P2 (P1 when the message carries funds)
- **What to look for**: `execute` / `receive` handlers for messages already approved on the source chain or by the gateway (Axelar GMP / ITS, LayerZero lzReceive, bridge relays) that apply strict validation the source side did not apply (metadata length, ASCII-only names, decimals range, enum values, recipient type) and simply revert; gateways that mark a message consumed before the handler succeeds or forbid redelivery; handlers that can never succeed for a payload because of a size limit (events, SOR-75) or a return-type trap (SOR-77); approvals kept in temporary storage that expire before execution.
- **Mechanism**: the source chain has already burned or locked the funds; once the Stellar side rejects the message deterministically, no one can correct or resubmit it, so the transfer or the token onboarding is stuck for good.
- **How to confirm**: for each validation in the inbound handler, check whether the source chain enforces the same rule; build a message that passes the source rules and fails here, approve it in a test gateway and execute it; check whether a refund or retry path exists.
- **False positives**: the source chain enforces the same validation, or a failed message is recorded and refunded to the sender on the source chain.
- **Fix**: normalize or truncate where it is safe (names, metadata) instead of rejecting; record failed messages with a retry or refund path; validate on the source side before sending; do not consume an approval until execution succeeds.
- **Source**: axelarnetwork/axelar-amplifier-stellar@6bcf034 (strict metadata validation blocked inbound token deployment); bench soroban-8 Axelar amplifier-stellar OtterSec OS-AXT-ADV-01, OS-AXT-ADV-02 (https://github.com/axelarnetwork/audits/blob/main/audits/2025-04%20axelar_cgp_soroban_stellar_audit_final.pdf); sec-web3-common W3-52
