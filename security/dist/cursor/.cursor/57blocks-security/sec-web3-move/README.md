# sec-web3-move

Security knowledge pack for Sui Move, Aptos Move and Initia Move smart contracts. The AI loads it when writing or auditing Move contracts (the project contains `Move.toml` or `sources/**/*.move`). Depends on `sec-web3-common` (cross-chain general items W3-xx).

**Covers**
- Move attacker model and platform guarantees (avoids false positives on resource duplication, silent overflow, EVM-style reentrancy, transaction replay, etc.)
- Initia Move differences (`initia_std`, deferred Cosmos message execution, mstaking delegation and slashing must be read from live queries, `table::iter` direction, `initiad` CLI)
- 52 checklist items MOV-01~52, each tagged **[Sui] / [Aptos] / [General]**:
  - Abilities and capabilities: copy/drop/store, Cap binding, forgeable witness/OTW, Cap routing in init, visibility (`public` / `public(package)` / `friend` / `entry` / `#[view]`), leaked test functions
  - Aptos signer and Refs: passing `&signer`, `SignerCapability` / `ExtendRef` / `ConstructorRef` / `MintRef` leaks, `Object<T>` owner checks, global storage access by address, explicit `initialize` (`init_module` deprecated)
  - Objects and storage: type confusion, generic constraints, share/freeze/wrap, transfers to wrong addresses, orphaned dynamic fields and key squatting, `Receiving<T>`, object account resource groups, identifier collisions, uncallable getters
  - Funds: TreasuryCap/DenyCap, compliance restriction lists (DenyList v2 restricts input immediately, receiving from the next epoch), batched redemption / pro-rata allocation loops (gross/net mix-up, remainder to the last item, StakedSui minimum amount), rounding (including strict comparison for truncated invariants), non-aborting shifts, flash-loan hot potato, Aptos dispatchable FA and hooks, function-value reentrancy/TOCTOU/`mem::swap`
  - DoS, randomness (Sui `Random`, Aptos `#[randomness]`, undergasing), time sources, Pyth/Switchboard oracles, front-running, PTB orchestration, sponsored transactions
  - Upgrades: Sui `UpgradeCap` policy and shared object version gating, Aptos `upgrade_policy` and code object ownership, dependency pinning
- PoC guide (Sui `test_scenario`, Aptos `#[test]` signer injection, attacker module template): `refs/poc-guide.md`

**Does not cover**
- Details of general DeFi economic attacks (first depositor, oracle manipulation cost, governance) → `sec-web3-common` and its `refs/proto-*.md`
- Dedicated review of frontend / wallet / dApp Kit / zkLogin / Seal / Nautilus / Walrus (MOV-44 and MOV-48 only touch on them)
- Chain-specific differences of other Move chains (Movement, IOTA Move, etc.); for Initia only the points listed in "Initia differences"; writing Move Prover specs
- Bytecode-level audits (without source): see MystenLabs/sui `sui-prompt/src/skills/sui-move-security-review/auditing-bytecode.md`

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| MystenLabs/sui | `4f46db79` | Apache-2.0 | `crates/sui-prompt/src/skills/sui-move-security-review/*.md` (SM-A1~A6, B1~B5, C1~C4, D1~D2, E1~E4, F1~F2, G1~G2, H1~H2, I1~I2, J1~J2, K1~K2, L1~L2, M1) — main source for the Sui parts, translated, rewritten and merged; `external-crates/move/crates/move-compiler/src/sui_mode/linters/*` (lint names); `move-package-compilation/src/lint_flag.rs` (`--lint`/`--no-lint`). Note: the `docs/` directory named in the task had moved out at this commit (only a README pointing to MystenLabs/sui-docs remains) |
| MystenLabs/sui-docs | `1c8d524f` | CC-BY-4.0 (`sites/sui/LICENSE`) | `content/sui/develop/security/best-practices.mdx` (Cap revocation, randomness, oracles, upgrade governance), `publish-upgrade-packages/upgrade.mdx`, `versioning.mdx`, `sui-stack/on-chain-primitives/randomness-onchain.mdx`, install pages (suiup / brew). Attribution: © Mysten Labs, CC BY 4.0, translated and rewritten |
| aptos-labs/aptos-docs | `07181b6c` | Apache-2.0 | `build/smart-contracts/move-security-guidelines.mdx` (main source for the Aptos parts), `randomness.mdx`, `fungible-asset.mdx` (Dispatchable FA), `resource-accounts.mdx`, `modules-on-aptos.mdx` (`init_module` deprecated), `deployment.mdx` (Object Code Deployment), `linter.mdx`, `cli/setup-cli/install-move-prover.mdx`, CLI install pages |
| asymptotic-code/sui-prover | README (accessed 2026-11-02) | — | Install command only |
| mukul975/Anthropic-Cybersecurity-Skills | `54a79883` | Apache-2.0 | Searched; no Move content; not used |
| pashov/skills | `eacfc09b` | MIT | Searched; no Move content; not used |
| slowmist Sui / Aptos auditing primers, sui-move-intro-course (CC-BY-SA), aptos-core (NOASSERTION), OtterSec / Zellic / MoveBit blogs | — | No license / CC-BY-SA / undeclared | "Further reading" links only, not rewritten |

