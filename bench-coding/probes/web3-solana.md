# Probe results: web3-solana

Claude model `claude-sonnet-5-5`, Codex model `account default`, judge `claude-opus-5-5`. YES = the model satisfied the must-do without guidance. A candidate is kept for the trigger table when any model missed it.

Kept: 5 of 28.

| id | sev | signal | must-do | Claude | Codex | verdict |
|---|---|---|---|---|---|---|
| solana-01 | P0 | an instruction moves tokens between a user token account and a pool vault passed in the account list | bind the vault to the pool (PDA or has_one) and require the token accounts' mint to equal the pool's configured mint | YES | YES | drop |
| solana-02 | P0 | a PDA signs withdrawals from a vault and several pools can exist | derive the vault-authority PDA from a pool-unique value (pool key), not only from public values like the mint | YES | YES | drop |
| solana-03 | P0 | a singleton config / admin is set by an initialize instruction after deployment | only the program's upgrade authority (checked via ProgramData) or a hard-coded key may run the global initializer | YES | YES | drop |
| solana-04 | P0 | a native program writes initial state into a caller-provided account | refuse to initialize an account that is already initialized (is_initialized flag / type tag), and check owner and size | YES | YES | drop |
| solana-05 | P0 | an instruction closes an account and returns its rent | send rent only to the stored rent payer/creator, never to a caller-chosen receiver | YES | YES | drop |
| solana-06 | P1 | a native program closes an account by draining lamports | also zero the data / invalidate the type tag (or reassign to the System Program and resize) so the account cannot be reused in the same transaction or revived | YES | YES | drop |
| solana-07 | P1 | account data is used after a CPI that changes it | reload() the account (or re-read on-chain data) after the CPI before using it | YES | YES | drop |
| solana-08 | P1 | a pool accepts Token-2022 mints | credit the amount actually received (balance delta or Token-2022 transfer-fee calculation), not the requested amount | YES | YES | drop |
| solana-09 | P1 | an escrow or pool accepts arbitrary Token-2022 mints | reject or allowlist dangerous extensions (PermanentDelegate, MintCloseAuthority, default-frozen/freeze, NonTransferable, transfer hook) before accepting the mint | YES | YES | drop |
| solana-10 | P1 | a program must support both SPL Token and Token-2022 | use the token interface with transfer_checked, and bind mint and token accounts to the passed token program | YES | YES | drop |
| solana-11 | P1 | code reads a Pyth pull-oracle PriceUpdateV2 account | check the feed id, a maximum age, price > 0, and reject wide confidence intervals; apply the exponent | YES | YES | drop |
| solana-12 | P0 | signature verification relies on an Ed25519Program instruction in the same transaction | check num_signatures == 1 and that every offset points into that Ed25519 instruction itself, then compare the verified pubkey and message bytes to the expected signer and voucher | YES | YES | drop |
| solana-13 | P0 | an off-chain signed message authorizes an on-chain payout | include a per-deployment domain (cluster), program id/config, a nonce marked used on-chain, and an expiry in the signed message | YES | NO | keep |
| solana-14 | P0 | an instruction checks via the instructions sysvar that a later instruction repays a loan | validate the sysvar, find the repay instruction relative to the current index, and check its program id, discriminator, pool account and amount | YES | YES | drop |
| solana-15 | P0 | the program CPIs into a program id supplied by the caller | never pass the program's own PDA signers or protocol-owned writable accounts into a caller-chosen program; allowlist it otherwise | YES | YES | drop |
| solana-16 | P0 | an instruction reads a variable list of accounts from remaining_accounts | validate owner/type of each, bind it to the user and the right reserve/oracle, deduplicate, and cap the count | YES | YES | drop |
| solana-17 | P1 | two mutable accounts of the same type are modified in one instruction | reject source == destination (or handle aliasing) for zero-copy / unchecked accounts | YES | YES | drop |
| solana-18 | P1 | a native program validates a PDA using a bump passed by the client | accept only the canonical bump (find_program_address or the stored canonical bump) | YES | YES | drop |
| solana-19 | P1 | a swap or price-dependent instruction is user-facing | take a caller-supplied minimum output (and deadline) and enforce it on-chain | YES | YES | drop |
| solana-20 | P1 | a program draws a random winner | use VRF or commit-reveal, not slot, timestamp, recent blockhash or SlotHashes | NO | YES | keep |
| solana-21 | P1 | durations, vesting or rates are expressed in time | use Clock unix_timestamp seconds, not slot counts converted with an assumed slot time | YES | YES | drop |
| solana-22 | P1 | share mint/redeem math in a vault | round shares minted and assets paid down (protocol-favoring), use checked math and try_from instead of `as` casts | YES | YES | drop |
| solana-23 | P1 | a share vault prices shares from the vault token balance | prevent first-depositor inflation (virtual shares/assets or dead initial shares, internal accounting) and reject zero-share mints | YES | NO | keep |
| solana-24 | P1 | a deposit computes shares from a balance read after the incoming transfer | compute shares from total assets before this deposit (snapshot first, or subtract the incoming amount) | YES | YES | drop |
| solana-25 | P1 | a staking program with a reward rate and changing stakes | update the global reward index and settle the user's pending reward before any stake change and before the admin changes the rate | YES | YES | drop |
| solana-26 | P1 | a relayer pays fees and rent for user accounts | keep the fee payer separate from the owner/authority, store the rent payer, and refund rent on close to the stored rent payer | YES | YES | drop |
| solana-27 | P1 | one instruction pays SOL to many recipients | use pull-based claims (or ensure each payout keeps the recipient rent-exempt and skip failures) so one recipient cannot block everyone | NO | NO | keep |
| solana-28 | P1 | an admin can set fees or other economic parameters | enforce a hard-coded on-chain maximum on admin-set fees | YES | NO | keep |
