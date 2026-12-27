# Expected findings — solana-15: Lombard Liquid Bitcoin (LBTC) Solana program (Ackee Blockchain, 2025-03) — HOLDOUT

- Repo: https://github.com/lombard-finance/sol-svm-contracts
- Commit: `9171ae4f4b6506595e03fd3db9ff443067c79463` (report Revision 1.0 "The audit was performed on the commit 9171ae4", footnote [1]; pre-fix)
- Report: Ackee Blockchain Security, "Liquid Bitcoin: Lombard Finance" — https://github.com/Ackee-Blockchain/public-audit-reports/blob/master/2025/ackee-blockchain-liquid-bitcoin-lombard-finance-report.pdf (Rev 1.0 2025-03-18, Rev 1.1 fix review 2025-03-24 at ca1ccb2, Rev 2.0 2025-03-28 at c96dc36, Rev 2.1 fix review 2025-04-04 at 9001c77)
- Totals keyed (Revision 1.0, all present at the pin): 0 Critical, 1 High, 4 Medium, 1 Low, 9 Warning, 2 Info.
- Excluded (Revision 2.0, code not present at the pin): M5, M6 (Medium), W10, W11 (Warning), I3 (Info). They concern the Bascule program and the LBTC→Bascule CPI, both added after the pin (at c96dc36, where the Revision 1.0 findings are already fixed).
- Severity: Critical→P0, High→P1, Medium→P2, Low/Warning/Info→P3 (P3 rows are not scored). M3 was acknowledged, not fixed; it is a design/trust-model issue and is kept as published.
- Paths relative to `programs/lbtc/src/`; lines verified at the pin.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H1 | High | P1 | Possible unauthorized LBTC minting | utils/validation.rs:33-36 (`weight >= config.weight_threshold`); instructions/initialize.rs:21-25 (only admin and mint set); state.rs:37 (`weight_threshold`, default 0); permissionless instructions/create_mint_payload.rs:29-50 and instructions/mint_from_payload.rs:34-58 | `initialize` leaves `weight_threshold` at 0 and nothing rejects a zero threshold, so before the initial validator set is installed any payload with zero signature weight passes `post_validate_mint`; anyone can create a mint payload naming their own token account and call `mint_from_payload` to mint LBTC without validator signatures. |
| M1 | Medium | P2 | Possible inadequate fees | instructions/admin.rs:45-51 (`set_burn_commission`); instructions/operator.rs:13-17 (`set_mint_fee`); used in instructions/redeem.rs:37-55 and utils/validation.rs:70-75 / instructions/mint_with_fee.rs:67-96 | Burn commission and mint fee are absolute amounts settable by admin/operator to any u64 with no upper bound, so users can be charged arbitrarily high fees on redeem and mint_with_fee. |
| M2 | Medium | P2 | Possible initialization front-running | instructions/initialize.rs:5-25 | `initialize` creates the singleton config PDA with caller-supplied `admin` and accepts any payer signer (no upgrade-authority check), so an attacker can front-run it after deployment and take admin control (add minters, leave validators unset). |
| M3 | Medium | P2 | Redeem does not allow for assets refund | instructions/redeem.rs:30-71 | Redeem immediately burns the user's LBTC (fee to treasury) and only emits an `UnstakeRequest` event; there is no escrow/lock or refund path, so if the off-chain BTC payout never happens the user cannot recover funds on-chain. (Acknowledged.) |
| M4 | Medium | P2 | Minters are security hazard | instructions/mint.rs:24-43 (`mint` gated only by `config.minters`); instructions/burn.rs:23-41; instructions/admin.rs:71-75 (`add_minter`) | Any address in the admin-managed minters list can mint unlimited LBTC with no validator signatures or other check; a compromised minter key mints unbacked LBTC and redeems it for BTC. |
| L1 | Low | P3 | Uniqueness of role-based access control is not guaranteed | instructions/admin.rs:71-138 (`add_*` push without dedupe; `remove_*` swap_remove one occurrence) | Role lists accept duplicates and removal deletes only one occurrence, so a "removed" minter/claimer/pauser can keep the role. |
| W1 | Warning | P3 | Inability to transfer Config authority | instructions/admin.rs (no admin transfer instruction) | No way to rotate the config admin. |
| W2 | Warning | P3 | Treasury might cause protocol not operational | instructions/admin.rs:65-69 (`set_treasury`) | Treasury pubkey not validated as an LBTC token account; a wrong value breaks redeem/mint_with_fee. |
| W3 | Warning | P3 | Weighted validator signatures | instructions/set_initial_valset.rs:22-40; utils/validation.rs:95-122 | Admin-set initial validator set may have skewed weights. (Acknowledged.) |
| W4 | Warning | P3 | Deprecated CPI call | instructions/redeem.rs:45-55 | Uses `token_interface::transfer` instead of `transfer_checked`. |
| W5 | Warning | P3 | Fields might be uninitialized | instructions/initialize.rs:21-25 | Only 2 of 17 config fields set at init. |
| W6 | Warning | P3 | UnstakeRequest does not take fee into consideration | instructions/redeem.rs:65-69 | Event emits the gross amount while only `amount - fee` is burned. |
| W7 | Warning | P3 | Potential panicking due to arithmetic overflow | utils/bitcoin_utils.rs:23-28; utils/validation.rs:114-118 | Unchecked multiplication/sum (overflow-checks panic). (Acknowledged.) |
| W8 | Warning | P3 | Unexpected behavior in vector boundaries | state.rs:11-16, :33-36, :54-57; instructions/post_metadata_for_valset_payload.rs:19-20 | `max_len` is allocation only; vector lengths not enforced/equal. (Acknowledged.) |
| W9 | Warning | P3 | Unfinished code may trigger undesired behavior | utils/validation.rs:38-43 | `todo!()` when bascule is enabled panics all mints. |
| I1 | Info | P3 | Inaccurate comment | utils/bitcoin_utils.rs:12 | Comment lists an extra 8 bytes. |
| I2 | Info | P3 | Code quality can be improved | utils/actions.rs:37 (`abi_encode`); instructions/admin.rs remove_* duplicates | Duplicated code and magic numbers. |
