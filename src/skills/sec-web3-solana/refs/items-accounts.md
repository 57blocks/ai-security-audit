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
- **Also check**: another program's account (vote account, stake account, AMM pool, oracle) read with hard-coded byte ranges instead of that program's deserializer: the wrong field is read (`node_pubkey` instead of `authorized_withdrawer`) and the leading version enum (`VoteStateVersions`) is ignored. Use the owner program's crate, or check the version tag before reading offsets (SPL single-pool Zellic 2023-06 3.1, https://github.com/solana-labs/security-audits/blob/master/spl/ZellicSinglePoolAudit-2023-06-21.pdf).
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
- **What to look for**: native programs with multiple Borsh structs and no type tag, so a `User` account can be deserialized as `Admin`; a custom all-zero discriminator (indistinguishable from an uninitialized account); different instances of a generic Anchor account `State<T>` sharing a discriminator; `AccountLoader`/zero-copy manual `from_bytes` skipping the discriminator; on Anchor <1.0, program accounts with an all-zero discriminator can be taken over by old IDL instructions; Anchor itself rejects all-zero account discriminators only from 1.2.0.
- **Versioned loaders**: `if discriminator == V1 { parse V1 } else { parse V2 }` with no check that the else branch holds V2's discriminator accepts any other account type the program owns as V2. Each branch checks its own type tag, and the fallback is an error.
- **How to confirm**: pass one account type's data as another (a compatible byte-layout prefix is enough) and check whether it is accepted.
- **False positives**: uses Anchor `#[account]` with no custom discriminator and no generics.
- **Fix**: in native programs, put an `AccountType` enum in the first byte and compare it on every load; in Anchor, distinguish types with different structs rather than generic parameters; do not use an all-zero discriminator.
  ```rust
  let data = acc.try_borrow_data()?;
  if data.first() != Some(&(AccountType::Admin as u8)) { return Err(ProgramError::InvalidAccountData); }
  ```
- **Source**: slowmist@1efbc2e9 "Type cosplay"; solana-foundation/anchor@d5b56d8d docs-v2/.../v1/security/footguns.mdx (zeroed discriminators, generic account types), references/account-constraints.mdx (discriminator); radar `type_cosplay`; Accretion 2025-05 Realms A25REA1 M-1

### SOL-05 Unconstrained `UncheckedAccount` / `AccountInfo` · default P0
- **What to look for**: the `/// CHECK:` comment is documentation that lets the code compile and **performs no check at all**; AI often just writes `/// CHECK: safe`. Since Anchor 1.0, `AccountInfo` in `Accounts` produces a warning.
- **How to confirm**: for each `UncheckedAccount`, find the manual owner / key / data checks on it in the handler; if there are none, test by passing an arbitrary account.
- **False positives**: used only as a lamports recipient and the recipient is fixed by `address =` or `has_one`; or used only as a PDA signer in a CPI with constrained seeds.
- **Fix**: switch to a strong type; otherwise `#[account(address = config.treasury)]` / `owner =` / `seeds =`, and write the real checks into `/// CHECK:`.
- **Source**: solana-foundation/anchor@d5b56d8d docs-v2/.../v2/security/secure-by-default.mdx, release-notes/1-0-0.mdx (Deprecate AccountInfo); radar `unconstrained_uncheckedaccount`

