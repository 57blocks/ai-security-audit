# sec-web3-solana items: initialization, closing and account lifecycle

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOL-16 Re-initialization (missing is_initialized / `init_if_needed`) · default P0
- **What to look for**: native programs do not check an initialized flag before initializing; an Anchor `init_if_needed` handler writes `authority = signer` / resets balances every time; a hand-written `initialize` uses `Account<T>` instead of `init` (can be called again on an existing account).
- **How to confirm**: call the initialization instruction again on an initialized account and see whether authority is replaced.
- **False positives**: `init_if_needed` where the handler uses a flag or `if acc.owner == Pubkey::default()` to write only the first time.
- **Fix**: use `init`; when `init_if_needed` is required: `require!(!state.initialized, AlreadyInit)` or assign only when `state.authority == Pubkey::default()`.
- **Source**: slowmist@1efbc2e9 "Account initialized check", "Check initialize"; radar `account_reinitialization`, `init_if_needed_reinitialization`

### SOL-17 Global config initialization can be front-run · default P0 (W3-07/W3-08)
- **What to look for**: `initialize_config` accepts any signer as admin, and deployment and initialization are not in the same transaction -> an attacker initializes first after deployment and becomes admin / sets the fee receiver.
- **Also check**: squatting on creation. A PDA whose seeds include a caller-chosen key (`create_key`, `seed`, `base`) that is not required to sign lets anyone front-run creation at that address with their own members, admin or parameters, and users who fund the predicted address fund the attacker's account; require that key as a `Signer` or put the creator's key in the seeds (Squads v4 Trail of Bits TOB-SQUADS-7, https://raw.githubusercontent.com/trailofbits/publications/master/reviews/2023-10-squadsv4-securityreview.pdf). A "global" config that is not a constant-seed PDA (`seeds = [b"config"]`) lets anyone create a second config with their own authorities, so every consumer must pin the config address (Kamino Liquidity Sec3 C-1, https://github.com/sec3-service/reports/blob/master/reports/sec3_kamino_report.pdf).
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
- **Also check**: native/Pinocchio `realloc`/`resize` to a larger size does not add lamports; the handler must top the account up to `Rent::minimum_balance(new_len)` first, or the instruction fails with `InsufficientFundsForRent` once real growth happens (more signers, a longer description). Tests that shrink then grow, or never grow, hide it; test net growth (Solana Attestation Service OtterSec OS-SAS-ADV-02 https://osec.io/reports/20684d4e-4146-8000-9bc8-e82d683084e4).
- **Serialized lists and TLV regions**: a helper that rewrites an entry with shorter data must shrink the account or zero the tail; otherwise a reader that scans until the end of the data parses the stale bytes as further entries. Check the helper's contract, not only its current callers.
- **How to confirm**: fill up to `max_len` and write again; call a shrink on a vault-type account.
- **False positives**: uses `#[derive(InitSpace)]` + `#[max_len(N)]` and vaults never realloc.
- **Fix**: `space = 8 + State::INIT_SPACE`; grow with `realloc::zero = true`; never shrink-realloc accounts holding SOL; cap collection lengths.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (realloc warning), references/space.mdx; bench solana-10 (0.2.3 validation)

### SOL-22 Incompatible account layout upgrade · default P1
- **What to look for**: an upgrade inserts/reorders fields in an `#[account]`, so old accounts fail to deserialize (funds stuck) or fields are misaligned (authority read as some other value); default values of new fields on old accounts are unsafe.
- **How to confirm**: create accounts with the old version -> deploy the new version -> run every instruction.
- **False positives**: fields are only appended at the end, with reserved `_reserved: [u8; N]` and length handling.
- **Fix**: version field + migration instruction (Anchor 1.0 `Migration<'info, From, To>`); append only; reserve padding; test "old account + new program".
- **Source**: solana-foundation/anchor@d5b56d8d release-notes/1-0-0.mdx (Migration type); sec-web3-common W3-10

### SOL-65 Privileged actions without freshness: durable-nonce pre-signed approvals, zero timelock · default P1 (W3-09/W3-47)
- **What to look for**: admin-change, upgrade, threshold-change, oracle/collateral-list or fee instructions that take effect in the same transaction that approves them, with no delay enforced by program state; approvals (Squads or a home-grown approval account) with no expiry and not bound to a hash of the exact instruction set; a timelock the same quorum can set to zero in the same batch as other changes. A durable nonce keeps a signed transaction valid until the nonce is advanced, so approvals gathered weeks earlier (social engineering, blind signing) can be landed at a moment the attacker picks.
- **Also check**: rate limits on fees and rates ("applies next epoch", "at most +X per epoch"): the delay must count a full elapsed period from the change, not "the epoch number differs", so a change in the last slot of epoch N does not apply at the start of N+1. The per-period cap is measured against the value in force at the start of the period: an update crank that promotes `next_fee` to `fee` must not re-arm the cap, or alternating set and update ratchets the fee without limit (SPL stake-pool Neodyme 2021-10, withdrawal fee limit bypass, https://github.com/solana-labs/security-audits/blob/master/spl/NeodymeStakePoolAudit-2021-10-16.pdf; OtterSec 2023-01 OS-SSP-ADV-01, https://github.com/solana-labs/security-audits/blob/master/spl/OtterSecStakePoolAudit-2023-01-20.pdf).
- **False positives**: queue-then-execute with an on-chain minimum delay, cancellable, with events that are monitored; approvals that carry an expiry checked at execution.
- **How to confirm**: for every privileged instruction, can approval and effect land in one transaction? Is a delay read from state, and can that delay itself be changed instantly?
- **Fix**:
  ```rust
  // queue: pending = { ix_hash, eta: now + cfg.delay } ; execute:
  require!(now >= pending.eta && now <= pending.eta + GRACE, Err::Timelock);
  require!(cfg.delay >= MIN_DELAY_SECS, Err::DelayTooShort); // floor is a constant, not config
  ```
  Keep delay/threshold changes in their own proposal. Optional defence in depth: reject admin instructions in a transaction whose first instruction is `AdvanceNonceAccount` (instructions sysvar, SOL-28); this only covers the transaction that carries the admin instruction, not approvals signed earlier in a multisig program, and was not checked against transaction v1 nonce handling.
- **Source**: Drift, 2026-04-01, about $280M: two durable-nonce pre-signed Squads 2-of-5 approvals with zero timelock executed `UpdateAdmin`, then markets were drained (BlockSec analysis; no full official post-mortem); beriktassuly/solana-audit-skill@a7f89b2 skill/references/taxonomy/durable-nonce-governance.md; sanbir/solana-auditor-skills@e501915 solana-auditor/references/attack-vectors/attack-vectors-2.md V42; sec-web3-common W3-09, W3-47

### SOL-66 Debug, test or feature-gated instructions in the deployed build; admin fees without a hard cap · default P1 (P3 when the deployed or verifiable build has the checks)
- **What to look for**: handlers or branches behind `#[cfg(feature = "...")]` (`test`, `devnet`, `localnet`, `no-checks`, `skip-oracle`) or `cfg(not(feature = "mainnet"))` that skip signer/oracle/time checks, set prices or clocks, mint, or airdrop; a `default = [...]` feature list in the program's `Cargo.toml`, or a deploy script / CI job / `Anchor.toml` that builds with those features; admin keys or program IDs chosen per feature; `debug_*` / `force_*` / `set_*_for_test` instructions in the program module. Separately: admin-settable fee, spread, penalty or bps parameters with no compile-time ceiling (only `<= 10_000`, i.e. up to 100%), applied to positions already open (W3-27, W3-46).
- **False positives**: the feature only toggles logging or cluster constants that are validated elsewhere; checks compiled only under a release feature (`production`, `mainnet`) when the verifiable build or the release command enables it: confirm on the artifact (the admin key or check present in the verifiable `.so`), then rate the gap in other builds P3 `[SEV-item-variant]` `[SEV-no-impact]` and recommend a `compile_error!` guard; fee caps are constants in program code and rate changes are delayed (SOL-65).
- **How to confirm**: `grep -rn 'cfg(feature\|cfg(not(feature' programs/`; build with the exact release command and diff the instruction list against the IDL and the on-chain binary (`solana program dump` + verifiable build, SOL-47).
- **Fix**: keep test-only state setup in the test harness (LiteSVM/Mollusk account injection), not in the program; `#[cfg(all(feature = "test", feature = "mainnet"))] compile_error!("test build for mainnet");`; `const MAX_FEE_BPS: u16 = 500; require!(fee_bps <= MAX_FEE_BPS, Err::FeeTooHigh);`
- **Source**: solanabr/auditor-skill@8ecccb4 checklists/07-program-opsec-governance.md §7.2, §7.11 (ideas only); sec-web3-common W3-27, W3-46; compiled for this pack

### SOL-67 Upgrade migration lifecycle: version marker, idempotent and resumable migration, half-migrated state blocks exits · default P1 (W3-10/W3-93)
- **What to look for**: after a layout or logic change (SOL-22): no per-account version field, so handlers cannot tell migrated from unmigrated accounts and read old bytes as new fields; a migration that is not idempotent (running it twice re-applies a scale factor or re-credits); a migration that is not resumable (one transaction must touch every account and exceeds CU/account limits, SOL-45); a global "migrating" status that blocks withdraw, repay, liquidation or fee cranks until every account is done; accumulators not settled before the switch (W3-104); a permissionless migration whose caller picks destination accounts or new values; old instruction paths that still accept v1 accounts (W3-93).
- **False positives**: lazy per-account migration on first touch behind a version check, with every exit path accepting both versions.
- **How to confirm**: create v1 accounts, upgrade, then run every instruction (especially withdraw/close/crank) on unmigrated, migrated and half-migrated sets; run the migration twice; interrupt a batched migration midway.
- **Fix**: `match acc.version { 1 => migrate_v1_to_v2(acc)?, 2 => {}, _ => return err!(Err::BadVersion) }` then `acc.version = 2`; store a batch cursor on-chain; never gate exits on global migration completion; validate every destination in permissionless migrations. Anchor 1.x `Migration<'info, From, To>` handles one account's type change only, not the rollout.
- **Source**: otter-sec/anchor@c414468 CHANGELOG.md (`Migration` type); bench solana-3 3.1.10, 3.2.5, 3.2.8; sec-web3-common W3-10, W3-93

### SOL-77 Close and re-create: child accounts outlive the parent incarnation · default P1 (P0 when a stale child moves value or executes against the new incarnation's positions)
- **What to look for**: a closable parent (user/margin account, attestation, position, vault) whose address can come back: a keypair account the user re-inits at the same key, or a PDA from deterministic seeds or a user-chosen nonce. List every account linked to it: PDAs seeded by its key, ATAs or token accounts it owns, records that store its key (orders, liquidation/claim records, tickets), and records that store an index or tag into it. Then check both directions. (a) Close: the parent close path closes those children, or refuses while any exists (a `linked_record == Pubkey::default()` / open-count check). (b) Re-create: the create path must not require a child to be absent (`init` on the child's seeds, a "must be a fresh system account" check), or the re-created parent can never re-enter that flow; and it must not accept a surviving child as its own, because `has_one = parent` and seeds still match the new incarnation, while tags, indexes and counters restart from zero and point the old child at new positions.
- **Also check**: parameters fixed at initialization (a price or reserve snapshot, a rate, a fee, a recipient) are not fixed if the account can be closed and re-initialized at the same address: pending users' transactions then execute against the new values. Such flows need the user's own bounds in the instruction (min-out, max price, expected parameter version).
- **How to confirm**: in LiteSVM/Mollusk: create parent, create each child, close parent, re-create parent at the same address, then run every flow that creates or uses the child (re-link, liquidation/deleverage start, order execution, tokenize). Look for an `AccountAlreadyInUse`/custom "not a system account" failure on a path that protects others (liquidation), and for a stale child that passes its constraints against the new parent.
- **False positives**: the parent cannot be re-created at the same address (PDA seeds include a monotonically increasing id that is never reused); children carry a generation or creation-slot field that every use compares against the parent's; the create path takes a reuse branch that validates and re-binds the existing child (SOL-15).
- **Fix**: block closing the parent while children exist, or close them in the same instruction; store `generation: u64` (or the creation slot) in the parent and copy it into each child, and `require!(child.generation == parent.generation)` on every use; bind child records to stable identities (bank/mint keys, group), not reusable `u16` tags; make child creation idempotent instead of "must not exist". Tag allocators must skip tags still referenced by open children.
- **Source**: marginfi v2 Ackee audit 2026-06 H1, M15 https://github.com/mrgnlabs/marginfi-v2/blob/main/audits/June_03_2026_ackee_fullAudit.pdf; Solana Attestation Service OtterSec OS-SAS-ADV-00 https://osec.io/reports/20684d4e-4146-8000-9bc8-e82d683084e4; related SOL-15, SOL-18; bench solana-12 (0.2.3 validation)
