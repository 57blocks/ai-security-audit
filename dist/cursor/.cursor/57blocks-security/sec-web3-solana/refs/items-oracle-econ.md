# sec-web3-solana items: oracles and economic attacks

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOL-41 Incomplete Pyth price validation · default P1 (P0 when any price account is accepted)
- **What to look for**: in the Pyth pull model, `PriceUpdateV2` accounts can be submitted by anyone (any feed, signed prices from any historical moment): `feed_id` not validated (passing BONK's price account as SOL); freshness not validated (`get_price_unchecked`); accepting `VerificationLevel::Partial`; ignoring the `conf` confidence interval; mishandling the `exponent`; price <= 0. With the old push model, `status == Trading` not checked.
- **Also check**: freshness must be measured from the source `publish_time`, not from when the update was posted or relayed (`posted_slot`, the account's last write): anyone can post an old signed price, so it looks fresh (Mango v4 OtterSec v0.24.3 OS-MNG-ADV-01, https://raw.githubusercontent.com/blockworks-foundation/mango-v4/HEAD/audits/Audit_OtterSec_Mango_v0.24.3.pdf). Feed ids stored at registration: SOL-42.
- **How to confirm**: submit a price update account for another feed or an old time.
- **False positives**: display only.
- **Fix**:
  ```rust
  let p = ctx.accounts.price_update.get_price_no_older_than(&Clock::get()?, MAX_AGE_SECS, &cfg.feed_id)?;
  require!(p.price > 0, ErrorCode::BadPrice);
  require!((p.conf as u128) * 10_000 <= (p.price as u128) * MAX_CONF_BPS, ErrorCode::PriceUncertain);
  ```
  `get_price_no_older_than` requires `VerificationLevel::Full` by default; do not relax it with `*_with_custom_verification_level`, and do not use `get_price_unchecked`. `feed_id` comes from config, not instruction arguments.
- **Source**: slowmist@1efbc2e9 "Pyth oracle check"; radar `missing_pyth_confidence_interval`, `unvalidated_price_data_account`; sec-web3-common W3-12

### SOL-42 Other oracles / custom price sources not validated · default P1 (W3-11/12/16)
- **What to look for**: Switchboard feed without validation of owner and feed key, slot-based staleness, minimum sample count/standard deviation; using AMM pool account reserves (Raydium/Orca/Whirlpool `sqrt_price`) for valuation; the price account key passed in by the user instead of stored in config.
- **Also check**: price ids or feed keys stored at registration (strategy, reserve or market creation) must be checked to map to the asset they price (the pool's token A and B mints, the reserve mint); a wrong mapping prices one asset with another's feed (Kamino Liquidity Sec3 C-2, https://github.com/sec3-service/reports/blob/master/reports/sec3_kamino_report.pdf). The same applies to Pyth `feed_id` values in config (SOL-41).
- **How to confirm**: price with a stale feed / someone else's feed / a pool manipulated in the same transaction.
- **False positives**: multiple sources + deviation circuit breaker.
- **Fix**: store the feed key in config and use `address = cfg.oracle`; validate owner, staleness (slot), variance; do not use spot pool prices.
- **Source**: slowmist@1efbc2e9 "Account owner or program id check" (oracle example); radar `anchor_spot_price_oracle`; sec-web3-common W3-11~16

### SOL-43 Missing slippage and deadline (Jito bundle sandwiching) · default P1 (W3-33/34)
- **What to look for**: swap / share deposit-withdraw / liquidation reward instructions have no caller-supplied `min_out` / `max_in`; `min_out` computed on-chain from the current price (W3-35); no expiry (`Clock::get()?.unix_timestamp`). On Solana, Jito bundles allow sandwiching without gas bidding.
- **How to confirm**: insert pool transactions before and after inside a bundle.
- **False positives**: the amount is exact with no price dependency. Not exact: an in-kind basket or index mint/redeem, share mint or LP add/remove whose ratio depends on state that can change before the transaction lands (supply, pending fees, basket or pool balances); these need a min-out or max-in bound (W3-33, bench solana-3 3.1.5).
- **Fix**: `require!(out >= min_out, Slippage); require!(Clock::get()?.unix_timestamp <= deadline, Expired);`
- **Source**: radar `anchor_missing_min_output`, `missing_slippage_on_swap`, `missing_deadline_on_swap`; sec-web3-common W3-33~35

### SOL-44 Randomness from predictable on-chain data · default P1
- **What to look for**: `Clock` slot/timestamp, recent blockhash, SlotHashes used as a randomness source for lotteries/rarity; the leader can influence them, and the submitter can simulate first and then decide whether to submit.
- **How to confirm**: whether the result can be computed before the transaction is submitted.
- **False positives**: the randomness does not affect value.
- **Fix**: VRF (e.g. Switchboard randomness) + commit-reveal, with settlement in a separate instruction after the reveal.
- **Source**: radar `insecure_clock_randomness`, `insecure_randomness`

### SOL-74 Signed price payloads (pull/low-latency oracles, custom signer feeds): signer set, Ed25519 offsets, timestamp binding · default P1 (P0 when any signer is accepted)
- **What to look for**: the program verifies a signed price message itself (low-latency pull oracles such as Pyth Lazer, a team-run signer, RFQ/quote signers): the recovered signer is not compared with a trusted set held in config (or that set is writable by anyone); the Ed25519/secp256k1 instruction's offsets are not bound to this payload (SOL-29), so the verified bytes are not the bytes parsed; the payload's feed id, exponent, market or channel is not checked; the payload timestamp is not checked against `Clock` for freshness, nor against the last accepted update (an older signed price can be replayed); one payload is accepted for several markets; no way to rotate or revoke a signer.
- **False positives**: the official verifier program/SDK is called via CPI and its verified output (feed id, timestamp) is checked against config.
- **How to confirm**: submit a payload signed by your own key; point the precompile offsets at another instruction; replay an older valid payload; submit a valid payload for a different feed.
- **Fix**: `require!(cfg.signers.contains(&signer), Err::UntrustedSigner)`; parse feed id and exponent from the verified bytes and match config; `require!(ts <= now + SKEW && now - ts <= MAX_AGE && ts > state.last_ts, Err::StalePrice)`; apply SOL-41 confidence/deviation checks.
- **Source**: Zellic 2025-01 Pyth Lazer audit (Critical: wrong Ed25519 offset checks allowed forging prices from a trusted signer), reports.zellic.io; Rain, 2026-08-28, about $1.1M: unchecked Ed25519 instruction offsets allowed signature forgery (Verichains analysis); SOL-29, SOL-41; sec-web3-common W3-12, W3-30

### SOL-75 Callback or hook payment checked by balance delta that the callback can also credit elsewhere · default P1
- **What to look for**: payment measured as `vault.amount` after minus before across a call into caller-controlled code (bid/flash/swap callback, Transfer Hook, external router), while some other path can move the same tokens into that vault **and** credit the caller there: a deposit/pending-basket/escrow instruction of this program, a sibling program or second deployment sharing the vault or its owner PDA, or a top-level instruction placed between a stored "before" snapshot and the check. The delta counts the tokens as payment and the other path records them as the caller's again, so the caller withdraws them later and pays nothing.
- **False positives**: the program pulls the exact amount with its own transfer CPI (no delta); or the measured account is exclusive to this operation and nothing credits anyone for deposits into it. The runtime's reentrancy rule (A→B→A is rejected) does **not** by itself rule this out: the callback need not re-enter this program (sibling programs, other deployments and self-CPI A→A are allowed, and stored snapshots span instructions).
- **How to confirm**: list every instruction and program that can increase the measured account's balance and also credit a party; for each, check whether it is reachable from the callback or within the snapshot window, then run deposit-inside-callback in LiteSVM and compare the caller's credits with tokens actually paid.
- **Fix**: pull payment explicitly (`transfer_checked` from the payer for the computed amount); if a delta is unavoidable, measure a per-operation escrow PDA, and set an in-progress flag on shared state that every crediting instruction rejects.
- **Source**: bench solana-3 3.1.9; sec-web3-common W3-23, W3-45, W3-100
