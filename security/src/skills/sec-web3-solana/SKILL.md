---
name: sec-web3-solana
description: >-
  Security checklist for Solana programs (Anchor / native solana-program / pinocchio). Triggers when the repo has Anchor.toml, or Cargo.toml depends on anchor-lang / solana-program / pinocchio, or when writing/auditing programs/**/*.rs: signer/owner/discriminator checks, PDA, CPI, account closing and re-initialization, sysvars and instruction introspection, arithmetic, SPL Token / Token-2022 extensions, oracles, upgrade authority.
globs: ["**/Anchor.toml", "**/programs/**/*.rs"]
user-invocable: false
---

# sec-web3-solana · Solana program security

## Scope

Writing and auditing on-chain programs that run on the SVM (Rust -> sBPF): Anchor (0.29~1.x, 2.0 is rc), native `solana-program`, `pinocchio`. How to detect: an `Anchor.toml` exists; or `Cargo.toml` contains `anchor-lang`, `solana-program`, `pinocchio`; or the source contains `#[program]`, `entrypoint!`, `process_instruction`.

## Read first

- **Read `sec-web3-common` first** ([../sec-web3-common/SKILL.md](../sec-web3-common/SKILL.md): access control, oracles, precision, accounting, signature replay, MEV, DoS, token compatibility). This pack covers only Solana-specific parts; general items are referenced as W3-xx.
- Severity follows [severity.md](../sec-core/severity.md); P0/P1 must give `file:line` + exploit path + impact.
- Anchor constraints quick reference (what each constraint checks and what it does **not**): [refs/anchor-constraints.md](refs/anchor-constraints.md)
- PoC templates (LiteSVM / anchor test / solana-program-test / Mollusk): [refs/poc-guide.md](refs/poc-guide.md)

## Attacker model and platform guarantees

**Solana's fundamental difference**: programs are stateless, and **all state is passed in by the caller as a list of accounts**. Every account the program sees (including the one that "looks like a system account / oracle / token program") may have been constructed by the attacker. Missing account validation is the number-one source of Solana vulnerabilities.

**Assume the attacker controls**: every byte of instruction data; which account sits in each position of the account list (any address, any owner, any data - the attacker can deploy their own program to create accounts with arbitrary contents); inserting arbitrary instructions before and after yours in the same transaction (including flash loans and calls into your own program); ordering transactions via Jito bundles; pre-funding any address with lamports.

**Already excluded by the platform — do not report**:

| Do not report | Reason | But still check |
|---|---|---|
| Indirect reentrancy A->B->A | Rejected by the runtime (`ReentrancyNotAllowed`); a program may only CPI itself directly | Self-CPI; stale in-memory account data after a CPI (SOL-25) |
| This program tampering with accounts owned by **another program** | Only the owner program can change data or debit lamports; the runtime verifies at the end of the instruction | Reading data from forged accounts (SOL-02) |
| Forged signatures / spoofed `is_signer` | `is_signer` is set by the runtime from the transaction signatures | The program **does not check** `is_signer` (SOL-01); CPI signer privilege propagation (SOL-24) |
| Unchecked native writable leading to unauthorized writes | The runtime rejects writes to non-writable accounts (transaction fails) | Functional issue only, at most P3 |
| Minting SOL from nothing, partial state writes | Total lamports are conserved within a transaction; any failing instruction rolls back the whole transaction | Swallowing CPI errors with `let _ =` (SOL-27) |
| An external private key signing for a PDA | PDAs are off-curve; only the deriving program can `invoke_signed` | The program itself signing on someone's behalf (SOL-13, SOL-24) |
| Replay of a whole transaction | recent blockhash / durable nonce guarantee single use | Program-defined off-chain signatures (SOL-30) |
| Anchor >=1.0: `Account<T>` passed twice as `mut` | Rejected by default; requires explicit `dup` | `UncheckedAccount`, `AccountLoader`, `remaining_accounts`, Anchor <1.0 (SOL-09) |
| owner / discriminator / signer / address of `Account<T>` / `Signer` / `Program<T>` | Checked by Anchor during deserialization | **Relationships between** accounts (SOL-03) and `UncheckedAccount` (SOL-05) |

