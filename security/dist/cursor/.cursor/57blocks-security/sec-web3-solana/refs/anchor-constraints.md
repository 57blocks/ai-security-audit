# Anchor account types and constraints quick reference (what is checked / what is not)

Use together with [../SKILL.md](../SKILL.md). Adapted (Apache-2.0) from `docs/content/docs/references/account-types.mdx`, `account-constraints.mdx`, and `docs-v2/.../security/*.mdx` in solana-foundation/anchor (now otter-sec/anchor) @d5b56d8d. Targets Anchor 1.x; differences in 0.29~0.32 are noted separately.

## 1. Account types

| Type | Checked automatically | **Not** checked (add yourself) | Related items |
|---|---|---|---|
| `Signer<'info>` | `is_signer` | owner, data, relationship to other accounts | SOL-01 |
| `Account<'info, T>` | owner == `T::owner()` (this program), discriminator, deserialization | relationship to other accounts/signers (`has_one`), whether the same account is passed twice (<1.0) | SOL-03, SOL-09 |
| `InterfaceAccount<'info, T>` | owner is one of the interface program set (e.g. Token or Token-2022), deserialization | whether it is the same program as `token_program`, mint/authority | SOL-33, SOL-35 |
| `AccountLoader<'info, T>` (zero-copy) | owner, discriminator (on `load*`) | duplicate mutable accounts (not covered by the 1.0 dup check), relationships | SOL-09 |
| `Program<'info, T>` | address == `T::id()` and executable | — | SOL-23 |
| `Program<'info>` (1.0, no type parameter) | **only checks executable** | which program it is - must not be used as a CPI target | SOL-23 |
| `Interface<'info, T>` | address is in the interface program set | which one exactly | SOL-35 |
| `SystemAccount<'info>` | owner == System Program | whether it signed, relationships | — |
| `Sysvar<'info, T>` | address == sysvar ID | — | SOL-07 |
| `UncheckedAccount<'info>` / `AccountInfo` | **none** | everything; `/// CHECK:` is documentation only | SOL-05 |
| `Option<Account<..>>` | same as `Account` when passed; the client passes this program's ID to mean None | whether the handler's None branch is safe | SOL-10 |
| `Migration<'info, From, To>` | owner, initialized, deserializable as `From` | the migration logic itself; pair with `realloc` | SOL-22 |
| `ctx.remaining_accounts` | **none** | everything | SOL-08 |

**Write-back rule (easy to get wrong)**: typed accounts are written back at the end of the instruction only when the field is marked `mut`; modifications to fields not marked `mut` are silently dropped (SOL-10a). If an account's owner is changed by a CPI during the instruction, write-back fails (`AccountOwnedByWrongProgram`); call `exit` before the CPI.

## 2. Constraints

