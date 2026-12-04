# sec-web3-move items: accounts, authenticators and signatures

Part of [sec-web3-move](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here. Chain-agnostic signature rules (nonce, domain, expiry, binding all parameters) are W3-28..31 in sec-web3-common; these items cover the Move mechanics.

### MOV-66 [Aptos] Custom account-abstraction authenticator accepts what it should not · default P0
- **What to look for**: a module used with account abstraction (AIP-104: registered per account with `account_abstraction::add_authentication_function`) or derivable AA (AIP-113: registered by governance with `register_derivable_authentication_function`) whose `authenticate(account: signer, auth_data: AbstractionAuthData): signer` function:
  - does not verify a signature over `auth_data.digest()` with a key bound to `account` (stored in the account's own resource, or for DAA re-derived from `derivable_abstract_public_key()`);
  - accepts several signature encodings or skips parsing errors (`option::none` treated as valid), or verifies the signature over caller-supplied bytes instead of the digest;
  - for x-chain DAA (SIWE/SIWS-style messages): rebuilds the human-readable message loosely, without the exact domain, chain id, digest and nonce, so a signature for another app or chain is accepted;
  - for DAA: identity parsing where two different identities serialize to the same `abstract_public_key`, so they derive the same account address;
  - lives in an upgradeable package controlled by someone other than the account owner (the upgrader can replace the authenticator and take every account using it).
- **How to confirm**: unit-test the function directly with `auth_data::create_auth_data(digest, wrong_sig)` and `create_derivable_auth_data(..)` for a different key, a different digest, and malformed bytes; every case must abort. The framework only checks that the returned signer has the same address; it does not check what the function verified.
- **False positives**: the module is the framework's own DAA implementation at a pinned version, used unchanged.
- **Fix**: verify `ed25519::signature_verify_strict` (or the scheme's equivalent) over exactly `*auth_data.digest()` with the key bound to the account; reject unknown formats; make the package immutable or governed by the account owners.
- **Source**: aptos-core@1d701f7ed4 aptos-move/framework/aptos-framework/sources/account/account_abstraction.move (`add_authentication_function`, `authenticate`, `derive_account_address`), auth_data.move; AIP-104 / AIP-113 https://aptos.dev/move-reference/mainnet/aptos-framework/account_abstraction ; corresponds to W3-28..31

### MOV-67 [General] Native signature verification misused in Move · default P0 (P1 when only a privileged signer set is affected)
- **What to look for**:
  - **[Sui]** `ecdsa_k1::secp256k1_verify` / `ecdsa_r1::secp256r1_verify` / `ecrecover` called with the wrong `hash` flag (0 = KECCAK256, 1 = SHA256) compared with how the signer hashed; `ed25519_verify` over a message without the Sui intent prefix when the signer used `signPersonalMessage`; pubkey → address derived without the scheme flag byte (`0x00` ed25519, `0x01` secp256k1, `0x02` secp256r1) before `blake2b256`;
  - **[Aptos]** `ed25519::signature_verify_strict` over raw bytes when the signer signed `SignedMessage<T>` (type-tagged BCS), or the reverse;
  - verifying concatenated fields (`amount || recipient || nonce` without BCS) so field boundaries are ambiguous; payloads not bound to recipient, caller, package/module address, chain and nonce, so they can be front-run or replayed on another deployment;
  - threshold loops that count duplicate signers, accept unknown keys, or return early once enough signatures passed without checking the rest.
- **How to confirm**: produce a signature off-chain with the SDK exactly as the client does and check the Move side accepts it; then flip one field, reuse a signer twice, and submit the same payload from another sender; each must abort.
- **False positives**: the signed payload includes the sender and a consumed nonce, and the threshold loop dedupes with a `VecSet`.
- **Fix**: sign and verify BCS of a typed struct that includes domain (package id or module address, chain id), recipient, amount, nonce and expiry; dedupe signers; use the right hash flag and test against SDK output.
- **Source**: RedStone Sui connector (Hacken, Feb 2025) "Early Return in Signer Threshold Verification": https://hacken.io/audits/redstone/sca-redstone-finance-sui-connector-feb2025/ ; Dexlyn Hyperlane on Supra (Hacken, Dec 2024) "Incorrect message signature verification parameters": https://hacken.io/audits/dexlyn/sca-dexlyn-hyperlane-monorepo-dec2024/ ; Claynosaurz (Certora) "claim_boosterpack() data signature isn't typed"; Lombard Sui (OtterSec, Feb 2025) "Preventing Minting via Front-Running Payload"; corresponds to W3-28..31

### MOV-68 [Aptos] Sequence-number uniqueness assumed while orderless transactions exist · default P2 (P1 when the assumption guards funds)
- **What to look for**: orderless transactions (AIP-123) carry a nonce and a short expiry instead of a sequence number; the framework advertises an expiry of at most 60 s (the prologue enforces 100 s). So:
  - `account::get_sequence_number(addr)` used on-chain as a nonce, a seed for `object::create_named_object` / resource accounts, a "one action per transaction" guard or a replay key: several orderless transactions see the same value;
  - off-chain services (relayers, indexers, sponsors) that treat `(sender, sequence_number)` or `(sender, nonce)` as a unique transaction ID; AIP-123 says the nonce is not unique over time, only within the replay window;
  - backends that assume transactions from one sender execute in submission order.
- **How to confirm**: grep `get_sequence_number` in Move and in backend code that keys records by sender + sequence; test two orderless transactions from one account in the same block.
- **False positives**: the value is used for display only; the code keys by transaction hash (`transaction_context::get_transaction_hash()`) or a counter it increments itself.
- **Fix**: keep an explicit per-user counter in the module; key off-chain records by transaction hash.
- **Source**: AIP-123 https://aptos.dev/build/aips/aip-123 ; aptos-core@1d701f7ed4 aptos-framework/sources/transaction_validation.move (`MAX_EXP_TIME_SECONDS_FOR_ORDERLESS_TXNS` = 100, comment "advertise ... 60 seconds"), nonce_validation.move
