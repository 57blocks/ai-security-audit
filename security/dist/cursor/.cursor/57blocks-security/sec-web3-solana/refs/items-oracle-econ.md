# sec-web3-solana items: oracles and economic attacks

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOL-41 Incomplete Pyth price validation · default P1 (P0 when any price account is accepted)
- **What to look for**: in the Pyth pull model, `PriceUpdateV2` accounts can be submitted by anyone (any feed, signed prices from any historical moment): `feed_id` not validated (passing BONK's price account as SOL); freshness not validated (`get_price_unchecked`); accepting `VerificationLevel::Partial`; ignoring the `conf` confidence interval; mishandling the `exponent`; price <= 0. With the old push model, `status == Trading` not checked.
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
- **How to confirm**: price with a stale feed / someone else's feed / a pool manipulated in the same transaction.
- **False positives**: multiple sources + deviation circuit breaker.
- **Fix**: store the feed key in config and use `address = cfg.oracle`; validate owner, staleness (slot), variance; do not use spot pool prices.
- **Source**: slowmist@1efbc2e9 "Account owner or program id check" (oracle example); radar `anchor_spot_price_oracle`; sec-web3-common W3-11~16

### SOL-43 Missing slippage and deadline (Jito bundle sandwiching) · default P1 (W3-33/34)
- **What to look for**: swap / share deposit-withdraw / liquidation reward instructions have no caller-supplied `min_out` / `max_in`; `min_out` computed on-chain from the current price (W3-35); no expiry (`Clock::get()?.unix_timestamp`). On Solana, Jito bundles allow sandwiching without gas bidding.
- **How to confirm**: insert pool transactions before and after inside a bundle.
- **False positives**: the amount is exact with no price dependency.
- **Fix**: `require!(out >= min_out, Slippage); require!(Clock::get()?.unix_timestamp <= deadline, Expired);`
- **Source**: radar `anchor_missing_min_output`, `missing_slippage_on_swap`, `missing_deadline_on_swap`; sec-web3-common W3-33~35

### SOL-44 Randomness from predictable on-chain data · default P1
- **What to look for**: `Clock` slot/timestamp, recent blockhash, SlotHashes used as a randomness source for lotteries/rarity; the leader can influence them, and the submitter can simulate first and then decide whether to submit.
- **How to confirm**: whether the result can be computed before the transaction is submitted.
- **False positives**: the randomness does not affect value.
- **Fix**: VRF (e.g. Switchboard randomness) + commit-reveal, with settlement in a separate instruction after the reveal.
- **Source**: radar `insecure_clock_randomness`, `insecure_randomness`
