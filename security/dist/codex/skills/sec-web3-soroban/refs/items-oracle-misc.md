# sec-web3-soroban items: oracles, randomness, events and dependencies

Part of [sec-web3-soroban](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOR-44 Value-relevant randomness from `env.prng()` or ledger data · default P1
- **What to look for**: lotteries, NFT rarity, liquidator selection, raffles using `env.prng()`, `ledger().timestamp()`, `ledger().sequence()` (Scout detector: `insufficiently-random-values`). Ledger fields are known in advance and weak. The `prng` is a ChaCha20 CSPRNG seeded from the transaction-set hash and the transaction's position in it, so a user cannot read the outcome during simulation, but:
  - the seed is public once the ledger is nominated and validators can bias it; a value that a validator would profit from manipulating needs another source;
  - **re-roll within one transaction**: each invocation gets a fresh local PRNG, so an attacker contract can call a wrapper through `try_`, have the wrapper call `play()`, inspect the result and panic on a loss (rolling back `play()`), then try again in the same transaction until it wins; the same works across transactions when a losing call can be made to revert at the cost of only a fee;
  - `prng().gen_range` with computed bounds on soroban-sdk ≤ 25.0.1 / ≤ 23.5.0 / ≤ 22.0.8 and `overflow-checks = false` can wrap to the full `u64` range (GHSA-96xm-fv9w-pf3f).
- **How to confirm**: check whether the result is visible to the caller in the same transaction (returned value, readable state) and whether a losing call can be reverted by its caller; write an attacker contract that wraps the call and panics on a loss, and loop it with `try_` in a test.
- **False positives**: the randomness does not affect value (e.g. UI shuffling); the outcome is settled in a later transaction the caller cannot revert, and validator bias is accepted in the documented trust model.
- **Fix**: commit-reveal (user submits a hash, reveals in a later phase) or a verifiable randomness source (VRF oracle) with proof verification; never expose the outcome in the same call that takes the stake; take the stake before drawing and settle in a separate step.
- **Source**: rs-soroban-sdk@bd6cc60f `soroban-sdk/src/prng.rs` module docs; GHSA-96xm-fv9w-pf3f (https://github.com/stellar/rs-soroban-sdk/security/advisories/GHSA-96xm-fv9w-pf3f); stellar/stellar-dev-skill@313832e9 development.md Execution model; coinfabrik/scout-audit@f99a7982 5-insufficiently-random-values.md

### SOR-45 Oracle price freshness, precision, and source not validated · default P1 (P2 for inconsistent provider partial-update semantics)
- **What to look for**: calling `lastprice(asset)` on an oracle such as Reflector returns `Option<PriceData { price, timestamp }>`, and the code `unwrap`s it directly without checking the difference between `timestamp` and the current time, without reading `decimals()`, and without checking `price > 0`; the oracle address can be passed in by the user; a single source with no circuit breaker. Consumer facts that changed:
  - Reflector removed its contract-side staleness guard in 2026-09 (reflector-network/reflector-contract@8fca97d): `lastprice` no longer returns `None` for a stale price, so `Some(p)` says nothing about freshness and the consumer must compare `p.timestamp` with the ledger time itself; a paid (Beam) oracle can still return `None`.
  - Reflector feeds commonly use 14 decimals; read `decimals()` from the oracle, never assume 7 (SOR-41).
  - SEP-40 does not guarantee the order of records returned by `prices(asset, n)`; a TWAP that assumes newest-first is wrong on any other oracle (Certora Slender H-3).
  - Check freshness in both directions: a timestamp in the future passes a one-sided `now - ts > MAX_AGE` check (or underflows), and a relayed far-future timestamp can block all later updates on the provider side (Runtime Verification Band A1).
  - No fallback price without a timestamp: an admin-set fallback or cached price that has no timestamp is valid forever (bench soroban-3 Peridot Halborn HAL-21); a price cache refreshed only by a separate entry point lets financial operations read a stale cache (HAL-8); a commented-out staleness check (Runtime Verification OctoLend A3); a rate of 0 accepted on some path (Band A5).
  - The ledger timestamp is chosen by validators within a few seconds and can repeat across ledgers (SOR-73).

  **When the audit target is the oracle provider itself (this variant defaults to P2)**, first write down the semantics of "latest price" under partial updates (a round reports only some assets): is it the **global** last reported timestamp, or the most recent valid value **for this asset / this pair**? Then check that every read function is consistent:
  - Single-asset queries (`lastprice`) should use that asset's own last timestamp; when queried only by the global last timestamp, assets not reported in this round return `None` outright.
  - Cross prices (`x_last_price`, `x_price`, `x_twap`) and batch queries (`prices`) that look up both sides using only the global last timestamp return `None` after a partial update even when both assets have valid prices; if each side uses its own timestamp, specify which timestamp is returned (the older side) so consumers can judge freshness.
  - Compare the timestamp selection item by item for every family of single-asset / cross reads (latest, at a given timestamp, last N records, TWAP); any inconsistent pair is a candidate issue. README notes such as "prices may be stale / callers judge freshness themselves" only cover "returns an old value", not "returns `None` although a price exists", and a known issue in the single-asset variant cannot be used to dismiss the cross variant.
- **How to confirm**: test the lending liquidation path with a mock oracle returning an old timestamp / a future timestamp / zero price / `Some` with a stale price. Take timestamp units from the documentation of the oracle contract in use; do not assume. Provider: write prices for assets A and B, then update only A, and for every family of read functions call both the single-asset and cross versions (`lastprice(B)`, `x_last_price(A,B)`, `x_prices(A,B,N)`, `x_twap(A,B,N)`) to see which return `None` or an old value.
- **False positives**: display only, or there is independent TWAP/multi-source validation.
- **Fix**:
  ```rust
  let p = oracle.lastprice(&asset).ok_or(Error::NoPrice)?;
  let now = env.ledger().timestamp();
  if p.price <= 0 || p.timestamp > now || now - p.timestamp > MAX_AGE {
      return Err(Error::StalePrice);
  }
  ```
  Store the oracle address in an allowlist; take the median of multiple sources; pause on excessive deviation; store every fallback price with its timestamp and apply the same age check. Provider: cross price / batch queries fetch each asset's price at its own last timestamp, and return the older of the two timestamps.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §9, development.md DeFi patterns (Oracles); sec-web3-common oracle items; bench soroban-1 Reflector Code4rena M-05 (https://code4rena.com/reports/2025-10-reflector-v3); reflector-network/reflector-contract@8fca97d; Halborn Peridot HAL-8, HAL-21 (https://www.halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc); Certora Slender H-3; SEP-40

### SOR-46 Critical state changes emit no events or wrongly formatted events · default P2
- **What to look for**: no events for admin changes, upgrades, fees, pause, role grants, funds in/out (Scout detector: `storage-change-events`); token events not in SEP-41 / CAP-67 shape (wallets/indexers cannot see them); using `log!` diagnostic events for logic (not part of consensus, off by default). Platform facts to apply:
  - CAP-67 (Protocol 23) unified events: the SAC emits `transfer` / `mint` / `burn` / `clawback` for classic operations too, the admin topic was removed from `mint` and `clawback`, and `transfer` data becomes a map with `to_muxed_id` when the destination is muxed. A custom token whose events differ is invisible to indexers that follow CAP-67, and SEP-41 `transfer_from` data must stay a bare `i128` (OZ stellar-contracts v0.7.0 audit L-03).
  - Since SDK 28, `#[contractevent]` omits data fields whose value is void (`None`, `()`) from the published map unless the event is declared `#[contractevent(sparse = false)]`; an indexer that decodes a fixed schema misreads such events.
  - Events count toward the contract-events size limit (a network setting, check `stellar network settings`), shared with the return value: an event that embeds a user payload can revert the action that emits it (SOR-75).
  - `set_admin` / role-change events should carry both the old and the new value.
- **How to confirm**: for each privileged function that writes storage, check whether it publishes a `#[contractevent]`; in tests read `env.events().all()` after each call and compare the topics and data with SEP-41 / CAP-67, including `None` fields.
- **False positives**: purely internal counters.
- **Fix**:
  ```rust
  #[contractevent]
  pub struct AdminChanged { #[topic] pub old: Address, pub new: Address }
  AdminChanged { old, new: new_admin.clone() }.publish(&env);
  ```
  Use `sparse = false` for events whose consumers need every field; hash large user payloads into the event.
- **Source**: coinfabrik/scout-audit@f99a7982 22-storage-change-events.md, 23-token-interface-events.md; stellar/stellar-dev-skill@313832e9 development.md Events; CAP-67 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0067.md); rs-soroban-sdk@bd6cc60f `_migrating.rs` v27→v28 item 5; OZ stellar-contracts v0.8.0 audit L-02; Axelar amplifier-stellar OtterSec OS-AXT-ADV-02 (bench soroban-8)

### SOR-47 Dependency and imported contract versions not pinned · default P2
- **What to look for**: `soroban-sdk` or a crypto crate in an affected range of a published advisory (table below), or not locked with `Cargo.lock` (Scout detector: `soroban-version`); the WASM referenced by `contractimport!(file = "../x.wasm")` is not tracked as a dependency, so the one used in tests differs from the one embedded at launch (Scout: `contract-import-dependency`); a dependent external contract is **itself upgradeable** and this contract does not pin/monitor its WASM hash. Also:
  - builds not made with `stellar contract build`: from SDK 28 the CLI strips unreachable spec entries (spec shaking) and CLI ≥ 25.2.0 is required; from SDK 30 the CLI must be at least the SDK's major version. A plain `cargo build` produces a different spec than the audited one;
  - git or fork dependencies pinned by branch instead of by commit, especially on proof- or signature-binding paths (OZ stellar-contracts v0.8.0 audit L-01: branch-pinned `soroban-poseidon`);
  - unaudited verifiers or crypto modules linked through a non-optional feature, so they ship in every build.

  | Advisory | Package | Affected → patched | What a contract author must check |
  |---|---|---|---|
  | GHSA-4chv-4c6w-w254 | soroban-sdk-macros | ≤ 22.0.9 → 22.0.10; 23.0.0–23.5.1 → 23.5.2; 25.0.0–25.1.0 → 25.1.1 | `#[contractimpl] impl Trait` exports a same-named inherent fn, bypassing auth in the trait impl (SOR-68) |
  | GHSA-x2hw-px52-wp4m | soroban-sdk | < 22.0.11; 23.0.0–< 23.5.3; 25.0.0–< 25.3.0 (patched 22.0.11 / 23.5.3 / 25.3.0) | BN254/BLS12-381 `Fr` equality without modular reduction (SOR-83) |
  | GHSA-96xm-fv9w-pf3f | soroban-sdk | ≤ 22.0.8 → 22.0.9; 23.0.0–23.5.0 → 23.5.1; 25.0.0–25.0.1 → 25.0.2 | `Bytes::slice`, `Vec::slice`, `Prng::gen_range::<u64>` wrap when `overflow-checks = false` (SOR-27, SOR-44) |
  | GHSA-pm4j-7r4q-ccg8 | soroban-env-host | < 26.0.0 (fixed in Protocol 26) | after a caught conversion failure, `MuxedAddress` conversions and events fail; DoS only (SOR-80) |
  | GHSA-g2p6-hh5v-7hfm | soroban-poseidon | 25.0.0 → 25.0.1 | Poseidon V1 sponge zero-padding collisions for short inputs (SOR-85) |
  | GHSA-jpg9-m7w4-c7wc | stellar-accounts (OpenZeppelin) | < 0.7.3 → 0.7.3; 0.8.0-rc.1–< 0.8.0 → 0.8.0 | delegated signer equal to the direct invoker, self or mutual delegation authorizes a smart account without keys (SOR-51) |
  | GHSA-3p8h-7v82-ffvq | stellar-core | < 22.0.0 (Protocol 22) | memo / muxed source not covered by address-credential signatures (SOR-80) |
- **How to confirm**: `cargo tree -p soroban-sdk` and `cargo tree -i soroban-poseidon` against the table; check `Cargo.toml` for `git = ` without `rev = `; check whether the release Wasm was built with `stellar contract build` (CI scripts) and whether the `contractimport!` path is produced by the build; check whether the dependent contract has an `upgrade` entry point and who its admin is.
- **False positives**: the dependent contract is non-upgradeable or under the same governance; the affected API is not used (e.g. no `Fr` comparisons, `overflow-checks = true` for GHSA-96xm).
- **Fix**: pin the SDK version and follow security advisories; pin git dependencies by `rev`; make imported contracts build dependencies in the workspace so CI builds them before this contract; record the expected WASM hash of critical external contracts and check it on chain with `address.executable()` (CAP-68) or alert on changes in monitoring; gate unaudited modules behind optional features.
- **Source**: coinfabrik/scout-audit@f99a7982 12-soroban-version.md, 29-contract-import-dependency.md; Veridise "Soroban Security Checklist" (contract dependencies); GitHub security advisories of stellar/rs-soroban-sdk, stellar/rs-soroban-env, stellar/rs-soroban-poseidon, stellar/stellar-core, OpenZeppelin/stellar-contracts; rs-soroban-sdk@bd6cc60f `_migrating.rs` v27→v28 item 1, v29→v30

### SOR-48 `unsafe` blocks and `core::mem::forget` · default P3
- **What to look for**: `unsafe { .. }`, `core::mem::forget`, hand-written FFI in the contract (Scout detectors: `avoid-unsafe-block`, `avoid-core-mem-forget`).
- **How to confirm**: explain why it is needed and whether a safe SDK API can replace it. If the `unsafe` code handles funds-related data, upgrade according to actual impact.
- **False positives**: none (almost never needed in contracts).
- **Fix**: remove `unsafe` and use `soroban_sdk` types; `let _ = v;` instead of `forget`.
- **Source**: coinfabrik/scout-audit@f99a7982 10-avoid-unsafe-block.md, 7-avoid-core-mem-forget.md

### SOR-82 Thin-liquidity collateral priced from SDEX or Reflector with no cap, deviation guard or circuit breaker · default P1 (P0 when the asset is listed and borrowable, or anyone can list it)
- **What to look for**: lending pools, CDPs or vaults that accept a classic asset as collateral whose price comes from the SDEX (directly or through a Reflector VWAP feed) where the market is thin; pool configuration with no supply cap on that collateral, no deviation check against a second source or the previous price, no median across sources, and no pause when the price moves by more than a set amount within a window; permissionless pool creation where the creator chooses the oracle and assets (the core contracts are then not at fault, but the pool is).
- **Mechanism**: a few trades on a thin SDEX order book move the VWAP; the oracle reports it faithfully; the attacker deposits the pumped asset and borrows liquid assets against it in the same or next ledger. This is the Soroban form of W3-13 (thin-liquidity asset priced or listed as collateral); see also W3-16.
- **How to confirm**: list every collateral asset with its oracle source; for each, read the SDEX order-book depth or recent volume (Horizon `/order_book`, `/trade_aggregations`) and compute the cost to move the price by 10× within one resolution period; compare with the maximum borrow the collateral factor and caps allow. In a test, feed the oracle mock a 100× price jump and run deposit + borrow.
- **False positives**: collateral is limited to deep markets; a supply cap bounds the borrowable amount below the manipulation cost; a deviation or circuit breaker rejects the jump.
- **Fix**: per-asset supply caps sized to market depth; median of independent sources plus a maximum per-update deviation; freeze borrowing against an asset whose price moved beyond a threshold until it is confirmed; review the configuration of permissionless pools as part of the audit scope.
- **Source**: YieldBlox DAO pool on Blend v2, 2026-02-22, about $10.2–11M lost (https://rekt.news/yieldblox-rekt, https://www.halborn.com/blog/post/explained-the-yieldblox-hack-february-2026); sec-web3-common W3-13, W3-16
