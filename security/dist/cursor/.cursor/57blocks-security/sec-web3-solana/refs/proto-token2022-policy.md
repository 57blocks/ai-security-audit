# sec-web3-solana protocol page: Token-2022 acceptance policy

Part of [sec-web3-solana](../SKILL.md). Chain-agnostic token quirks (fee-on-transfer, rebasing, pausable and blacklisting tokens, balance-based accounting) live in [sec-web3-common items-dos-external](../../sec-web3-common/refs/items-dos-external.md) (W3-56..W3-59) and W3-23. This page is for any program that accepts mints it did not create (AMM, lending, vault, escrow, launchpad, bridge): it turns the Token-2022 extension list into a policy the auditor can check line by line. Extension names follow token-2022@58ac991 `interface/src/extension/mod.rs`.

## Classify the variant first
- **Classic Token only**: `Program<Token>` or an owner check against `spl_token::ID`. Token-2022 mints are rejected by construction; confirm no path uses `Interface` or `remaining_accounts` to let one in (SOL-35).
- **Allowlist of mints**: governance adds mints one by one. The policy below still applies at listing time and again whenever a mint authority could add or change an extension.
- **Allowlist of extensions**: arbitrary mints accepted if every extension type is in an allowed set. This is the case the matrix is written for.
- **Anything goes**: `InterfaceAccount<Mint>` with no extension check. Treat every row below as live.

## Key invariants
1. The extension set is read from the mint **every time it matters** (deposit, withdraw, liquidation), not cached at listing; a mint closed and recreated at the same address can come back with different extensions (SOL-51).
2. Credited amount is the vault balance delta after the transfer, never the requested amount (SOL-36, W3-56).
3. Every exit path (withdraw, liquidate, settle, close, migrate) still works or fails safely for each extension the program accepts (W3-41, W3-49).
4. Token accounts are created with the size the mint's extensions require, not 165 bytes (SOL-55).
5. Raw `amount` is the unit of account; UI amounts from interest-bearing or scaled mints are never used in value math.

## Extension matrix
Columns: what to do if the program accepts arbitrary mints; the residual risk if it does support the extension.

| Extension | Typical policy | Residual risk if supported | IDs |
|---|---|---|---|
| TransferFeeConfig | Support with delta accounting | Fee authority can raise the fee (takes effect after a delay of epochs); withheld fees block closing the vault account; `calculate_inverse_fee` is not an exact inverse, so exact-out quotes can be short | SOL-36, SOL-52, W3-56, W3-63 |
| TransferHook | Reject, or allowlist hook program ids | Hook authority can change the program; hook can revert every transfer (exit DoS) or need extra accounts the CPI does not pass; balance-delta payments can be re-credited by the hook | SOL-37, SOL-75, W3-41 |
| PermanentDelegate | Reject for pooled custody | Delegate can transfer or burn the vault's tokens at any time; solvency is no longer under the program's control | SOL-38, W3-46 |
| MintCloseAuthority | Reject, or re-read extensions each time | Mint closed at supply 0 and recreated with other decimals or extensions at the same address | SOL-51, SOL-38 |
| DefaultAccountState (Frozen) | Reject, or support with documented thaw path | Program-created vault accounts start frozen; a gate program or freeze authority decides who can thaw | SOL-56, SOL-39 |
| Freeze authority (not an extension) | Record per mint | Issuer can freeze the vault; deposits keep counting frozen balance | SOL-39, W3-59 |
| Pausable | Reject for anything with liquidations | Pause authority blocks transfer, mint and burn for every holder at once | SOL-38, W3-49, W3-59 |
| PermissionedBurn | Reject if the program burns user-supplied tokens | Standard `Burn` fails; burning needs an extra authority signature | SOL-38 |
| NonTransferable | Reject | Tokens can enter only by mint; withdrawals fail | SOL-38 |
| ConfidentialTransferMint / ConfidentialMintBurn | Reject, or support only the non-confidential balance | Balances can sit in encrypted pending or available state that `amount` does not show; non-zero confidential balance blocks close; depends on the ZK ElGamal proof program being enabled | SOL-57, SOL-52 |
| ConfidentialTransferFeeConfig | Same as confidential transfer | Withheld fees are encrypted | SOL-57, SOL-36 |
| InterestBearingConfig | Support with raw-amount math | UI amount grows without supply changing; using it for value double-counts | SOL-38, W3-57 |
| ScaledUiAmount | Support with raw-amount math | Authority can change the multiplier (with an effective time); UI amount and oracle price may disagree in unit | SOL-38, W3-14, W3-57 |
| MetadataPointer / TokenMetadata | Do not trust for pricing or auth | Pointer can name another account; metadata authority can change name, symbol, URI | SOL-54 |
| GroupPointer / GroupMemberPointer / TokenGroup(Member) | Two-way check only | Member pointer without the group's acknowledgement proves nothing | SOL-54 |
| MemoTransfer (account extension) | Support on user accounts | Push payouts to an account that requires memos revert unless the CPI adds a memo instruction first | SOL-53, W3-39 |
| CpiGuard (account extension) | Support | Owner-signed transfer, burn and approve from inside a CPI are blocked; delegate-signed transfers still pass; in a CPI, close to a non-owner destination is blocked | SOL-38, SOL-52 |
| ImmutableOwner (account extension) | Prefer | Without it a vault account's owner can be reassigned | SOL-34 |
| Token ACL / gate programs over default-frozen mints | Reject unless explicitly integrated | A third-party gate can refuse to thaw the program's accounts | SOL-56 |

