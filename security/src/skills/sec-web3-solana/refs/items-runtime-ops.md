# sec-web3-solana items: runtime resources, transaction format and operations

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOL-45 Compute budget / account count / transaction size DoS · default P1 (when it blocks withdrawal or liquidation)
- **What to look for**: per-transaction CU cap 1.4M, 200k per instruction by default; transactions are 1232 bytes; account locks are limited. `Vec`s that grow with users (Borsh deserializes the whole block), iterating `remaining_accounts`, `find_program_address` in a loop (up to 255 hashes each), heavy `msg!` formatting; the number of accounts needed for liquidation/settlement grows with positions, and once it exceeds a single transaction the position **can never be liquidated**.
- **How to confirm**: in a PoC fill collections to the maximum and measure CU (LiteSVM `compute_units_consumed`); compute the worst-case account count.
- **False positives**: collections have a hard cap and CU has headroom at the cap.
- **Fix**: zero-copy (`AccountLoader`), pagination, stored bumps, capped collection lengths, a liquidation path that can be split across multiple transactions.
- **Source**: radar `unbounded_loop_over_dynamic_array`, `exponential_calculation_complexity`; sec-web3-common W3-38

### SOL-46 Address lookup table (ALT) / versioned transaction assumptions · default P2
- **What to look for**: on-chain programs see already-resolved accounts, and ALTs themselves do not change program semantics; the risk is around the edges: (a) off-chain builders/relayers depend on ALTs owned by a third party - its authority can deactivate and close them, making transactions fail (DoS); (b) programs that use introspection to enforce ComputeBudget instructions (priority fee, CU limit) break under transaction v1 (resource limits live in `TransactionConfig` instead of instructions); (c) flows designed around the legacy transaction account limit. Addresses in an ALT cannot be signers.
- **How to confirm**: check the authority of ALTs used by off-chain code; check whether the program introspects the ComputeBudget program.
- **False positives**: the ALT is held by the project's own multisig.
- **Fix**: the project creates its own ALTs managed by a multisig; do not depend on the presence of ComputeBudget instructions on-chain.
- **Source**: solana-foundation/anchor@d5b56d8d release-notes/2-0-0-rc-2.mdx (transaction v1, TransactionConfig); Solana Docs "Versioned Transactions / Address Lookup Tables"

### SOL-47 Upgrade authority and deployment · default P1 (W3-09)
- **What to look for**: the program upgrade authority is a single hot wallet (one transaction can replace all logic and move all PDA assets); no timelock; the deployed artifact cannot be matched to source (no verifiable build); leftover buffer accounts and their authority; the declared `declare_id!` does not match the deployment keypair.
- **How to confirm**: `solana program show <PROGRAM_ID>` to view the Authority; compare hashes with `solana-verify`.
- **False positives**: the authority is a Squads multisig + timelock, or the program is `--final` and non-upgradeable (accepting that vulnerabilities cannot be fixed).
- **Fix**: `solana program set-upgrade-authority <ID> --new-upgrade-authority <MULTISIG>`; release with `solana-verify build` and upload for verification; clean up buffers (`solana program close --buffers`).
- **Source**: sec-web3-common W3-09, W3-48; solana-foundation/anchor@d5b56d8d release-notes/1-0-0.mdx (Program ID mismatch check); Anchor v1 docs security/verifiable-builds

### SOL-48 Dependencies, build configuration, and observability · default P2
- **What to look for**: Anchor < 1.0 (old IDL management instructions + all-zero discriminator takeover risk; no default duplicate account check); the `idl-build` feature in the deployed artifact; `guardrails` turned off (Anchor v2); `Cargo.lock` not locked; known vulnerabilities in `cargo audit`; critical state changes logged only with `msg!` (truncated when logs exceed limits, so indexers miss events) instead of `emit!` / `emit_cpi!` (W3-51).
- **How to confirm**: `cargo tree -i anchor-lang`, `cargo audit`; check `Cargo.toml` features.
- **False positives**: —
- **Fix**: upgrade to a stable Anchor 1.x; deployment builds exclude `idl-build`; use `emit_cpi!` for critical events; run `cargo audit` in CI.
- **Source**: solana-foundation/anchor@d5b56d8d docs-v2/.../v2/security/production-builds.mdx, release-notes/1-0-0.mdx, references/account-constraints.mdx (discriminator notes)
