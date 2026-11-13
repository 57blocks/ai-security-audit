# sec-web3-solana items: account validation

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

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
- **How to confirm**: go through the "Native equivalents" table in [anchor-constraints.md](anchor-constraints.md) item by item; for each entry point draw an account table: position / expected owner / signer? / writable? / bound to what.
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
- **Fix**: see [anchor-constraints.md](anchor-constraints.md); explicitly `match` `Option` accounts in the handler and take the strictest path for `None`.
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