## Main attack patterns
1. **Extension check only at listing**: extensions validated when the pool or market is created, then never again; a mint-close-and-recreate or a mutable authority changes behaviour later (SOL-51).
2. **Check on the wrong object**: extensions read from the user's token account instead of the mint, or only the mint's type list read while account-level extensions (MemoTransfer, CpiGuard) break the payout (SOL-53, SOL-38).
3. **Exit DoS**: a hook, pause, freeze, permissioned burn or memo requirement makes withdraw or liquidation revert while deposits continue (W3-41, W3-49).
4. **Close blocked**: withheld fees, confidential balances or a donated dust balance stop the program from closing a vault or escrow account, which blocks settlement or migration (SOL-52, W3-40).
5. **Fixed account size**: 165-byte allocations or fixed rent for accounts of mints with extensions fail at creation (SOL-55).
6. **Mixed programs**: one instruction handles Token and Token-2022 mints with a single `token_program` account (SOL-35).

## Per-instruction worksheet
| Instruction | Check |
|---|---|
| `create_market` / `list_mint` | Mint owner is one of the two token programs; extension types against an allowlist; freeze, mint-close, permanent-delegate, pause and hook authorities recorded. |
| `deposit` | Extensions re-read or mint immutable; `transfer_checked` via `token_interface`; credited = reloaded delta; extra accounts for hooks passed. |
| `withdraw` / `liquidate` | Works under every accepted extension: hook, memo on destination, CPI guard on source, pause. Payout falls back to claimable balance if the push fails. |
| `close_vault` / `migrate` | Harvests withheld fees first; handles confidential and dust balances; destination allowed under CPI guard. |

## What to audit first
1. Where the extension allowlist is enforced and whether every entry path uses it (W3-86).
2. Every outbound transfer and burn under the accepted extensions.
3. Every token account the program creates: size, rent, initial state.
4. Any value derived from metadata, group pointers or UI amounts.

## Sources
- token-2022@58ac991 `interface/src/extension/mod.rs` (extension list), `program/src/processor.rs` (pausable blocks transfer, mint and burn; permissioned burn rejects the standard `Burn`; close conditions), `program/src/extension/cpi_guard/processor.rs`.
- SPL Token-2022 extension guide: https://spl.solana.com/token-2022/extensions