## Defaults when writing code (AI-generated Solana code must follow these)

1. Prefer Anchor's strong types: `Signer`, `Account<T>`, `InterfaceAccount<T>`, `Program<T>`, `Sysvar<T>`; `UncheckedAccount` must carry an `address` / `owner` / `seeds` constraint, and `/// CHECK:` must state which checks are **actually** performed.
2. Ask three questions of every account: who owns it (owner), what type it is (discriminator), and how it relates to other accounts/signers (`has_one` / seeds).
3. PDAs always use `seeds + bump` (canonical bump, stored in the account); include the user dimension (user / pool key) in the seeds, and prefer fixed-length seeds.
4. Fix the CPI target program ID; never hand a user signer or PDA signature to a variable program; `reload()` after a CPI.
5. Set `overflow-checks = true` in `[profile.release]` of the workspace root `Cargo.toml`, use `checked_*` for amount math, and `try_from` for type conversions.
6. For tokens use `transfer_checked` + `token::mint` / `token::authority` / `token::token_program` constraints; when accepting Token-2022, explicitly allowlist extensions.
7. Initialize with `init` (not `init_if_needed`), bind global config initialization to the upgrade authority; close with `close = <validated receiver>`.

## Checklist

The 50 items live in `refs/items-*.md`, so a task reads only the part it needs. This index gives each item's ID, title and default level. Items are numbered in the order they were added, so related items can sit in different number ranges; use the file names below.

- Writing or changing code, or `sec-check`: read the files covering what the change touches.
- Full audit: sec-audit assigns item IDs to each perspective (see "Audit perspectives"); read only those items.
- Looking up one item: open the file named here and read from its `### SOL-NN` heading to the next `###` heading.

**[refs/items-accounts.md](refs/items-accounts.md)**
- SOL-01 Missing signer check · default P0
- SOL-02 Missing owner check (reading forged account data) · default P0
- SOL-03 Account relationships not validated (account data matching) · default P0
- SOL-04 Type cosplay / missing or colliding discriminator · default P0
- SOL-05 Unconstrained `UncheckedAccount` / `AccountInfo` · default P0
- SOL-06 Native / pinocchio program missing manual checks · default P0
- SOL-07 Forged sysvar account · default P0
- SOL-08 Unvalidated `remaining_accounts` · default P0
- SOL-09 Duplicate mutable accounts · default P1
- SOL-10 Anchor constraint pitfalls · default P1
- SOL-49 Role account's own invariants not constrained · default P1