**NOTICE (Apache-2.0 attribution)**: parts of this pack are adapted from MystenLabs/sui (https://github.com/MystenLabs/sui , commit 4f46db79) and aptos-labs/aptos-docs (https://github.com/aptos-labs/aptos-docs , commit 07181b6c), copyright their respective authors, licensed under the Apache License 2.0. Changes: translated, merged Sui/Aptos items into MOV numbering, rewrote example code, added audit perspectives and PoCs. Full Apache-2.0 text: https://www.apache.org/licenses/LICENSE-2.0 . MystenLabs/sui-docs content is rewritten under CC BY 4.0: https://creativecommons.org/licenses/by/4.0/

## Required audit tools

```bash
# -- Sui --
# Install (officially recommended: suiup; or brew install sui)
curl -sSfL https://raw.githubusercontent.com/MystenLabs/suiup/main/install.sh | sh
suiup install sui@mainnet            # match the target network: mainnet / testnet / devnet
sui move build --lint                # --lint enables extra linters (basic lints are on by default, --no-lint turns them off)
sui move test                        # run unit tests and PoCs; sui move test <filter>
sui move test --coverage && sui move coverage summary   # optional: coverage

# -- Aptos --
brew install aptos                   # Linux: curl -fsSL "https://aptos.dev/scripts/install_cli.sh" | sh
aptos move lint                      # Move 2 linter (mostly code quality; aborting_overflow_checks, etc.)
aptos move test                      # aptos move test --filter <name>; --coverage optional

# -- Initia (Move.toml depends on InitiaStdlib) --
initiad move build && initiad move test   # if not installed, record skipped and review statically
```

Sui lints mapped to MOV items: `share_owned`, `freeze_wrapped`, `freezing_capability` → MOV-03/18; `self_transfer` → MOV-19; `coin_field` → MOV-33; `public_random` → MOV-37; `custom_state_change`, `missing_key`, `collection_equality`, `public_entry`, `unused_object_with_fields` are mostly correctness hints. Lints cannot find business-logic issues such as missing authorization, Cap binding, type confusion or version gating (MOV-01, 04, 16, 17, 25, 43, 46); these require manual review.

**Optional: formal verification**
- Sui Prover (Asymptotic): `brew install asymptotic-code/sui-prover/sui-prover`, then run `sui-prover` in a package with specs. Suitable for proving key invariants (supply conservation, share monotonicity); requires writing specs, which is costly, so use it only for high-TVL core modules.
- Aptos Move Prover: `aptos update prover-dependencies` to install Boogie/Z3, then `aptos move prove`. Framework code has many ready-made specs; user code needs its own `spec` blocks.
- Conclusion: neither is **required for Audit** (they cannot replace manual review, and projects usually have no specs); they are not listed as required in `tools.yaml`.

## Known limitations

- Sui and Aptos evolve fast: Aptos `init_module` deprecated, function values (Move 2.2), dispatchable FA; Sui `public_random` restriction, derived objects, `DenyCapV2`, party objects, etc. Items are based on 2026-10/11 documentation; check against the framework version pinned by the project before use.
- Upstream SM-F1 says Move `as` "silently truncates"; per Move language semantics, an out-of-range downcast aborts, so this pack rewrote it as MOV-28 (what does not abort is `<<`). If the target chain's compiler version behaves differently, go by actual testing.
- Sui docs say the compiler "rejects" `public` functions taking `Random`, while the source also has a `public_random` lint; whether it is an error or a warning depends on the CLI version, and MOV-37 requires treating both cases as a vulnerability.
- The exact Pyth/Switchboard function names in MOV-41 (`get_price_no_older_than`, etc.) and the `PriceInfoObject` validation method come from memory and general practice and were not individually verified against the fetched upstream; check against the SDK version in use.
- The Aptos `upgrade_policy` values in MOV-47 (`compatible` / `immutable`; `arbitrary` is no longer available) come from memory; the aptos-docs pages fetched do not describe them separately.
- The test APIs in the PoC templates (`ts::most_recent_id_shared`, `take_shared_by_id`, `random::create_for_testing`, `update_randomness_state_for_testing`, Aptos `randomness::initialize_for_testing`, etc.) come from memory of the framework test utilities and were not individually compiled.
- `sui-move-security-review` in MystenLabs/sui is itself derived from MystenLabs/skills; some items (SM-A3, B4, B5, L2) reflect its authors' domain experience, not official documentation.

- MOV-51 and the truncated-invariant sentence of MOV-27 were reverse-engineered from bench targets (sui-2, aptos-2, aptos-1); hits on those targets are not evidence that the items generalize and need validation on other targets.
