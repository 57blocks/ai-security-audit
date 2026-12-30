# sec-web3-solana items: SPL Token and Token-2022

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOL-33 Token account mint / authority / token program not validated · default P0
- **What to look for**: `Account<'info, TokenAccount>` only checks that the owner is the token program and that it deserializes; it **does not check mint or authority**; a user can pass a token account of a fake mint and deposit "USDC"; the vault is not bound to the pool PDA; `InterfaceAccount<Mint>` does not match `token_program`.
- **Also check**: non-canonical token accounts. Where the design assumes the canonical ATA (one account per (owner, mint): payouts, refunds, "has this user claimed", per-owner limits), the program accepts any token account with the right mint and owner. A user can then hold several accounts and bypass per-account bookkeeping, and refunds or payouts recorded against a stale secondary account (later closed, frozen or re-owned) go astray. Require `associated_token::mint/authority/token_program` (address derivation), not only `token::mint/authority`, wherever "the user's account" must be unique. Positions authorized by holding an NFT (CLMM position NFT, receipt NFT) must require `mint == position.nft_mint`, `owner == signer` and `amount == 1`: anyone can create an empty token account for the mint (Raydium CLMM OtterSec OS-RAY-ADV-01, https://raw.githubusercontent.com/raydium-io/raydium-docs/HEAD/audit/OtterSec%20Q3%202022/Raydium%20concentrated%20liquidity%20(CLMM)%20program.pdf).
- **Also check**: holder checks in hand-written helpers (`check_owner_or_delegate`, "is this signer the holder of the tokenized record or NFT") that verify the token account's owner and program but not `token_account.mint == expected_mint`; the owner of any token account of any mint then passes as the holder of every asset that helper guards.
- **How to confirm**: call deposit with a token account of another mint (minted by the attacker); repeat a per-user action with a second, non-ATA token account of the same owner and mint.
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
- **What to look for**: using `transfer` (instead of `transfer_checked`) for a Token-2022 mint - plain `Transfer` on an account with a transfer hook, transfer fee or pausable extension fails with `MintRequiredForTransfer`, so the path is bricked for those mints; native code parsing Token-2022 accounts with `spl_token::state::Account::unpack` (fails when length > 165); `Interface<TokenInterface>` accepts both programs but the amount/extension logic is written only for classic Token; `mint.owner` not compared with the passed-in token program.
- **How to confirm**: run the deposit/withdraw path with a Token-2022 mint that has extensions.
- **False positives**: `Program<'info, Token>` explicitly supports only classic Token.
- **Fix**: `token_interface::transfer_checked(ctx, amount, mint.decimals)`; native code uses `StateWithExtensions::<Account>::unpack`; `mint::token_program = token_program`.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (`*::token_program`); SPL Token-2022 documentation

### SOL-36 Token-2022 transfer fee accounted at the requested amount · default P1 (W3-56)
- **What to look for**: with the TransferFee extension, received = requested - fee; the fee is set by the mint's fee authority and can change in later epochs; the protocol accounts by `amount` -> insolvent.
- **Also check**: "gross up so the recipient nets X" logic. `calculate_inverse_fee` (and `calculate_inverse_epoch_fee`) is not an exact inverse of `calculate_fee`: rounding and the `maximum_fee` cap mean `calculate_fee(x) >= calculate_inverse_fee(x - calculate_fee(x))`, with equality not guaranteed, so a protocol that sends `net + inverse_fee` can deliver one unit short or charge the wrong fee. The fee also uses the epoch-specific config (`newer_transfer_fee` from its epoch on).
- **Fee applied on the path actually taken**: the fee adjustment must follow what happened, not which optional accounts were passed. A deposit that subtracts `calculate_epoch_fee` whenever the mint account is present also does so when the tokens were minted (`mint_to` charges no transfer fee) rather than transferred, so the record is credited less than it received.
- **How to confirm**: deposit with a 1% fee mint and then withdraw everything; for gross-up paths, fuzz `net` around rounding boundaries and the `maximum_fee` cap and compare the received amount with `net`.
- **False positives**: rejects mints with TransferFee, or accounts by the vault balance delta.
- **Fix**: after `vault.reload()?`, credit the balance delta; or read `TransferFeeConfig` and compute `calculate_epoch_fee` for the current epoch. To deliver an exact net amount, compute the gross with `calculate_pre_fee_amount`, derive the fee with `calculate_fee` on that gross, and send `transfer_checked_with_fee` with that expected fee (it fails with `FeeMismatch` if the mint's fee differs).
- **Source**: solana-program/token-2022@58ac991 interface/src/extension/transfer_fee/mod.rs (`calculate_pre_fee_amount`, `calculate_inverse_fee`), program/src/processor.rs (`FeeMismatch`); sec-web3-common W3-56; Accretion 2025-05 Realms A25REA1 H-1

### SOL-37 Token-2022 Transfer Hook · default P1
- **What to look for**: (a) the protocol accepts mints with a hook: the hook program is controlled by the mint's hook authority and is upgradeable, and can make transfers fail at any time (freezing withdrawals/liquidations) or require extra accounts; the protocol's CPI does not include the accounts in `ExtraAccountMetaList`, so it always fails. (b) When **writing a hook program**: `Execute` does not verify that the call comes from a token program transfer (check the source token account's `TransferHookAccount.transferring == true`), so anyone can call the hook directly and tamper with its state; accounts in the hook are downgraded to read-only, so attempted writes fail.
- **How to confirm**: (a) deploy a hook that always fails; (b) call the hook's Execute directly.
- **False positives**: the mint allowlist does not include the hook extension.
- **Fix**: on the protocol side, allowlist hook program IDs or reject them; use the extra-account resolution helpers from `spl_transfer_hook_interface` for CPIs; on the hook side, assert the `transferring` flag and that the mint matches.
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (extensions::transfer_hook); SPL Transfer Hook Interface documentation

### SOL-38 Dangerous Token-2022 extensions not rejected (permanent delegate, close authority, freezing, confidential transfer, etc.) · default P1
- **What to look for**: the protocol (pool, lending, escrow) accepts any Token-2022 mint: **PermanentDelegate** can move/burn tokens from the protocol vault at any time; **MintCloseAuthority** can close the mint when supply is 0 and re-create it with different decimals/extensions, invalidating cached precision; **DefaultAccountState=Frozen**, freeze authority, **Pausable** can freeze the vault; with **ConfidentialTransfer** balances sit in encrypted pending state and `amount` does not reflect them; **InterestBearing / ScaledUiAmount** UI amount != raw amount; **NonTransferable** makes withdrawals fail; **CpiGuard** (an account extension the user can switch on at any time) breaks any flow that relies on the user's **owner signature being forwarded through a CPI** (next bullet).
- **Also check**: CpiGuard semantics. While enabled, these fail when the token instruction is invoked via CPI: owner-signed `Transfer`/`TransferChecked`/`Burn` (and owner-signed confidential transfer or confidential burn), any `Approve`, setting a new close authority, `CloseAccount` whose destination is not the owner, `WithdrawExcessLamports` on the account, and `UnwrapLamports` (even delegate-signed); changing the account owner is blocked even outside a CPI; enabling or disabling the guard via CPI is itself rejected. **Delegate-signed** transfers and burns are allowed, so the CPI-safe pattern is: the user approves the program's PDA in a top-level instruction, then the program moves funds as delegate. Anchor 1.2 deprecated `anchor_spl` `cpi_guard_enable/disable` because toggling via CPI cannot work. Programs that close user token accounts to a rent collector or forward owner signatures in CPIs will revert for guarded users (SOL-52).
- **How to confirm**: list the mint's extensions with `get_extension_types()` and reason through each one's impact on conservation of funds and availability; for CpiGuard, enable it on a test user account and run every path that touches that account via CPI.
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
- **Source**: solana-foundation/anchor@d5b56d8d references/account-constraints.mdx (Token Extensions Constraints), release-notes/2-0-0-rc-2.mdx; solana-program/token-2022@58ac991 program/src/processor.rs, program/src/extension/cpi_guard/processor.rs (CPI Guard checks); anchor@c414468 CHANGELOG.md (1.2.0 deprecates `cpi_guard_enable/disable`); SPL Token-2022 extension documentation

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

### SOL-51 Mint closed and recreated at the same address; extensions checked once and cached · default P1
- **What to look for**: the protocol validates a mint once (extension allowlist, decimals, authorities, "no hook / no permanent delegate") at listing or pool creation, stores the result or `decimals` in its own state, and never re-reads the mint. With **MintCloseAuthority**, a mint whose supply is 0 can be closed and a new mint created at the same address (a keypair the issuer still holds) with different decimals, authorities or extensions (hook, permanent delegate, fees, default-frozen). Old token accounts of the mint survive with their old extension set (inferred from source, not documented).
- **Also check**: listings created while supply is temporarily 0 (new launches, fully redeemed receipts); allowlists keyed by mint address only; cached `decimals` used in price or share math (W3-20).
- **How to confirm**: create a mint with a close authority, list it, burn to supply 0, close it, recreate it at the same address with a permanent delegate or different decimals, then run deposit/withdraw/price paths.
- **False positives**: the mint has no `MintCloseAuthority` extension (it cannot be added after initialization), or every instruction re-reads the mint and re-checks extensions and `mint.decimals`.
- **Fix**: reject mints that carry `MintCloseAuthority` (or whose close authority is not governed), or re-validate extensions and decimals from the live mint account on every value path instead of trusting a cached flag; prefer `transfer_checked` with the live decimals.
- **Source**: solana-program/token-2022@58ac991 program/src/processor.rs (`process_close_account`, mint branch: `MintHasSupply`), interface/src/extension/mint_close_authority.rs; SOL-38

### SOL-52 Token-2022 account close blocked (withheld fees, confidential balances, CPI Guard destination) or by a donated dust balance · default P2 (P1 when it blocks withdraw/settle/migration)
- **What to look for**: a withdraw, settle, migrate or cleanup path that must close a token account (vault, escrow, user account) as part of its success. Closing a Token-2022 account requires amount 0 (non-native), **withheld transfer fees 0** (`TransferFeeAmount`; every incoming fee-bearing transfer adds to it, and only `HarvestWithheldTokensToMint` / the withdraw-withheld authority clears it), confidential pending and available balances all zero, and, when the account's **CPI Guard** is on and the close happens in a CPI, a destination equal to the owner. Anyone can also transfer 1 unit into the account so `amount != 0` and the close fails (W3-40).
- **How to confirm**: before the protocol's close, send a fee-bearing transfer or 1 unit of dust into the account (or enable CPI Guard as the user), then run the path.
- **False positives**: the close is best-effort and its failure does not revert the value path; the program sweeps any residual balance and harvests withheld fees before closing.
- **Fix**: do not make exits depend on closing; if a close is needed, first sweep the full balance (`amount` as read now, not as booked), permissionlessly harvest withheld fees to the mint, and close to the owner when closing user accounts via CPI; tolerate a failed close and leave the account for later cleanup.
- **Source**: solana-program/token-2022@58ac991 program/src/processor.rs (`process_close_account`), interface/src/extension/transfer_fee/mod.rs and confidential_transfer/mod.rs (`closable`); SOL-38; sec-web3-common W3-39, W3-40

### SOL-53 Required-memo (MemoTransfer) destinations make push payouts revert · default P2
- **What to look for**: the protocol pushes tokens to user-supplied token accounts (rewards, refunds, liquidation proceeds, batch distributions). A destination with the **MemoTransfer** extension and incoming memos required rejects any transfer whose immediately preceding sibling instruction (same invocation level) is not a Memo program instruction. A program-issued CPI transfer therefore fails unless the program first CPIs the Memo program itself; any user can enable this on their own account and make their payout (or a whole batch) revert. Confidential transfers into such accounts are subject to the same check.
- **How to confirm**: enable required memos on a recipient account and run the payout; in a batch, put that recipient first.
- **False positives**: payouts go only to program-created vaults/ATAs without that extension, or the program already issues a Memo CPI immediately before each transfer.
- **Fix**: pull-based claims (W3-39); or, when pushing, CPI the Memo program right before each transfer CPI; never let one recipient's failure revert others' payouts.
- **Source**: solana-program/token-2022@58ac991 program/src/extension/memo_transfer/mod.rs (`check_previous_sibling_instruction_is_memo`), program/src/processor.rs (`memo_required`); sec-web3-common W3-39

### SOL-54 Metadata / group pointer trusted without a two-way check · default P2 (P1 when name/symbol/URI/group gates listing, pricing or authorization)
- **What to look for**: the program reads a mint's **MetadataPointer**, **GroupPointer** or **GroupMemberPointer** and trusts the account it points to (name, symbol, URI, collection/group). The pointer is set by the mint's pointer authority and can name any address, including another token's metadata or a well-known collection's group account, or an account owned by an arbitrary program. Checks such as "symbol == USDC", "member of collection X" or "verified by group" pass for a counterfeit mint.
- **Also check**: the pointer authority or metadata `update_authority` is still active, so fields change after listing; metadata stored in an external program whose account owner is not checked.
- **How to confirm**: create a mint whose pointer targets the real token's metadata or group account (or a look-alike account you own), then run the gated path.
- **False positives**: identity is decided only by mint address allowlists; metadata is display-only.
- **Fix**: check both directions: the pointer names the account **and** that account records this mint (`TokenMetadata.mint`, `TokenGroupMember.mint` plus `TokenGroupMember.group`), the account is owned by the expected program (the mint itself for in-mint metadata), and the group's `update_authority` is the expected one; never authorize on name/symbol/URI.
- **Source**: solana-program/token-2022@58ac991 interface/src/extension/metadata_pointer/mod.rs, group_pointer/mod.rs, group_member_pointer/mod.rs, program/src/extension/token_group/processor.rs

### SOL-55 Token-account size or rent hard-coded (165 bytes / fixed lamports) despite extensions · default P2
- **What to look for**: code that creates, checks or parses token accounts assuming the classic layout: `space = 165`, `data_len() == 165`, a fixed rent-exempt lamport amount, `spl_token::state::Account::unpack` on Token-2022 data, or offsets past byte 165. Token-2022 accounts carry account-side extensions required by the mint (`TransferFeeAmount`, `TransferHookAccount`, `NonTransferableAccount`, `PausableAccount`, `ImmutableOwner` on ATAs, etc.), and owners can grow their account later with `Reallocate` (MemoTransfer, CpiGuard). Mints with extensions are larger too.
- **How to confirm**: create the account for a mint with fees plus a hook, or reallocate a user account, and run the create/validate/parse path.
- **False positives**: `Program<'info, Token>` only (classic SPL Token).
- **Fix**: size with `ExtensionType::try_calculate_account_len::<Account>(&mint_required_extensions)` (or let the ATA program / Anchor `token::` init compute it), rent with `Rent::minimum_balance(len)`, and parse with `StateWithExtensions::<Account>::unpack`; never compare length to 165.
- **Source**: solana-program/token-2022@58ac991 interface/src/extension/account_len.rs, program/src/extension/reallocate.rs; SOL-35

### SOL-56 Permissioned mints and gate programs (Token ACL / default-frozen + thaw gates) · default P2 (P1 for protocols holding such tokens)
- **What to look for**: (a) **Integrators**: the mint uses `DefaultAccountState = Frozen` with its freeze authority delegated to an allow/block-list program (e.g. sRFC-37 Token ACL, which calls an issuer-chosen gate program on permissionless thaw/freeze). Every new vault, escrow or swap-output account starts frozen, so pool creation, payouts and liquidations revert unless something thaws it; whoever controls the gate (list admin, gate upgrade key, gate swap) holds freeze power over the protocol's vaults. (b) **Gate programs**: the thaw/freeze decision trusts the owner pubkey passed in instead of re-reading owner and mint from the token account; list-entry accounts are not checked as canonical PDAs; `can_freeze` is not the exact inverse of `can_thaw`, so anyone can freeze any holder; side effects run without checking that the call came from the ACL program.
- **How to confirm**: (a) create a fresh vault for the mint and run deposit/payout; check who can change the gate or list; (b) call the gate with an allowlisted owner pubkey for an attacker-owned account, and call permissionless freeze on an allowlisted holder.
- **False positives**: the mint is not default-frozen and has no freeze authority.
- **Fix**: treat such mints as freezable by the gate's controller (SOL-38, SOL-39); thaw idempotently before first use and surface a clean error; in gates, derive owner/mint from token-account data, verify PDAs and the caller context, and make freeze/thaw predicates exact inverses.
- **Source**: solana-foundation/solana-dev-skill@c9da262 skills/solana-dev/references/mosaic.md (Token ACL); solana-program/token-2022@58ac991 program/src/extension/default_account_state; sec-web3-common W3-59

### SOL-57 Confidential-transfer dependency: pending-credit counter fill, proof program disabled · default P2
- **What to look for**: a protocol whose deposits, payouts or settlement rely on confidential transfers. Each confidential credit increments the destination's `pending_balance_credit_counter`; once it reaches `maximum_pending_balance_credit_counter` (chosen by the owner at configuration; 65,536 on the ElGamal-registry path), further confidential credits revert until the owner runs `ApplyPendingBalance`, so anyone can fill a vault's counter with tiny transfers. Destinations can also disable confidential or non-confidential credits. Confidential flows depend on the ZK ElGamal proof program, which has been disabled on mainnet since 2025-06-19 after two Fiat-Shamir soundness bugs, so any path requiring it currently cannot complete; and `amount` does not include confidential balances (SOL-38).
- **How to confirm**: send many minimal confidential deposits to the protocol vault until `MaximumPendingBalanceCreditCounterExceeded`; check which value paths need a proof instruction.
- **False positives**: the protocol never accepts or sends confidential balances and rejects the `ConfidentialTransferMint` extension or keeps it unused.
- **Fix**: keep exits on non-confidential paths; apply pending balances from a crank before they fill; never make withdraw/settle depend on the proof program or on a third party's account configuration.
- **Source**: solana-program/token-2022@58ac991 interface/src/extension/confidential_transfer/mod.rs (`valid_as_destination`, `DEFAULT_MAXIMUM_PENDING_BALANCE_CREDIT_COUNTER`), program/src/extension/confidential_transfer/processor.rs; ZK ElGamal proof program security notices (2025-04, 2025-06); sec-web3-common W3-41