### SOL-06 Native / pinocchio program missing manual checks · default P0
- **What to look for**: without `#[derive(Accounts)]` every check must be written by hand: account count (`accounts[3]` out-of-bounds panic), signer, owner, type tag, PDA derivation, data length (`data[0..8]` out of bounds), **the same account appearing multiple times**; in pinocchio, two simultaneous mutable references via `borrow_unchecked_mut` are UB; wrong offsets in Anchor v2 `view()` raw byte writes.
- **Also check**: "the CPI would fail anyway, so skip the check" is not a safe default (SOL-60).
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
- **What to look for**: two `mut` accounts can be the same one: `from` and `to` being the same position doubles the balance (W3-26); Anchor <1.0 has no default protection; >=1.0 only checks the types that serialize on exit (`Account`, `LazyAccount`, `InterfaceAccount`, `Migration`, plus `init_if_needed` fields), not `AccountLoader`, `UncheckedAccount`, `remaining_accounts`, or fields marked `dup`. Anchor serializes in field order on exit, so later writes overwrite earlier ones.
- **How to confirm**: pass the same address in two positions and compare state before and after.
- **False positives**: Anchor >=1.0 and both are `Account` / `LazyAccount` / `InterfaceAccount` / `Migration` without `dup`.
- **Fix**: `#[account(mut, constraint = to.key() != from.key() @ ErrorCode::SameAccount)]`.
- **Source**: slowmist@1efbc2e9 "Duplicate mutable accounts"; solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (`dup`), release-notes/1-0-0.mdx; otter-sec/anchor@c414468 CHANGELOG.md 1.0.0 (#4202, #4239); radar `duplicate_mutable_accounts`

### SOL-10 Anchor constraint pitfalls · default P1
- **What to look for**: (a) an `Account<T>` is modified but not marked `mut` -> not serialized on exit, **state silently lost** (e.g. the "claimed" flag is not saved -> repeated claims); (b) `has_one = x` requires the struct field name to match the account field name, and when names differ AI deletes the constraint; (c) wrong logic in a `constraint = ` expression (`||` / negation / comparing the wrong field); (d) `#[instruction(..)]` argument order differs from the handler (silently misaligned in <1.0); (e) `Option<Account>` passed as `None` skips all checks and the handler allows by default; (f) `seeds` use fields of an unvalidated account.
- **How to confirm**: for each constraint ask "can the attacker make it true while the semantics are wrong"; use a PoC to assert that on-chain state actually changed.
- **False positives**: —
- **Fix**: see [anchor-constraints.md](anchor-constraints.md); explicitly `match` `Option` accounts in the handler and take the strictest path for `None`.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx, release-notes/1-0-0.mdx (`#[instruction]` argument validation), 2-0-0-rc-2.mdx (optional accounts cannot be seeds)

### SOL-49 Role account's own invariants not constrained · default P1
- **What to look for**: accounts of the same type play different **roles** in one instruction (quote pool / base pool, fee pool, treasury, primary / secondary oracle, source / destination vault), and the handler relies on role-specific invariants (e.g. the quote pool satisfies `token_mint == quote_token_mint`, `kind == Treasury`, `is_primary`), but the Accounts struct only constrains its **relationships** to other accounts (`has_one`, equal authority, equal mint), not the role itself, and does not pin it to a unique instance with seeds / `address =`. Difference from SOL-03: what is passed here is not "someone else's" account, but an account that is "valid in its relationships but unqualified for the role".
- **How to confirm**: for each role field, list the handler's implicit assumptions (which fields it reads and what values it assumes), and find the matching `constraint` / seeds line for each; if any assumption has no enforcement point, construct an account that "satisfies all relationship constraints but not the role invariant" (e.g. pass a pool with base = USDC, quote = any token as the quote pool), and trace where fees, reserves, and price readings actually get recorded.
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

### SOL-58 Transient owner spoofing: an address trusted as type X after a single owner check · default P1
- **What to look for**: an owner check is a fact about one moment, not a permanent type. (a) An address is validated once (on registration, config, position open) and stored; later instructions load the stored key and read its data without re-checking owner and type. Whoever holds the keypair of a non-PDA address (keypair token accounts, feed or "wallet" accounts) can close it and re-create it at the same address owned by their own program, with chosen bytes. (b) "Owned by System, so it is a plain wallet": an empty address can be allocated and assigned to another program by its key holder later in the same transaction. (c) Owner is Token/Token-2022, but a mint is passed where a token account is expected (or the reverse); owner without a type or length check (SOL-04). (d) Owner checked before a CPI that receives the account writable and signed (SOL-26). A populated account cannot simply be reassigned (an owner change needs zeroed data), so look for close-and-recreate or empty-address paths.
- **False positives**: the address is a PDA of this program (but not when another program owns the account at that address and its `Initialize` is permissionless, SOL-76), or a canonical ATA re-derived on use; every instruction that reads it re-checks owner and discriminator (Anchor `Account<T>` / `InterfaceAccount<T>` on each call).
- **How to confirm**: in LiteSVM store the address through the normal path, then `set_account` an attacker-owned account with the same layout at that address and replay the consuming instruction.
- **Fix**: re-validate owner, type tag and bindings (mint, authority) every time the account is read; store PDAs or canonical ATAs rather than arbitrary keys; do not treat "System-owned" as "cannot change".
- **Source**: sanbir/solana-auditor-skills@e501915 solana-auditor/references/attack-vectors/attack-vectors-5.md V101 (idea); Solana account model (owner change requires zeroed data; zero-lamport accounts are dropped after the transaction); compiled for this pack

### SOL-59 `unsafe` casts, alignment and packed structs; zero-copy casts before length/discriminator checks · default P1
- **What to look for**: `&*(data.as_ptr() as *const T)`, `transmute`, `from_raw_parts`, `bytemuck::from_bytes` at hand-computed offsets. (a) Cast before `data.len() >= tag_len + size_of::<T>()` and the tag check: out-of-bounds reads, or another type's bytes read as `T`. (b) Alignment: account data starts 8-byte aligned, but a 1- or 2-byte tag/version prefix shifts the body, so `u64`/`u128` fields become misaligned; a misaligned reference is UB in Rust even where the VM tolerates the load, and `bytemuck::from_bytes` panics (Anchor's `AccountLoader` panicked on this up to 1.2.2; the next release returns an error). (c) `#[repr(packed)]` field references, or `#[repr(C)]` with implicit padding. (d) Types with invalid bit patterns (`bool`, enums, `char`, `NonZero*`) cast from attacker-written bytes. (e) `align_of::<u128>()` is 8 on SBF but larger on some hosts, so host tests and off-chain parsers can compute different offsets.
- **Also check**: instruction and opcode argument structs declared `#[repr(C, packed)]` (Steel `instruction!` args, hand-rolled `try_from_bytes` on instruction data) and read in place: every borrow of a multi-byte field (`&args.amount`, a method taking `&self` on a field, `format!`/`assert_eq!` on it) is a misaligned reference, which is undefined behaviour even when the build passes. Copy fields out by value (`{ args.amount }`) or store them as byte arrays. Memory safety beyond casts: a loop or index bound taken from a caller-supplied count (`num_`, `len`) that writes into a fixed-size array in account data has no bounds check in native C or `unsafe` Rust (Pyth oracle client Zellic 3.1, https://raw.githubusercontent.com/Zellic/publications/master/Pyth%20Oracle%20Client%20-%20Zellic%20Audit%20Report.pdf). A custom `#[global_allocator]` or bump allocator must check `pos + size` for overflow and against `HEAP_START + heap_len`, or a large `Vec` request returns memory outside the heap (Mango v4 OtterSec v0.24.3 OS-MNG-ADV-02, https://raw.githubusercontent.com/blockworks-foundation/mango-v4/HEAD/audits/Audit_OtterSec_Mango_v0.24.3.pdf). Hand-written trees, slabs or red-black structures in account data (order books, critbit) whose iterators or `get_mut` can return the same node twice or alias two `&mut`: run them under Miri and check that forward and backward iterators stop when they meet (Phoenix OtterSec OS-EPS-ADV-00, https://raw.githubusercontent.com/Ellipsis-Labs/phoenix-v1/HEAD/audits/OtterSec.pdf).
- **False positives**: `Pod` types read through `bytemuck::try_from_bytes` after length and tag checks; multi-byte fields stored as `[u8; N]` and decoded with `from_le_bytes`.
- **How to confirm**: pass an account shorter than the struct and one with the wrong tag; run the parsing code under Miri; add `const` asserts on `size_of`/offsets and compare host vs SBF builds.
- **Fix**: check length, then tag, then cast; keep the body aligned (tag length a multiple of the body alignment) or store integers as byte arrays; store flags as `u8` and validate the value; no `repr(packed)` references.
- **Source**: otter-sec/anchor@c414468 lang/src/accounts/account_loader.rs (`check_size`, `check_alignment`), CHANGELOG.md (Unreleased #5247, 1.2.0 #4555); pinocchio@1d7a9ca sdk/src/lib.rs (`BPF_ALIGN_OF_U128`); solana-foundation/solana-dev-skill@c9da262 skills/solana-dev/references/programs/pinocchio.md (zero-copy layout); bench solana-13 (release round 2026-12)

### SOL-60 Pinocchio lazy entrypoint / hand-rolled parsing: paths that never validate an account · default P1 (P0 when a signer/owner check is skipped on a value path)
- **What to look for**: `lazy_program_entrypoint!` gives an `InstructionContext`; accounts are read one by one with `next_account()`, which returns `MaybeAccount::Duplicated(index)` for a repeated account. Calling `assume_account()` on it panics (DoS); mapping the index back must re-apply the checks and handle aliasing. Branches that return early or read only the first N accounts leave the rest unvalidated; `remaining()` is not checked before `next_account_unchecked()` (UB). The lazy entrypoint installs no allocator or panic handler, and `no_allocator!` makes any allocation panic. With `program_entrypoint!(f, MAX)` accounts beyond MAX are silently ignored. Instruction data parsed by hand (`data[0]`, `data[1..9]`) without length checks or with trailing bytes accepted. A new instruction variant copies the parser but drops a signer or owner check.
- **Also check**: "skip pre-validation because the CPI would fail anyway" comes from third-party guidance (solana-dev-skill), not from Pinocchio's own docs. A CPI enforces only what the callee checks under its own rules: SPL Token checks that the source authority signed, not that the destination is your vault, that the mint is the pool's, or that the account belongs to this user; the callee itself may be attacker-chosen (SOL-23); values read or state written before the CPI are already trusted; and a PDA signature you add can be what makes the CPI succeed. Drop a check only when the callee provably enforces the same property and nothing reads the account first.
- **How to confirm**: per instruction, list accounts read vs accounts validated; send the same account twice, extra accounts, short data, a wrong owner, a non-signer.
- **Fix**: one `validate()` per instruction that checks count, resolves duplicates (reject where aliasing is unsafe), signer, writable, owner, tag and PDA bindings before any read; check `instruction_data` length exactly.
- **Source**: pinocchio@1d7a9ca sdk/src/entrypoint/lazy.rs (`MaybeAccount`, no allocator/panic handler), sdk/src/entrypoint/mod.rs (accounts beyond MAX ignored); solana-foundation/solana-dev-skill@c9da262 skills/solana-dev/references/programs/pinocchio.md "Skip Redundant Checks" (the advice rebutted here); solanabr/auditor-skill@8ecccb4 known-vectors (idea only)

### SOL-61 Zero-copy lifecycle: `load_init` vs `load_mut`, layout drift, `RefMut` held across a CPI · default P2
- **What to look for**: (a) `load_init` only requires program ownership and an all-zero discriminator; with `#[account(zero)]` or a pre-allocated account, whoever calls first initializes it (create and initialize in one transaction). (b) Layout drift: zero-copy data is raw bytes, so reordering, inserting or retyping fields in an upgrade silently reinterprets existing accounts with no deserialization error; growing the struct makes old accounts fail the size check until reallocated (Anchor returns an error from 1.2.0, panicked before). (c) A `Ref`/`RefMut` from `load`/`load_mut`/`try_borrow_mut_data` still alive when a CPI receives the same account: solana-program's `invoke` fails with a borrow error (DoS on that path); copying the struct out, calling, then writing the copy back overwrites the callee's changes (SOL-25); unchecked invoke variants skip the borrow check and alias live data. (d) `AccountLoader` is outside Anchor's duplicate check (SOL-09). (e) Hand-written `PartialEq` or comparison functions between a zero-copy view and its owned type (or between two versions of a state) that validate a transition: list the struct's fields, including extension and version fields, and confirm the comparison covers each one; a skipped field lets two different accounts pass as equal.
- **False positives**: the guard is dropped (scoped block) before the CPI and re-loaded after; layout changes are append-only into reserved padding with a version field.
- **How to confirm**: diff struct definitions against the deployed version; call the CPI path while a guard is live; read an old-layout account with the new build in LiteSVM.
- **Fix**: scope `load_mut` guards to end before any CPI and re-`load` afterwards; keep a version byte and reserved bytes; migrate explicitly (SOL-22, SOL-67).
- **Source**: otter-sec/anchor@c414468 lang/src/accounts/account_loader.rs (`load_init`, `load_mut`), CHANGELOG.md 1.2.0 (#4555, #4633); solana-cpi 3.1.0 `invoke_signed` (borrow check before CPI)
