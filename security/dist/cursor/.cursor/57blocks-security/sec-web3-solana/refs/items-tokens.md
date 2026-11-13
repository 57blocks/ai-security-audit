# sec-web3-solana items: SPL Token and Token-2022

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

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