**[refs/items-pda.md](refs/items-pda.md)**
- SOL-11 Non-canonical PDA bump · default P1
- SOL-12 Passed-in PDA not validated against seeds / seeds from an unvalidated account · default P0
- SOL-13 PDA sharing (one signer PDA controls everyone's funds) · default P0
- SOL-14 Variable-length seed concatenation collision · default P2 (P1 when user-controlled strings)
- SOL-15 Address pre-creation DoS (PDA / ATA / third-party program account created first or pre-funded with lamports) · default P2 (P1 when it blocks liquidation/withdrawal/migration graduation)
- SOL-50 PDA signer seeds missing bump / inconsistent with derivation seeds · default P1

**[refs/items-lifecycle.md](refs/items-lifecycle.md)**
- SOL-16 Re-initialization (missing is_initialized / `init_if_needed`) · default P0
- SOL-17 Global config initialization can be front-run · default P0 (W3-07/W3-08)
- SOL-18 Incomplete account closing (revival, still readable in the same transaction) · default P1
- SOL-19 Receiver or authority for closing / reclaiming lamports not validated · default P0
- SOL-20 Rent and direct lamports manipulation · default P2
- SOL-21 Account space and realloc · default P2 (P1 when a vault is shrunk with a refund)
- SOL-22 Incompatible account layout upgrade · default P1

**[refs/items-cpi.md](refs/items-cpi.md)**
- SOL-23 Arbitrary CPI (target program ID not validated) · default P0
- SOL-24 CPI signer privileges passed to an untrusted program · default P0
- SOL-25 No `reload()` after CPI (stale data) · default P1
- SOL-26 No re-check of owner / lamports / key balances after CPI · default P1
- SOL-27 Swallowed CPI / function errors, return data source not validated · default P1

**[refs/items-introspection.md](refs/items-introspection.md)**
- SOL-28 Instructions sysvar introspection pitfalls · default P0
- SOL-29 Incomplete introspection of Ed25519 / Secp256k1 precompile verification · default P0
- SOL-30 Off-chain signatures without domain separation and replay protection · default P0 (W3-28/29/30)

**[refs/items-math-time.md](refs/items-math-time.md)**
- SOL-31 Release build without overflow checks / raw arithmetic · default P1 (P0 when it directly affects balances)
- SOL-32 Type truncation, rounding direction, division by zero, saturating masking errors · default P1

**[refs/items-tokens.md](refs/items-tokens.md)**
- SOL-33 Token account mint / authority / token program not validated · default P0
- SOL-34 Escrowed token account retains delegate / close authority, or owner can be changed · default P1
- SOL-35 Mixing Token and Token-2022 · default P1
- SOL-36 Token-2022 transfer fee accounted at the requested amount · default P1 (W3-56)
- SOL-37 Token-2022 Transfer Hook · default P1
- SOL-38 Dangerous Token-2022 extensions not rejected (permanent delegate, close authority, freezing, confidential transfer, etc.) · default P1
- SOL-39 Mismanaged mint / freeze authority · default P1 (W3-46)
- SOL-40 SOL / wSOL handling errors · default P2

**[refs/items-oracle-econ.md](refs/items-oracle-econ.md)**
- SOL-41 Incomplete Pyth price validation · default P1 (P0 when any price account is accepted)
- SOL-42 Other oracles / custom price sources not validated · default P1 (W3-11/12/16)
- SOL-43 Missing slippage and deadline (Jito bundle sandwiching) · default P1 (W3-33/34)
- SOL-44 Randomness from predictable on-chain data · default P1

**[refs/items-runtime-ops.md](refs/items-runtime-ops.md)**
- SOL-45 Compute budget / account count / transaction size DoS · default P1 (when it blocks withdrawal or liquidation)
- SOL-46 Address lookup table (ALT) / versioned transaction assumptions · default P2
- SOL-47 Upgrade authority and deployment · default P1 (W3-09)
- SOL-48 Dependencies, build configuration, and observability · default P2

## PoC guide

Full templates in [refs/poc-guide.md](refs/poc-guide.md). Key points:

1. Prefer **LiteSVM** (Rust, in-process, the default template of Anchor 1.0 `anchor init`); use `anchor test` when real network behavior is needed (Surfpool by default since 1.0); use Mollusk for precise single-instruction tests; `solana-program-test` still works but is slow. `solana-bankrun` is deprecated; on the Node side use the `litesvm` npm package.
2. **Build `Instruction` directly**; do not use the Anchor TS client's automatic account resolution - it fills in the correct PDA / ATA for you and hides SOL-03/12/33.
3. Forge accounts with `svm.set_account(addr, Account { owner: attacker_program or crate::ID, data: forged, .. })` to directly reproduce owner / type cosplay / forged token accounts.
4. Malicious callee programs (SOL-23/24/26): write a minimal native program, compile it to `.so`, and load it with `add_program_from_file`.
5. Time and oracles: `svm.set_sysvar::<Clock>(..)` / `warp_to_slot`; to forge a `PriceUpdateV2`, use `set_account` to write an account owned by the Pyth receiver.
6. Assert **impact** (attacker balance increases, victim balance decreases, authority replaced), not just that the transaction succeeded; after the fix, change the same test to assert failure and keep it as a regression test.

## Audit perspectives

Run the tools first (`cargo clippy`, `anchor build` / `cargo build-sbf`, `radar -p . -o security-audit/raw/radar.json`, `anchor test` / `cargo test`), then review manually along four dimensions. Map radar results to the items above by template name, then triage manually.

**Account validation** (SOL-01~10, 16, 18, 33, 49)
- For each instruction draw an account table: position / type / owner / signer / writable / bound to which account or signer / origin (Accounts struct or remaining_accounts).
- Find every `UncheckedAccount`, `AccountInfo`, `remaining_accounts`, `Option<Account>`, and write down the actual checks for each.
- Ask: "Can **someone else's** account of the same type be passed in?" "Can an account of another type be passed in?" "Can the same account be passed twice?" "For an account playing a role (quote pool, fee pool, primary oracle), are its role invariants enforced by seeds / constraint, or are only its relationships constrained?" (SOL-49)
- If a dismiss reason is a general assertion ("all pools share the quote mint", "everything is constrained"), list the matching constraint line number for each account field; if any is missing, withdraw the dismissal.
- Native / pinocchio: compare each entry point's manual validation with the `raw-account-access` table item by item.

**Authority and signatures** (SOL-01, 11~17, 19, 28~30, 47)
- List all privileged instructions (config, fees, pause, mint, upgrade, close) and where their signer comes from (stored vs argument).
- Initialization: whether it uses `init`, whether it is bound to the upgrade authority, whether it can be repeated; whether accounts created via CPI in third-party programs can be created first by others (SOL-15).
- PDA: seed composition, bump source, who can make the program sign with that PDA.
- Signatures and introspection: sysvar address, relative indices, ed25519 offsets, message domain separation and nonce.
- Holders and delays of the upgrade authority and mint/freeze authorities.

**Funds and tokens** (SOL-20~21, 31~44)
- Trace every flow of funds: requested amount -> actually received (Token-2022 fee) -> accounting -> event; overflow, truncation, rounding direction.
- Set of supported token programs and mint extensions: allowlist or arbitrary? Impact of permanent delegate / hook / freeze on solvency and availability.
- Oracles: feed binding, staleness, confidence interval, verification level; slippage and deadline.
- Write down the conservation-of-funds invariant (vault balance >= sum of user shares) and verify it with Trident or proptest + LiteSVM.

**CPI and upgrades** (SOL-22~27, 45~48)
- Each CPI: source of the target program id, which signer/writable privileges are passed, whether it reloads afterwards, whether errors are swallowed, source of return data.
- Variable external programs (hooks, plugins, routers): are user funds safe under their worst-case behavior?
- Upgrades: account layout compatibility, migration instructions, upgrade authority, verifiable build, dependency versions.
- Resources: whether worst-case CU, account count, and transaction size can make withdrawal/liquidation impossible.

## Further reading

- coral-xyz/sealevel-attacks (no license, link only): https://github.com/coral-xyz/sealevel-attacks
- Anchor docs · Account Constraints / Footguns: https://www.anchor-lang.com/docs/references/account-constraints
- Solana Docs · Program Security / Token Extensions: https://solana.com/docs ; https://spl.solana.com/token-2022
- Trail of Bits building-secure-contracts · not-so-smart-contracts/solana (AGPL, link only): https://github.com/crytic/building-secure-contracts/tree/master/not-so-smart-contracts/solana
- trailofbits/skills Solana vulnerability scanner (CC-BY-SA, link only): https://github.com/trailofbits/skills
- Neodyme · Solana Security Workshop & "Common Pitfalls": https://workshop.neodyme.io/ ; https://neodyme.io/en/blog/solana_common_pitfalls/
- OtterSec blog (Solana audits and vulnerability analysis): https://osec.io/blog
- Sec3 blog · How to audit Solana smart contracts series: https://www.sec3.dev/blog
- Helius · A Hitchhiker's Guide to Solana Program Security: https://www.helius.dev/blog/a-hitchhikers-guide-to-solana-program-security
- Pyth · Best practices (pull oracle): https://docs.pyth.network/price-feeds/best-practices
- Solana security incident post-mortems (Wormhole, Cashio, Crema, Mango): https://rekt.news/
