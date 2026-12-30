# sec-web3-solana items: PDAs and signer seeds

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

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
- **Also check**: the same PDA or account list built in two places: an SDK instruction builder and the processor, two programs of one protocol (settings program and main program), or two instructions of one flow (commit and verify). Compare seeds, account order and the set of optional accounts each side assumes, element by element. A different seed list derives a different address that the other side rejects or misreads; a builder that orders metas differently from the processor makes it read the wrong authority or rent receiver; an instruction that indexes every optional verifier while its sibling passes only the committed ones panics (Token-2022 OtterSec 2023-11 OS-SPL-ADV-00, https://github.com/solana-labs/security-audits/blob/master/spl/OtterSecToken2022Audit-2023-11-03.pdf; LayerZero V2 Solana endpoint Zellic 3.3, https://raw.githubusercontent.com/Zellic/publications/master/LayerZero%20Solana%20Endpoint%20-%20Zellic%20Audit%20Report.pdf; deBridge Solana Ackee M3, https://github.com/Ackee-Blockchain/public-audit-reports/blob/master/2021/ackee-blockchain-debridge-report.pdf).
- **How to confirm**: list every PDA signing point and compare the signer seeds array element by element with the account's `init` constraint / derivation call (element count, order, whether the bump is the stored canonical bump); with LiteSVM, deposit first and then run the outflow path, and see whether the CPI fails with `PrivilegeEscalation` / missing signature. For helpers (e.g. `fn seeds(&self) -> [&[u8]; N]`), check whether call sites append the bump separately.
- **False positives**: call sites explicitly append `&[self.bump]` after `seeds()`; the PDA is only read and never signs.
- **Fix**:
  ```rust
  let seeds: &[&[u8]] = &[REBATE_SEED, owner.as_ref(), &[rebate.bump]]; // bump = ctx.bumps.rebate saved at initialization
  token::transfer(CpiContext::new_with_signer(prog, accts, &[seeds]), amount)?;
  ```
  Generate signer seeds and `init` seeds from the same constant / function, to avoid writing them by hand in two places.
- **Source**: bench solana-2 H-1 (rebate_manager.rs `seeds()` lacks the bump, used by `invoke_signed` in util/token.rs -> deposited funds frozen); Solana runtime `invoke_signed` semantics
