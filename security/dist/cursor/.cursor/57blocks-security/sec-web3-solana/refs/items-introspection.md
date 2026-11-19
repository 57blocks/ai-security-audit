# sec-web3-solana items: instruction introspection and signatures

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOL-28 Instructions sysvar introspection pitfalls · default P0
- **What to look for**: when introspection is used to enforce "instruction X must be in the same transaction" (flash loan repay checks, verify-then-execute, fee checks): (a) the sysvar address is not validated (SOL-07); (b) an **absolute** index `load_instruction_at_checked(0, ..)` is used instead of one relative to the current instruction; (c) the checked instruction's `program_id`, discriminator, accounts, and amount are not validated; (d) assuming introspection can see CPIs - it only sees **top-level** instructions, and the attacker can call you via CPI from an intermediate program (use `get_stack_height()` to detect CPI); (e) the same "repay" instruction is reused by multiple borrow instructions.
- **How to confirm**: put the target instruction in another position, replace it with a same-named instruction from another program, or call the entry point via CPI.
- **False positives**: —
- **Fix**: `let cur = load_current_index_checked(ix)?; let next = load_instruction_at_checked((cur + 1) as usize, ix)?; require_keys_eq!(next.program_id, crate::ID);` then validate discriminator + accounts + amount; bind each borrow to a unique repay index.
- **Source**: radar `unvalidated_instruction_introspection`; slowmist@1efbc2e9 Case Analysis (Wormhole)

### SOL-29 Incomplete introspection of Ed25519 / Secp256k1 precompile verification · default P0
- **What to look for**: the program decides a signature is valid because "the transaction contains an Ed25519Program instruction", but only checks the program id, not the instruction's offsets struct: `signature/public_key/message_instruction_index` can point to **another instruction's** data, and `num_signatures` can be more than one; the program then parses the "signer" and "message" from elsewhere, inconsistent with the data actually verified.
- **How to confirm**: build an Ed25519 instruction verifying the attacker's own (pubkey, msg), but make the program read the victim's pubkey / a different message.
- **False positives**: uses an audited library that fully parses the offsets and compares byte by byte.
- **Fix**: require `num_signatures == 1`; every offset's instruction index must point at the verifying instruction itself, using that precompile's own layout: Ed25519 and secp256r1 use `u16` indexes where `u16::MAX` means "this instruction"; secp256k1 uses `u8` indexes with no sentinel, so compare them with the precompile instruction's absolute index; extract pubkey / message via the offsets and compare byte by byte with the expected values; validate that instruction's `program_id` is the expected precompile (`ed25519_program`, `secp256k1_program` or `secp256r1_program`), and locate it with a relative index (SOL-28).
- **Also check**: signed price/quote payloads verified this way (SOL-74); the same binding requirement (every verified byte is the byte the program reads) applies to the secp256k1 and secp256r1 precompiles, each with its own offsets layout.
- **Source**: Solana Docs "Ed25519 Program" (offsets struct); Zellic 2025-01 Pyth Lazer audit (Critical: wrong signature/public-key/payload offset checks let an attacker forge a trusted signer's price); Rain, 2026-08-28, about $1.1M: unchecked Ed25519 instruction offsets allowed signature forgery (Verichains analysis)

### SOL-30 Off-chain signatures without domain separation and replay protection · default P0 (W3-28/29/30)
- **What to look for**: signed messages for permit / airdrop claim / relayer / oracle push do not include a nonce, program id, config account key, or expiry; blockhash only prevents whole-transaction replay, **not message replay**; the same signature can be reused across devnet and mainnet: deployments often reuse the same program and config addresses (same keypairs), and a used-nonce PDA on one cluster does not exist on the other.
- **How to confirm**: submit the same signature twice, or submit it to another deployment.
- **False positives**: the message contains a one-time ID, usage is recorded with a PDA (seeds include the ID) so `init` failing rejects the replay, **and** the message is bound to a domain that differs per cluster (see Fix); the PDA alone does not stop replay on another cluster.
- **Fix**: message = `domain ‖ program_id ‖ config_key ‖ action ‖ args ‖ nonce ‖ expiry`, where `domain` is a per-deployment separator that differs between clusters (Solana has no on-chain chain id: compile a cluster constant into each build, or store a random domain or the cluster's genesis hash in the config at initialization) and is checked against that stored value; `init` a `[b"used", nonce]` PDA as the replay marker.
- **Source**: sec-web3-common W3-28~31; compiled for this pack