| Constraint | Checks | Common misuse |
|---|---|---|
| `signer` | `is_signer` | Allowed on `UncheckedAccount`, but the `Signer` type is preferred |
| `mut` | `is_writable`; determines whether it is written back on exit | Forgotten -> modifications lost |
| `dup` (1.0) | Allows this `mut` field to be the same as other fields | With `dup`, the handler must handle aliasing itself |
| `init` | Creates via System Program and writes the discriminator; fails if the account already exists | `space` omits the 8-byte discriminator; `payer` is not a signer |
| `init_if_needed` | Creates if missing; validates by type if present | Handler unconditionally overwrites authority (SOL-16); needs the `init-if-needed` feature |
| `seeds = [..], bump` | account == PDA derived from this program (or `seeds::program`) and the seeds; `bump` without a value uses the canonical bump | seeds use fields of an unvalidated account (SOL-12); `bump = arg` comes from an argument (SOL-11) |
| `has_one = x` | `self.x == accounts.x.key()` (**field names must match**) | Names differ, so the constraint is dropped; x itself is not validated as signer |
| `address = expr` | key == expr | expr comes from an argument |
| `owner = expr` | owner == expr; **cannot** override the owner check built into `Account<T>` | Ineffective with `Account<T>`; use on `UncheckedAccount` |
| `executable` | Is a program account | Does not say which program |
| `zero` | Discriminator is 0 (for pre-allocated initialization of >10KiB accounts) | Pre-allocated accounts can be initialized by a front-runner - create and initialize in the same transaction |
| `close = target` | On exit, transfers lamports to target, clears data, returns to System Program | target unvalidated (SOL-19); closing an account that still has a balance/debt |
| `constraint = expr` | Boolean expression | Wrong logic, `||` always true |
| `realloc = n, realloc::payer, realloc::zero` | Resizes and tops up/refunds rent | **When shrinking, refunds all lamports above the new rent minimum to payer** - be careful with vaults; `zero = false` exposes old data |
| `discriminator = ..` | Custom discriminator | All zeros rejected (1.0); in 0.x all zeros can be taken over by IDL instructions |
| `token::mint / token::authority / token::token_program` | Token account fields match the given accounts | Missing mint or authority (SOL-33) |
| `associated_token::mint / authority / token_program` | Address is the corresponding ATA | — |
| `mint::authority / mint::freeze_authority / mint::decimals / mint::token_program` | Mint fields | freeze authority not cleared (SOL-39) |
| `extensions::*` (Token-2022) | Validates extension configuration when creating/reusing a mint | Only effective for mints **created/specified by this program**; does not replace an extension allowlist for arbitrary external mints (SOL-38) |

## 3. Native / pinocchio equivalents

Without `#[derive(Accounts)]`, add each check back by hand (adapted from the comparison table in Anchor v2 `raw-account-access.mdx`):

| What Anchor does automatically | Manual version |
|---|---|
| Account count | Destructure `let [a, b, ..] = accounts else { return Err(NotEnoughAccountKeys) };`; do not index `accounts[i]` directly |
| Discriminator / type tag | Compare the first byte (or first 8 bytes) before parsing the rest |
| owner | `acc.owner == program_id` (for external accounts compare against the corresponding program ID) |
| writable | `acc.is_writable` before borrowing mutably (the runtime also rejects writes, but an early error is clearer) |
| signer | `acc.is_signer` |
| Borrow tracking | Use `try_borrow_mut_data`; pinocchio `borrow_unchecked_mut` requires guaranteeing no other active mutable references |
| PDA derivation | `find_program_address`, or the stored canonical bump + `create_program_address`, then compare |
| Duplicate accounts | Compare keys of all writable accounts pairwise |
| Program ID | Before CPI, `*program.key == spl_token::ID` |
| init | `create_account` (or transfer+allocate+assign when lamports are pre-funded, see SOL-15), then immediately write the type tag |
| close | Transfer lamports -> clear data -> `assign(system_program)` -> `resize(0)` (SOL-18) |

## 4. Version differences

- **0.29~0.32**: no default duplicate mutable account check; `AccountInfo` in Accounts does not warn; IDL management instructions live in the program (all-zero discriminator risk); misaligned `#[instruction(..)]` arguments do not error; `CpiContext::new(program_account_info, ..)`.
- **1.0**: duplicate `mut` `Account<T>` rejected by default (`dup` explicitly allows); IDL managed by the Program Metadata Program; `reload()` re-validates owner; `#[instruction]` argument types/count checked at compile time; `CpiContext::new(Token::id(), ..)` constructed from the program ID; `Migration` type; `anchor init` defaults to a LiteSVM test template; `anchor test` uses Surfpool by default.
- **2.0 (rc, unaudited)**: `Account<T>` requires Pod without padding; `unsafe(dup)` explicitly allows duplicates; `CpiHandle` borrow constraints; `Sysvar<SysvarInstructions>` typed introspection (the account must be passed explicitly); under Wincode serialization NaN is accepted and `HashMap` order is nondeterministic; production builds must not include `idl-build`; test thoroughly before turning off `guardrails`.
