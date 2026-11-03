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

### 1. Account validation

### SOL-01 Missing signer check · default P0
- **What to look for**: in Anchor, an authority account declared as `AccountInfo` / `UncheckedAccount` / `Account<T>` instead of `Signer`; in native programs, `authority` is read without an `is_signer` check. Typical: `withdraw` only compares `vault.authority == authority.key()` but authority does not need to sign.
- **How to confirm**: build the instruction passing the victim address as `AccountMeta::new_readonly(victim, false)` (not signing), and see whether the call succeeds.
- **False positives**: the account is only a recipient/lookup target and does not represent authorization.
- **Fix**:
  ```rust
  #[derive(Accounts)]
  pub struct Withdraw<'info> {
      #[account(mut, has_one = authority)]
      pub vault: Account<'info, Vault>,
      pub authority: Signer<'info>,
  }
  // Native: if !authority.is_signer { return Err(ProgramError::MissingRequiredSignature); }
  ```
- **Source**: slowmist/solana-smart-contract-security-best-practices@1efbc2e9 "Account signer check", "Signer authorization"; radar template `missing_signer_check`

### SOL-02 Missing owner check (reading forged account data) · default P0
- **What to look for**: native programs call `try_from_slice` / `unpack` directly on an `AccountInfo` without comparing `account.owner`; in Anchor, external program accounts (oracles, other protocols' state) deserialized manually from an `UncheckedAccount`. The attacker uses their own program to create an account with the same layout, filled with a fake price, fake authority, or fake balance.
- **How to confirm**: use LiteSVM `set_account` to place an account owned by an attacker program with the same data layout, and see whether the program uses it as usual.
- **False positives**: already uses `Account<T>` (own program account) or an `owner = X` constraint; or only reads `key`, not data.
- **Fix**:
  ```rust
  #[account(owner = ORACLE_PROGRAM_ID @ ErrorCode::BadOwner)]
  /// CHECK: owner is constrained; data is parsed in the handler using the ORACLE layout and the feed key is validated
  pub price_feed: UncheckedAccount<'info>,
  // Native: if acc.owner != program_id { return Err(ProgramError::IncorrectProgramId); }
  ```
- **Source**: slowmist@1efbc2e9 "Account owner or program id check", "Owner checks"; radar `missing_owner_check`

### SOL-03 Account relationships not validated (account data matching) · default P0
- **What to look for**: type and owner are correct, but nothing checks that "this account belongs to this user/pool": `user_position` not bound to the signer; `vault` not bound to `pool`; `deposit_note_account` not bound to the depositor. Assuming that writing `Account<T>` makes it safe.
- **How to confirm**: the attacker passes **someone else's** position / vault (correct type) and checks whether they can withdraw another user's funds or borrow against another user's collateral.
- **False positives**: the account is a PDA whose seeds include the signer/pool (relationship covered by SOL-12).
- **Fix**: `#[account(mut, has_one = owner, has_one = pool)] pub position: Account<'info, Position>`; when field and account names differ, use `constraint = position.owner == user.key() @ ErrorCode::Unauthorized`.
- **Source**: slowmist@1efbc2e9 "Account data matching", Case Analysis (Jet Protocol arbitrary withdrawal); radar `account_data_matching`, `missing_has_one_constraint`

### SOL-04 Type cosplay / missing or colliding discriminator · default P0
- **What to look for**: native programs with multiple Borsh structs and no type tag, so a `User` account can be deserialized as `Admin`; a custom all-zero discriminator (indistinguishable from an uninitialized account); different instances of a generic Anchor account `State<T>` sharing a discriminator; `AccountLoader`/zero-copy manual `from_bytes` skipping the discriminator; on Anchor <1.0, program accounts with an all-zero discriminator can be taken over by old IDL instructions.
- **How to confirm**: pass one account type's data as another (a compatible byte-layout prefix is enough) and check whether it is accepted.
- **False positives**: uses Anchor `#[account]` with no custom discriminator and no generics.
- **Fix**: in native programs, put an `AccountType` enum in the first byte and compare it on every load; in Anchor, distinguish types with different structs rather than generic parameters; do not use an all-zero discriminator.
  ```rust
  let data = acc.try_borrow_data()?;
  if data.first() != Some(&(AccountType::Admin as u8)) { return Err(ProgramError::InvalidAccountData); }
  ```
- **Source**: slowmist@1efbc2e9 "Type cosplay"; solana-foundation/anchor@d5b56d8d docs-v2/.../v1/security/footguns.mdx (zeroed discriminators, generic account types), references/account-constraints.mdx (discriminator); radar `type_cosplay`

### SOL-05 Unconstrained `UncheckedAccount` / `AccountInfo` · default P0
- **What to look for**: the `/// CHECK:` comment is documentation that lets the code compile and **performs no check at all**; AI often just writes `/// CHECK: safe`. Since Anchor 1.0, `AccountInfo` in `Accounts` produces a warning.
- **How to confirm**: for each `UncheckedAccount`, find the manual owner / key / data checks on it in the handler; if there are none, test by passing an arbitrary account.
- **False positives**: used only as a lamports recipient and the recipient is fixed by `address =` or `has_one`; or used only as a PDA signer in a CPI with constrained seeds.
- **Fix**: switch to a strong type; otherwise `#[account(address = config.treasury)]` / `owner =` / `seeds =`, and write the real checks into `/// CHECK:`.
- **Source**: solana-foundation/anchor@d5b56d8d docs-v2/.../v2/security/secure-by-default.mdx, release-notes/1-0-0.mdx (Deprecate AccountInfo); radar `unconstrained_uncheckedaccount`

### SOL-06 Native / pinocchio program missing manual checks · default P0
- **What to look for**: without `#[derive(Accounts)]` every check must be written by hand: account count (`accounts[3]` out-of-bounds panic), signer, owner, type tag, PDA derivation, data length (`data[0..8]` out of bounds), **the same account appearing multiple times**; in pinocchio, two simultaneous mutable references via `borrow_unchecked_mut` are UB; wrong offsets in Anchor v2 `view()` raw byte writes.
- **How to confirm**: go through the "Native equivalents" table in [refs/anchor-constraints.md](refs/anchor-constraints.md) item by item; for each entry point draw an account table: position / expected owner / signer? / writable? / bound to what.
- **False positives**: validation is centralized in an audited `validate()` that every entry point calls.
- **Fix**:
  ```rust
  let [vault, authority, rest @ ..] = accounts else { return Err(ProgramError::NotEnoughAccountKeys); };
  if !authority.is_signer() { return Err(ProgramError::MissingRequiredSignature); }
  if !vault.is_owned_by(program_id) { return Err(ProgramError::InvalidAccountOwner); }
  ```
  (pinocchio API names follow the project's pinned version; with solana-program use `vault.owner != program_id`.)
- **Source**: solana-foundation/anchor@d5b56d8d docs-v2/.../v2/security/raw-account-access.mdx ("put back each check" table); slowmist@1efbc2e9 "Account initialized/writable check"

### SOL-07 Forged sysvar account · default P0
- **What to look for**: Clock / Rent / Instructions and other sysvars passed as `AccountInfo` without comparing the address; native code using `solana_program::sysvar::instructions::load_current_index` / `load_instruction_at` (old APIs that do not validate the address). The 2022 Wormhole $320M incident forged "already verified" this way.
- **How to confirm**: pass a regular account with forged data in place of the sysvar.
- **False positives**: Anchor `Sysvar<'info, Clock>` (validates the address); using the `Clock::get()?` / `Rent::get()?` syscalls (no account needed).
- **Fix**: for Clock/Rent use `Clock::get()?`; when the Instructions sysvar must be passed as an account:
  ```rust
  #[account(address = anchor_lang::solana_program::sysvar::instructions::ID)]
  /// CHECK: address is fixed to the instructions sysvar
  pub ix_sysvar: UncheckedAccount<'info>,
  // Read with load_current_index_checked / load_instruction_at_checked
  ```
- **Source**: slowmist@1efbc2e9 "Missing system account check", "Sysvar address checking", Case Analysis (Wormhole); radar `unvalidated_sysvar_accounts`

### SOL-08 Unvalidated `remaining_accounts` · default P0
- **What to look for**: accounts in `ctx.remaining_accounts` bypass `#[derive(Accounts)]` entirely: no check of owner / discriminator / relationship to the main accounts / duplicates; type assumed by position ("the i-th one is the oracle"); count decided by the attacker (DoS, SOL-45).
- **How to confirm**: insert forged accounts, duplicate accounts, or other users' accounts into remaining_accounts, or reorder them.
- **False positives**: used only as CPI accounts passed through to a fixed program that validates them itself.
- **Fix**: `Account::<T>::try_from(info)?` for each one (validates owner + discriminator), then validate relationships (`pos.owner == user.key()`) and dedupe (`HashSet` / compare after sorting), and cap the count.
- **Source**: radar `improper_external_account_access`; Solana account model (remaining_accounts are not constrained) - Anchor docs account-types

### SOL-09 Duplicate mutable accounts · default P1
- **What to look for**: two `mut` accounts can be the same one: `from` and `to` being the same position doubles the balance (W3-26); Anchor <1.0 has no default protection; >=1.0 only protects `Account<T>`, not `UncheckedAccount`, `AccountLoader`, `remaining_accounts`, or fields marked `dup`. Anchor serializes in field order on exit, so later writes overwrite earlier ones.
- **How to confirm**: pass the same address in two positions and compare state before and after.
- **False positives**: Anchor >=1.0 and both are `Account<T>` without `dup`.
- **Fix**: `#[account(mut, constraint = to.key() != from.key() @ ErrorCode::SameAccount)]`.
- **Source**: slowmist@1efbc2e9 "Duplicate mutable accounts"; solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (`dup`), release-notes/1-0-0.mdx; radar `duplicate_mutable_accounts`

### SOL-10 Anchor constraint pitfalls · default P1
- **What to look for**: (a) an `Account<T>` is modified but not marked `mut` -> not serialized on exit, **state silently lost** (e.g. the "claimed" flag is not saved -> repeated claims); (b) `has_one = x` requires the struct field name to match the account field name, and when names differ AI deletes the constraint; (c) wrong logic in a `constraint = ` expression (`||` / negation / comparing the wrong field); (d) `#[instruction(..)]` argument order differs from the handler (silently misaligned in <1.0); (e) `Option<Account>` passed as `None` skips all checks and the handler allows by default; (f) `seeds` use fields of an unvalidated account.
- **How to confirm**: for each constraint ask "can the attacker make it true while the semantics are wrong"; use a PoC to assert that on-chain state actually changed.
- **False positives**: —
- **Fix**: see [refs/anchor-constraints.md](refs/anchor-constraints.md); explicitly `match` `Option` accounts in the handler and take the strictest path for `None`.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx, release-notes/1-0-0.mdx (`#[instruction]` argument validation), 2-0-0-rc-2.mdx (optional accounts cannot be seeds)

### SOL-49 Role account's own invariants not constrained · default P1
- **What to look for**: accounts of the same type play different **roles** in one instruction (quote pool / base pool, fee pool, treasury, primary / secondary oracle, source / destination vault), and the handler relies on role-specific invariants (e.g. the quote pool satisfies `token_mint == quote_token_mint`, `kind == Treasury`, `is_primary`), but the Accounts struct only constrains its **relationships** to other accounts (`has_one`, equal authority, equal mint), not the role itself, and does not pin it to a unique instance with seeds / `address =`. Difference from SOL-03: what is passed here is not "someone else's" account, but an account that is "valid in its relationships but unqualified for the role".
- **How to confirm**: for each role field, list the handler's implicit assumptions (which fields it reads and what values it assumes), and find the matching `constraint` / seeds line for each; if any assumption has no enforcement point, construct an account that "satisfies all relationship constraints but not the role invariant" (e.g. pass a pool with base = USDC, quote = any token as the quote pool), and trace where fees, reserves, and price readings actually get recorded. Design assumptions in the threat model such as "account X is unique / PDA Y is fixed" must state whether the code enforces them; lack of enforcement is itself a candidate issue.
- **Severity**: "the role-unqualified account must be created by the same authority as the other accounts" is not a reason to downgrade - as long as the protocol's normal configuration (multiple quote assets / multiple configs / multiple pools under the same authority) makes such an account exist, any user can trigger it; keep P1. Downgrade to P2 only when such an account cannot exist in normal operation, and state the basis in severityRationale.
- **False positives**: the role account is already pinned to a unique instance by `seeds = [..], bump` or `address =`; or the handler reads no role-specific fields.
- **Fix**:
  ```rust
  #[account(mut,
      seeds = [POOL_SEED, config.key().as_ref(), quote_mint.as_ref(), quote_mint.as_ref()],
      bump = quote_pool.bump,
      constraint = quote_pool.token_mint == quote_pool.quote_token_mint @ ErrorCode::NotQuotePool)]
  pub quote_pool: Box<Account<'info, Pool>>,
  ```
- **Source**: bench solana-2 H-2 (`woopool_quote` only constrains `token_mint == from.quote_token_mint` and authority; it was wrongly downgraded to P2 on the grounds that "pool creation requires the same authority"); Anchor account constraints

### 2. PDA

### SOL-11 Non-canonical PDA bump · default P1
- **What to look for**: `bump` in `create_program_address(&[seeds, &[bump]])` comes from an instruction argument or a user account; Anchor `bump = user_supplied_bump`. Multiple valid PDAs exist for the same seeds -> one user can create multiple "unique" records (multiple claims, multiple nonce records).
- **How to confirm**: derive another address with a non-canonical bump and see whether it passes validation and creates a second record.
- **False positives**: the bump comes from `find_program_address`, or is stored in the account with the canonical value at initialization.
- **Fix**: initialize with `seeds = [b"claim", user.key().as_ref()], bump` and save `ctx.bumps.claim`; afterwards use `bump = claim.bump`. Native: `let (pda, bump) = Pubkey::find_program_address(seeds, program_id); if pda != *acc.key { .. }`.
- **Source**: slowmist@1efbc2e9 "Bump seed canonicalization"; radar `missing_bump_seed_canonicalization`

### SOL-12 Passed-in PDA not validated against seeds / seeds from an unvalidated account · default P0
- **What to look for**: the program uses the key of a passed-in account as "my PDA" without re-deriving it; or the derivation seeds use an unvalidated account (e.g. `config_pda_info.key`). The attacker passes a self-created config -> derives a PDA the attacker controls.
- **How to confirm**: check whether an account derived from different seeds (or the attacker's own config) is accepted.
- **False positives**: Anchor `seeds = [...] , bump` constraint, and every input to the seeds is validated.
- **Fix**: seeds use only validated values (validated config key, signer key, constants); Anchor `seeds` constraint; in native code re-derive and compare.
- **Source**: slowmist@1efbc2e9 "PDA substitution check"; radar `pda_address_not_verified`, `invoke_signed_unvalidated_seeds`

### SOL-13 PDA sharing (one signer PDA controls everyone's funds) · default P0
- **What to look for**: the seeds of the vault authority PDA contain only public values such as `mint`, so multiple pools/users share the same signer; anyone who can construct a "valid pool" can make the program sign with that PDA and move other users' vaults.
- **How to confirm**: create your own pool (same mint), then call withdraw passing someone else's vault.
- **False positives**: the protocol has only one global vault and every outflow path validates the user's share.
- **Fix**: seeds include a unique dimension (`pool.key()` or user key), plus `has_one = vault`:
  ```rust
  #[account(seeds = [b"pool", pool.key().as_ref()], bump = pool.authority_bump)]
  /// CHECK: PDA used only as a signer
  pub pool_authority: UncheckedAccount<'info>,
  ```
- **Source**: slowmist@1efbc2e9 "Pda sharing"; radar `pda_sharing`

### SOL-14 Variable-length seed concatenation collision · default P2 (P1 when user-controlled strings)
- **What to look for**: seeds are concatenated byte-wise with no length prefix: `[b"ab", b"c"]` and `[b"a", b"bc"]` derive the same address; different account types share a prefix scheme; usernames/strings used directly as seeds.
- **How to confirm**: find two different business keys that produce the same PDA, and see whether it can be pre-empted or overwritten.
- **False positives**: all variable seeds are fixed-length (Pubkey, `u64::to_le_bytes`).
- **Fix**: a unique prefix per account type; hash variable-length input first (`hash(name).to_bytes()`) or prepend its length; each seed <= 32 bytes, at most 16 seeds.
- **Source**: Solana Docs "Program Derived Address" (seed rules); compiled for this pack

### SOL-15 Address pre-creation DoS (PDA / ATA / third-party program account created first or pre-funded with lamports) · default P2 (P1 when it blocks liquidation/withdrawal/migration graduation)
- **What to look for**: native `system_instruction::create_account` fails when the target already has lamports - an attacker sending 1 lamport to a predictable PDA permanently blocks initialization; an ATA created with non-idempotent `create` when someone already created it; Anchor `init` fails when the account already exists (someone front-ran `init` on the same seeds); the program uses a CPI to create an account at a predictable address in a **third-party program** (Meteora pool / lock escrow, Raydium / Orca pool, Metaplex metadata, etc.), and that third-party instruction is permissionless - the attacker calls the third-party program directly to create it first, and this program's init-style CPI fails permanently.
- **How to confirm**: airdrop to the target PDA / create the ATA first, then run the normal flow. Third-party accounts: check that program's public IDL / source for this account's seeds, payer, and permission constraints, and confirm anyone can create it and the address is predictable; **the external program not being in the repo is not a reason to downgrade** (the public IDL / source is the evidence; cite it in the PoC). Severity: if **any step** of the migration / graduation flow (creating the pool, locking LP, transferring LP or fee rights, sweeping the escrow) or a withdrawal or liquidation is blocked, and the stuck assets (LP, SOL, tokens) have no other exit -> P1. "The admin switches fee_receiver / config to a new address and retries" **is not a bypass**: it changes global configuration, and the new address is equally predictable and can be front-run again, so it does not justify P2. When only new asset / new pool listings are blocked and no existing funds are harmed -> P2.
- **False positives**: Anchor `init` (already handles pre-funded lamports: transfer + allocate + assign); ATA uses `create_idempotent`.
- **Fix**: in native code, switch to the three steps `transfer` (top up rent) + `allocate` + `assign`; use `create_idempotent` for ATAs; include the creator key in PDA seeds so others cannot pre-empt meaningful addresses; when the third-party account already exists, take a "reuse" branch (validate owner, mint, configuration and data, then continue), or switch to a creator-gated config / seeds that only this program can use.
- **Source**: radar `account_precreation_dos`; System Program semantics (create_account requires the account to have no lamports); bench solana-1 H-01, SEC-001 (Meteora pool / lock escrow pre-creation blocking graduation); bench solana-2 M-2 (severity when only listings are blocked); bench solana-1 H-01 (switching fee_receiver was treated as a bypass and wrongly downgraded to P2)

### SOL-50 PDA signer seeds missing bump / inconsistent with derivation seeds · default P1
- **What to look for**: the signer seeds passed to `invoke_signed` / `CpiContext::new_with_signer` / a hand-written `seeds()` helper differ from the PDA's derivation seeds (Anchor `init`'s `seeds + bump`, or the input to `find_program_address`): bump missing, bump from an instruction argument or non-canonical, or seed order / prefix / some key differs. The address derived from the signer seeds is not the PDA holding the assets -> the runtime rejects the signature, and every outflow from that PDA (withdrawal, refund, distribution) fails forever; if it happens to derive another PDA of this program, it signs with the wrong authority. Difference from SOL-11: SOL-11 accepts a non-canonical bump during validation; here the seeds themselves are wrong when signing.
- **How to confirm**: list every PDA signing point and compare the signer seeds array element by element with the account's `init` constraint / derivation call (element count, order, whether the bump is the stored canonical bump); with LiteSVM, deposit first and then run the outflow path, and see whether the CPI fails with `PrivilegeEscalation` / missing signature. For helpers (e.g. `fn seeds(&self) -> [&[u8]; N]`), check whether call sites append the bump separately.
- **False positives**: call sites explicitly append `&[self.bump]` after `seeds()`; the PDA is only read and never signs.
- **Fix**:
  ```rust
  let seeds: &[&[u8]] = &[REBATE_SEED, owner.as_ref(), &[rebate.bump]]; // bump = ctx.bumps.rebate saved at initialization
  token::transfer(CpiContext::new_with_signer(prog, accts, &[seeds]), amount)?;
  ```
  Generate signer seeds and `init` seeds from the same constant / function, to avoid writing them by hand in two places.
- **Source**: bench solana-2 H-1 (rebate_manager.rs `seeds()` lacks the bump, used by `invoke_signed` in util/token.rs -> deposited funds frozen); Solana runtime `invoke_signed` semantics

### 3. Initialization, closing, and account lifecycle

### SOL-16 Re-initialization (missing is_initialized / `init_if_needed`) · default P0
- **What to look for**: native programs do not check an initialized flag before initializing; an Anchor `init_if_needed` handler writes `authority = signer` / resets balances every time; a hand-written `initialize` uses `Account<T>` instead of `init` (can be called again on an existing account).
- **How to confirm**: call the initialization instruction again on an initialized account and see whether authority is replaced.
- **False positives**: `init_if_needed` where the handler uses a flag or `if acc.owner == Pubkey::default()` to write only the first time.
- **Fix**: use `init`; when `init_if_needed` is required: `require!(!state.initialized, AlreadyInit)` or assign only when `state.authority == Pubkey::default()`.
- **Source**: slowmist@1efbc2e9 "Account initialized check", "Check initialize"; radar `account_reinitialization`, `init_if_needed_reinitialization`

### SOL-17 Global config initialization can be front-run · default P0 (W3-07/W3-08)
- **What to look for**: `initialize_config` accepts any signer as admin, and deployment and initialization are not in the same transaction -> an attacker initializes first after deployment and becomes admin / sets the fee receiver.
- **How to confirm**: whether an arbitrary keypair can successfully call initialization.
- **False positives**: admin is hard-coded as a constant, or initialization is bound to the upgrade authority.
- **Fix**:
  ```rust
  #[account(constraint = program.programdata_address()? == Some(program_data.key()))]
  pub program: Program<'info, MyProgram>,
  #[account(constraint = program_data.upgrade_authority_address == Some(payer.key()) @ ErrorCode::NotUpgradeAuthority)]
  pub program_data: Account<'info, ProgramData>,
  pub payer: Signer<'info>,
  ```
- **Source**: slowmist@1efbc2e9 "Missing check for the permission of caller"; radar `missing_access_control_initialization`; sec-web3-common W3-07/08

### SOL-18 Incomplete account closing (revival, still readable in the same transaction) · default P1
- **What to look for**: a hand-written close only moves lamports out, without clearing data or changing owner: later instructions in the same transaction can still read the old data (a "closed" credential is used again), or the attacker tops the rent back up at the end of the transaction to revive the account.
- **How to confirm**: in the same transaction, `close` and then call an instruction that uses the account; or `close` + transfer in lamports, and check whether the account is still valid after the transaction.
- **False positives**: Anchor `close = target` constraint (transfers lamports, clears data, and returns it to the system program).
- **Fix**:
  ```rust
  // Native
  let dest_start = dest.lamports();
  **dest.lamports.borrow_mut() = dest_start.checked_add(acc.lamports()).ok_or(ProgramError::ArithmeticOverflow)?;
  **acc.lamports.borrow_mut() = 0;
  acc.assign(&solana_program::system_program::ID);
  acc.resize(0)?;   // older versions: realloc(0, false)
  ```
  Check `lamports() > 0` and the type tag before reading an account.
- **Source**: slowmist@1efbc2e9 "Closing accounts", "Missing check for lamports"; radar `closing_accounts`

### SOL-19 Receiver or authority for closing / reclaiming lamports not validated · default P0
- **What to look for**: `receiver` in `close = receiver` is an arbitrary account; anyone can close another user's account and take the rent; closing a position / escrow token account that still has a balance / debt; an "extract excess lamports" instruction with no access control.
- **How to confirm**: call close as a non-owner, or close a position with a non-zero balance.
- **False positives**: the receiver is fixed to the owner and the owner is a signer.
- **Fix**: `#[account(mut, close = owner, has_one = owner, constraint = position.debt == 0)]` + `owner: Signer`.
- **Source**: radar `unchecked_close_target`; slowmist@1efbc2e9 "Closing accounts" (force_defund)

### SOL-20 Rent and direct lamports manipulation · default P2
- **What to look for**: debiting lamports from a program account leaves it below the rent-exempt minimum -> transaction fails (withdrawal permanently fails); using `system_program::transfer` to move funds out of a PDA **with data** (only works for system accounts without data, so it always fails); using an account's lamports balance as protocol accounting (anyone can transfer in, W3-23); an invariant / accounting check compares `account.lamports()` (including rent) against an internal reserve that excludes rent (e.g. `real_sol_reserves`), so the invariant still passes when the actual shortfall is no more than the rent amount.
- **How to confirm**: in a PoC withdraw the entire "balance" and see whether it fails because it drops below rent; call system transfer on a PDA. For every comparison between `lamports()` and a reserve/accounting field, state for each side whether it includes rent and whether it includes external donations; writing only "it only enforces >=" or "donations only make the balance larger" is not a conclusion. A first-buy / last-sell failure caused by the rent boundary and a rent-inclusive invariant comparison usually share the same root cause; merge them into one finding.
- **False positives**: only `lamports - Rent::get()?.minimum_balance(data_len)` is transferred out.
- **Severity**: a first buy or last sell/withdrawal failing due to the rent boundary is P2; "the amount is only on the order of rent" and "anyone can donate to unblock it" are not reasons to downgrade to P3.
- **Fix**: modify `lamports` directly on program-owned accounts (see SOL-18); withdrawable amount = current lamports - rent minimum; use internal fields for accounting; invariants compare `lamports - rent_min` with the internal reserve.
- **Source**: radar `missing_rent_exemption_check`; System Program / Rent semantics; bench solana-1 M-02

### SOL-21 Account space and realloc · default P2 (P1 when a vault is shrunk with a refund)
- **What to look for**: `space` omits the 8-byte discriminator, the 4-byte length prefix and max length of `String`/`Vec`, the 1 byte of `Option`; an unbounded `Vec` makes all writes fail once the account is full; `realloc::zero = false` exposes old data when shrinking then growing in the same transaction; **Anchor v1 shrinking realloc refunds all lamports above the new rent minimum to payer** - for a vault holding SOL this is a withdrawal; growth per instruction is capped at 10 KiB.
- **How to confirm**: fill up to `max_len` and write again; call a shrink on a vault-type account.
- **False positives**: uses `#[derive(InitSpace)]` + `#[max_len(N)]` and vaults never realloc.
- **Fix**: `space = 8 + State::INIT_SPACE`; grow with `realloc::zero = true`; never shrink-realloc accounts holding SOL; cap collection lengths.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (realloc warning), references/space.mdx

### SOL-22 Incompatible account layout upgrade · default P1
- **What to look for**: an upgrade inserts/reorders fields in an `#[account]`, so old accounts fail to deserialize (funds stuck) or fields are misaligned (authority read as some other value); default values of new fields on old accounts are unsafe.
- **How to confirm**: create accounts with the old version -> deploy the new version -> run every instruction.
- **False positives**: fields are only appended at the end, with reserved `_reserved: [u8; N]` and length handling.
- **Fix**: version field + migration instruction (Anchor 1.0 `Migration<'info, From, To>`); append only; reserve padding; test "old account + new program".
- **Source**: solana-foundation/anchor@d5b56d8d release-notes/1-0-0.mdx (Migration type); sec-web3-common W3-10

### 4. CPI

### SOL-23 Arbitrary CPI (target program ID not validated) · default P0
- **What to look for**: `token_program: AccountInfo` / `UncheckedAccount` used directly in `invoke`; Anchor 1.0's untyped `Program<'info>` **only checks executable**; native `spl_token::instruction::transfer(token_program.key, ..)` uses the passed-in key. The attacker passes their own program; the "transfer" does nothing but is treated as success.
- **How to confirm**: replace the token program with a no-op program and check whether the protocol records the deposit.
- **False positives**: `Program<'info, Token>`, `Interface<'info, TokenInterface>`, `address = spl_token::ID`.
- **Fix**: native `if *token_program.key != spl_token::ID { return Err(ProgramError::IncorrectProgramId); }`; in Anchor use the concrete type.
- **Source**: slowmist@1efbc2e9 "Arbitrary cpi"; solana-foundation/anchor@d5b56d8d release-notes/1-0-0.mdx (Generic Program type); radar `arbitrary_cpi`, `unchecked_cpi_program_invoke`

### SOL-24 CPI signer privileges passed to an untrusted program · default P0
- **What to look for**: during a CPI, signer / writable privileges are **passed through unchanged** to the callee. Plugins, routers, aggregators, callbacks, transfer hooks, etc. call a **variable** program and pass: the user's `Signer` (the callee can directly `system_program::transfer` the user's SOL or move the user's tokens), or the program PDA's `invoke_signed` signature (the callee acts as your vault authority). `invoke_signed` seeds concatenate user input.
- **How to confirm**: use a malicious callee program to move the signer's assets during the CPI.
- **False positives**: the callee is fixed and trusted (SPL Token, System).
- **Fix**: only `invoke_signed` fixed programs; drop unnecessary signers before calling a variable program; allowlist program IDs; compare key account balances before and after the CPI.
- **Source**: radar `cpi_authority_bypass`, `invoke_signed_unvalidated_seeds`; Solana CPI privilege extension rules (Solana Docs "Cross Program Invocation")

### SOL-25 No `reload()` after CPI (stale data) · default P1
- **What to look for**: Anchor accounts are deserialized at the start of the handler; after a CPI (mint_to, transfer, swap) changes on-chain data, the in-memory copy is not updated; then `vault.amount` / `mint.supply` are used to compute shares. Reverse direction: this program's account is modified in memory before the CPI, the callee (including a self-CPI) reads the old value, and on exit Anchor overwrites the CPI's changes with the old struct.
- **How to confirm**: print `amount` before and after the CPI, or assert that the final shares differ from the expected value.
- **False positives**: the account is not read again after the CPI.
- **Fix**: `token::transfer_checked(..)?; ctx.accounts.vault.reload()?;` (since Anchor 1.0 `reload` re-validates owner).
- **Source**: slowmist@1efbc2e9 "Account Reloading"; solana-foundation/anchor@d5b56d8d release-notes/1-0-0.mdx (Owner check on account reload)

### SOL-26 No re-check of owner / lamports / key balances after CPI · default P1
- **What to look for**: after a writable account is handed to an external program, the callee can `assign` a new owner (if the account is also a signer), close the account, or change balances; the program still assumes the account state is unchanged after the CPI (e.g. the owner check was only done before the CPI).
- **How to confirm**: have a malicious callee change the owner / move lamports during the CPI, and see whether the caller notices.
- **False positives**: the callee is fixed and trusted.
- **Fix**: after the CPI re-check owner and the balance delta: `require!(vault_after >= vault_before + expected, ..)`.
- **Source**: radar `owner_check_after_cpi`; compiled for this pack

### SOL-27 Swallowed CPI / function errors, return data source not validated · default P1
- **What to look for**: `let _ = invoke(..)`, `.ok()`, building an SPL instruction but forgetting `?`; `get_return_data()` without checking that the returned program id is the expected program (it may come from some other, deeper program); `unwrap()` / `expect()` panicking on user-controlled input (DoS).
- **How to confirm**: make the callee fail and see whether the caller continues accounting.
- **False positives**: the error is handled explicitly and business state is rolled back.
- **Fix**: end every `invoke` / CPI with `?`; `let (pid, data) = get_return_data().ok_or(..)?; require_keys_eq!(pid, EXPECTED_ID);`; use `ok_or(ErrorCode::X)?` instead of `unwrap()`.
- **Source**: slowmist@1efbc2e9 "Error not handled"

### 5. Instruction introspection and signatures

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
- **Fix**: require `num_signatures == 1`; all `*_instruction_index == u16::MAX` (pointing to this instruction); extract pubkey / message via the offsets and compare byte by byte with the expected values; validate that instruction's `program_id == ed25519_program::ID`, and locate it with a relative index (SOL-28).
- **Source**: Solana Docs "Ed25519 Program" (offsets struct); compiled for this pack (offsets pointing at other instructions is a public attack pattern)

### SOL-30 Off-chain signatures without domain separation and replay protection · default P0 (W3-28/29/30)
- **What to look for**: signed messages for permit / airdrop claim / relayer / oracle push do not include a nonce, program id, config account key, or expiry; blockhash only prevents whole-transaction replay, **not message replay**; the same signature can be reused across devnet and mainnet.
- **How to confirm**: submit the same signature twice, or submit it to another deployment.
- **False positives**: the message contains a one-time ID, and usage is recorded with a PDA (seeds include the ID) - `init` failing rejects the replay.
- **Fix**: message = `program_id ‖ config_key ‖ action ‖ args ‖ nonce ‖ expiry`; `init` a `[b"used", nonce]` PDA as the replay marker.
- **Source**: sec-web3-common W3-28~31; compiled for this pack

### 6. Arithmetic

### SOL-31 Release build without overflow checks / raw arithmetic · default P1 (P0 when it directly affects balances)
- **What to look for**: `cargo build-sbf` is a release build, where `overflow-checks` is **off** by default and `a + b` wraps silently; `[profile.release]` placed in the program crate's `Cargo.toml` (Cargo only reads profiles from the workspace root; those in members are ignored); AI removed this setting from the Anchor template.
- **How to confirm**: `grep -A5 'profile.release' Cargo.toml` (workspace root); boundary-test amounts with `u64::MAX`.
- **False positives**: overflow-checks is on and critical paths use `checked_*` returning explicit errors.
- **Fix**:
  ```toml
  # workspace root Cargo.toml
  [profile.release]
  overflow-checks = true
  ```
  `let bal = user.balance.checked_add(amount).ok_or(ErrorCode::Overflow)?;`
- **Source**: slowmist@1efbc2e9 "Integer overflow or underflow"; radar `unchecked_arithmetics`

### SOL-32 Type truncation, rounding direction, division by zero, saturating masking errors · default P1
- **What to look for**: `u128 as u64`, `i64 as u64` silently truncate/change sign (overflow-checks does not cover `as`); share/interest math rounds in the user's favor (`try_round_u64` should be `try_floor_u64`, W3-18); `saturating_sub` turns an underflow that should error into 0 (an overpaid fee becomes 0); a zero divisor panics; `f64` for amounts (Anchor v2 lets NaN into instruction arguments).
- **How to confirm**: minimum/maximum/zero inputs; whether a deposit->withdraw round trip yields a net profit.
- **False positives**: the value range is already strictly limited by earlier checks.
- **Fix**: `u64::try_from(x).map_err(|_| ErrorCode::Overflow)?`; round deposits down and withdrawals/debt up; use `checked_sub` and return an error; integer fixed-point instead of floating point.
- **Source**: slowmist@1efbc2e9 "Loss of precision", "Inaccurate calculation results", "Panic due to division by zero"; solana-foundation/anchor@d5b56d8d release-notes/2-0-0-rc-2.mdx (NaN); radar `unsafe_integer_downcast`, `loss_of_precision`

### 7. SPL Token and Token-2022

### SOL-33 Token account mint / authority / token program not validated · default P0
- **What to look for**: `Account<'info, TokenAccount>` only checks that the owner is the token program and that it deserializes; it **does not check mint or authority**; a user can pass a token account of a fake mint and deposit "USDC"; the vault is not bound to the pool PDA; `InterfaceAccount<Mint>` does not match `token_program`.
- **How to confirm**: call deposit with a token account of another mint (minted by the attacker).
- **False positives**: `token::mint`, `token::authority`, or `associated_token::*` constraints are already present.
- **Fix**:
  ```rust
  #[account(mut, token::mint = pool.mint, token::authority = user, token::token_program = token_program)]
  pub user_ata: InterfaceAccount<'info, TokenAccount>,
  #[account(mut, address = pool.vault)]
  pub vault: InterfaceAccount<'info, TokenAccount>,
  ```
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (SPL Constraints); radar `missing_token_mint_constraint`, `missing_token_authority_constraint`, `unchecked_token_account_owner`

### SOL-34 Escrowed token account retains delegate / close authority, or owner can be changed · default P1
- **What to look for**: the protocol takes over a user-supplied token account (`set_authority` to a PDA) as escrow, but the original delegate / `delegated_amount` / close_authority are not cleared -> the original user can still move or close it; "the address is an ATA" is used instead of reading the current owner (the owner of a non-ImmutableOwner account can be changed via `SetAuthority`).
- **How to confirm**: approve yourself first, then deposit; after the deposit, move funds out using the delegate.
- **False positives**: the escrow account is created by the program itself (a new account with the PDA as authority).
- **Fix**: use only vaults the program creates; or validate `delegate.is_none() && close_authority.is_none()`; clear the delegate when the token program transfers the owner internally.
- **Source**: slowmist@1efbc2e9 "Timely state reset"; radar `spl_token_mint_consistency`

### SOL-35 Mixing Token and Token-2022 · default P1
- **What to look for**: using `transfer` (instead of `transfer_checked`) for a Token-2022 mint - mints with a hook / fee fail or bypass extension semantics; native code parsing Token-2022 accounts with `spl_token::state::Account::unpack` (fails when length > 165); `Interface<TokenInterface>` accepts both programs but the amount/extension logic is written only for classic Token; `mint.owner` not compared with the passed-in token program.
- **How to confirm**: run the deposit/withdraw path with a Token-2022 mint that has extensions.
- **False positives**: `Program<'info, Token>` explicitly supports only classic Token.
- **Fix**: `token_interface::transfer_checked(ctx, amount, mint.decimals)`; native code uses `StateWithExtensions::<Account>::unpack`; `mint::token_program = token_program`.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (`*::token_program`); SPL Token-2022 documentation

### SOL-36 Token-2022 transfer fee accounted at the requested amount · default P1 (W3-56)
- **What to look for**: with the TransferFee extension, received = requested - fee; the fee is set by the mint's fee authority and can change in later epochs; the protocol accounts by `amount` -> insolvent.
- **How to confirm**: deposit with a 1% fee mint and then withdraw everything.
- **False positives**: rejects mints with TransferFee, or accounts by the vault balance delta.
- **Fix**: after `vault.reload()?`, credit the balance delta; or read `TransferFeeConfig` and compute `calculate_epoch_fee`.
- **Source**: SPL Token-2022 documentation (Transfer Fees); sec-web3-common W3-56

### SOL-37 Token-2022 Transfer Hook · default P1
- **What to look for**: (a) the protocol accepts mints with a hook: the hook program is controlled by the mint's hook authority and is upgradeable, and can make transfers fail at any time (freezing withdrawals/liquidations) or require extra accounts; the protocol's CPI does not include the accounts in `ExtraAccountMetaList`, so it always fails. (b) When **writing a hook program**: `Execute` does not verify that the call comes from a token program transfer (check the source token account's `TransferHookAccount.transferring == true`), so anyone can call the hook directly and tamper with its state; accounts in the hook are downgraded to read-only, so attempted writes fail.
- **How to confirm**: (a) deploy a hook that always fails; (b) call the hook's Execute directly.
- **False positives**: the mint allowlist does not include the hook extension.
- **Fix**: on the protocol side, allowlist hook program IDs or reject them; use the extra-account resolution helpers from `spl_transfer_hook_interface` for CPIs; on the hook side, assert the `transferring` flag and that the mint matches.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (extensions::transfer_hook); SPL Transfer Hook Interface documentation

### SOL-38 Dangerous Token-2022 extensions not rejected (permanent delegate, close authority, freezing, confidential transfer, etc.) · default P1
- **What to look for**: the protocol (pool, lending, escrow) accepts any Token-2022 mint: **PermanentDelegate** can move/burn tokens from the protocol vault at any time; **MintCloseAuthority** can close the mint when supply is 0 and re-create it with different decimals/extensions, invalidating cached precision; **DefaultAccountState=Frozen**, freeze authority, **Pausable** can freeze the vault; with **ConfidentialTransfer** balances sit in encrypted pending state and `amount` does not reflect them; **InterestBearing / ScaledUiAmount** UI amount != raw amount; **NonTransferable** makes withdrawals fail; **CpiGuard** makes user accounts reject delegated transfers within a CPI.
- **How to confirm**: list the mint's extensions with `get_extension_types()` and reason through each one's impact on conservation of funds and availability.
- **False positives**: the mint allowlist is reviewed by governance.
- **Fix**:
  ```rust
  let data = mint_info.try_borrow_data()?;
  let mint = StateWithExtensions::<spl_token_2022::state::Mint>::unpack(&data)?;
  for ext in mint.get_extension_types()? {
      require!(ALLOWED_EXTS.contains(&ext), ErrorCode::UnsupportedMintExtension);
  }
  ```
  Always account using the raw `amount`.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (Token Extensions Constraints), release-notes/2-0-0-rc-2.mdx (CPI guard); SPL Token-2022 extension documentation

### SOL-39 Mismanaged mint / freeze authority · default P1 (W3-46)
- **What to look for**: the mint authority of the protocol's LP/receipt token is a deployer private key rather than a PDA (unlimited minting); freeze authority not cleared (can freeze users); accepted collateral mints have active mint/freeze authorities (the issuer can mint more / freeze the vault); the `set_authority` instruction has no access check.
- **How to confirm**: `spl-token display <mint>` to view authorities; check the constraints where the program creates mints.
- **False positives**: stablecoins and the like with a centralized issuer, where the risk is documented.
- **Fix**: `#[account(init, payer = admin, mint::decimals = 6, mint::authority = pool_authority, mint::freeze_authority = pool_authority)]` or set freeze to `None`; the collateral allowlist records each mint's authority status.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (`mint::*`); radar `missing_freeze_authority_check`, `unprotected_mint_entrypoint`, `mint_configuration_unvalidated`

### SOL-40 SOL / wSOL handling errors · default P2
- **What to look for**: lamports transferred to a wSOL account without `sync_native`, so the balance is not updated; closing a wSOL account refunds all lamports to the close target; the rent portion of `is_native` accounts not handled; the same protocol accepts both native SOL and wSOL but the two paths validate inconsistently (W3-60).
- **How to confirm**: deposit and withdraw via each path and compare accounting.
- **False positives**: only one of them is supported.
- **Fix**: `token::sync_native` after transferring in; wrap SOL into wSOL at the entry point and run the same logic.
- **Source**: SPL Token documentation (Native mint / SyncNative); sec-web3-common W3-60

### 8. Oracles and economic attacks

### SOL-41 Incomplete Pyth price validation · default P1 (P0 when any price account is accepted)
- **What to look for**: in the Pyth pull model, `PriceUpdateV2` accounts can be submitted by anyone (any feed, signed prices from any historical moment): `feed_id` not validated (passing BONK's price account as SOL); freshness not validated (`get_price_unchecked`); accepting `VerificationLevel::Partial`; ignoring the `conf` confidence interval; mishandling the `exponent`; price <= 0. With the old push model, `status == Trading` not checked.
- **How to confirm**: submit a price update account for another feed or an old time.
- **False positives**: display only.
- **Fix**:
  ```rust
  let p = ctx.accounts.price_update.get_price_no_older_than(&Clock::get()?, MAX_AGE_SECS, &cfg.feed_id)?;
  require!(p.price > 0, ErrorCode::BadPrice);
  require!((p.conf as u128) * 10_000 <= (p.price as u128) * MAX_CONF_BPS, ErrorCode::PriceUncertain);
  ```
  `get_price_no_older_than` requires `VerificationLevel::Full` by default; do not relax it with `*_with_custom_verification_level`, and do not use `get_price_unchecked`. `feed_id` comes from config, not instruction arguments.
- **Source**: slowmist@1efbc2e9 "Pyth oracle check"; radar `missing_pyth_confidence_interval`, `unvalidated_price_data_account`; sec-web3-common W3-12

### SOL-42 Other oracles / custom price sources not validated · default P1 (W3-11/12/16)
- **What to look for**: Switchboard feed without validation of owner and feed key, slot-based staleness, minimum sample count/standard deviation; using AMM pool account reserves (Raydium/Orca/Whirlpool `sqrt_price`) for valuation; the price account key passed in by the user instead of stored in config.
- **How to confirm**: price with a stale feed / someone else's feed / a pool manipulated in the same transaction.
- **False positives**: multiple sources + deviation circuit breaker.
- **Fix**: store the feed key in config and use `address = cfg.oracle`; validate owner, staleness (slot), variance; do not use spot pool prices.
- **Source**: slowmist@1efbc2e9 "Account owner or program id check" (oracle example); radar `anchor_spot_price_oracle`; sec-web3-common W3-11~16

### SOL-43 Missing slippage and deadline (Jito bundle sandwiching) · default P1 (W3-33/34)
- **What to look for**: swap / share deposit-withdraw / liquidation reward instructions have no caller-supplied `min_out` / `max_in`; `min_out` computed on-chain from the current price (W3-35); no expiry (`Clock::get()?.unix_timestamp`). On Solana, Jito bundles allow sandwiching without gas bidding.
- **How to confirm**: insert pool transactions before and after inside a bundle.
- **False positives**: the amount is exact with no price dependency.
- **Fix**: `require!(out >= min_out, Slippage); require!(Clock::get()?.unix_timestamp <= deadline, Expired);`
- **Source**: radar `anchor_missing_min_output`, `missing_slippage_on_swap`, `missing_deadline_on_swap`; sec-web3-common W3-33~35

### SOL-44 Randomness from predictable on-chain data · default P1
- **What to look for**: `Clock` slot/timestamp, recent blockhash, SlotHashes used as a randomness source for lotteries/rarity; the leader can influence them, and the submitter can simulate first and then decide whether to submit.
- **How to confirm**: whether the result can be computed before the transaction is submitted.
- **False positives**: the randomness does not affect value.
- **Fix**: VRF (e.g. Switchboard randomness) + commit-reveal, with settlement in a separate instruction after the reveal.
- **Source**: radar `insecure_clock_randomness`, `insecure_randomness`

### 9. Resources, transaction format, and operations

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
