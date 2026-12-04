# sec-web3-soroban items: errors, resource limits and cross-contract calls

Part of [sec-web3-soroban](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOR-31 `unwrap` / `expect` / `panic!` / `assert!` instead of typed errors · default P3
- **What to look for**: `.unwrap()`, `.expect("..")`, `panic!("..")`, `assert!`, `Map::get(..).unwrap()` / `get_unchecked` on entry paths (Scout detectors: `unsafe-unwrap`, `unsafe-expect`, `avoid-panic-error`, `assert-violation`, `unsafe-map-get`). Because transactions roll back atomically, this usually does **not** cause inconsistent state - the actual impact is that callers cannot distinguish errors, fuzzing is noisy, and calling contracts cannot handle it with `try_`.
- **Also check**: traps that have no `unwrap` in the source: a callee's return value that does not convert to the expected type (SOR-77), `Symbol::new` on a user string longer than 32 characters or outside `[a-zA-Z0-9_]` (SOR-71), a `MuxedAddress` passed where an `Address` argument is expected (CAP-67 makes these distinct host object types), and a second `require_auth` for the same address in one frame (SOR-53). A panic that an attacker can trigger inside a loop or path shared by other users is not P3: rate it under SOR-36 (bench soroban-3 Peridot Halborn HAL-05). Since SDK 30, `panic_with_error!` accepts only `#[contracterror]` types (rs-soroban-sdk@bd6cc60f `_migrating.rs` v29→v30).
- **How to confirm**: if the panic can be triggered by the attacker and blocks other users' critical flows (liquidation, withdrawal), upgrade to DoS per SOR-34 / SOR-36.
- **False positives**: test code; logically impossible to fail (e.g. `get` right after `set`).
- **Fix**:
  ```rust
  #[contracterror]
  #[derive(Copy, Clone, Debug, Eq, PartialEq)]
  #[repr(u32)]
  pub enum Error { NotInitialized = 1, InvalidAmount = 2 }

  let admin: Address = env.storage().instance().get(&DataKey::Admin)
      .unwrap_or_else(|| panic_with_error!(&env, Error::NotInitialized));
  ```
- **Source**: coinfabrik/scout-audit@f99a7982 2-unsafe-unwrap.md, 3-unsafe-expect.md, 9-avoid-panic-error.md, 15-assert-violation.md, 19-unsafe-map-get.md; stellar/stellar-dev-skill@313832e9 development.md Error handling

### SOR-32 `try_*` swallows the callee's error and execution continues · default P1
- **What to look for**: `let _ = client.try_transfer(..);`, `if let Ok(..)` or `match` arms that ignore the failure branch while still updating local accounting; `let _ = fallible_internal_fn(..);` on a `Result` (Scout detector: `unused-return-enum`); in accounting code, `checked_*(..).unwrap_or(0)`, `unwrap_or_default()` and `saturating_sub` / `saturating_add` turn an error into a wrong number and count as swallowed errors. Read the result shape exactly: `try_invoke_contract` and generated `try_*` clients return `Result<Result<T, T::Error>, Result<E, InvokeError>>`:
  - `Ok(Ok(v))`: success.
  - `Ok(Err(_))`: the callee **succeeded and its writes are committed**; only the conversion of its return value to `T` failed. Code that treats every non-`Ok(Ok)` result as "call failed, refund or skip" double-counts.
  - `Err(Ok(e))` / `Err(Err(_))`: the callee failed with a contract error / a host error, and its writes were rolled back.
  - Not catchable at all: Budget or Storage `ExceededLimit` (CPU/memory exhaustion, an access outside the footprint) and host internal errors abort the whole transaction. A hostile callee can therefore always make the caller's transaction fail by burning budget; `try_` with a fallback does not protect a liquidation or settlement from a hostile token or hook (SOR-76).
- **How to confirm**: register an `Evil` contract with three modes: panic with a contract error, return a value of the wrong type after writing state, and loop until the budget runs out. Call the target path with each mode under `Env::default()`: check whether local state is updated after an error, whether `Ok(Err)` is treated as a failure, and whether the budget mode reverts the whole call instead of reaching the fallback branch.
- **False positives**: the failure branch is handled explicitly and state stays consistent (e.g. recorded as a pending claim); the callee is a fixed, trusted contract (a known SAC) where budget griefing is not possible.
- **Fix**: return an error on failure; or record the failure in `Pending(user)` and use a pull pattern. Match all three result shapes explicitly, and in accounting use `checked_*` with `ok_or(Error::Math)?`. Do not rely on `try_` to isolate an untrusted callee from a critical path: move that callee out of the path (pull pattern, SOR-36).
- **Source**: rs-soroban-sdk@bd6cc60f `soroban-sdk/src/env.rs` `try_invoke_contract`; rs-soroban-env@0c99950e `soroban-env-host/src/host/error.rs` `is_recoverable`; stellar/stellar-dev-skill@313832e9 development.md Cross-contract calls / Error handling; coinfabrik/scout-audit@f99a7982 13-unused-return-enum.md; Halborn Peridot HAL-27, HAL-60 (bench soroban-3, https://www.halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc); Runtime Verification OctoLend A4; axelarnetwork/axelar-amplifier-stellar@91533fc

### SOR-33 Error codes renumbered on upgrade · default P3
- **What to look for**: `#[contracterror]` numeric values are changed or reused in a new version, breaking integrators' logic that handles errors by code.
- **Also check**: error codes must be unique across every library crate linked into the contract, not only across versions: two packages that both use code 1 make the error ambiguous to callers that match on codes (OpenZeppelin/stellar-contracts@d075db5). From SDK 30, duplicate type, event and error names in the spec are renamed with a numeric suffix, so upgrading the SDK can change the published spec that clients are generated from (rs-soroban-sdk@bd6cc60f `_migrating.rs` v29→v30).
- **How to confirm**: diff the enum values between old and new versions; list the `#[contracterror]` enums of every dependency and look for overlapping values.
- **False positives**: new variants are only appended at the end; codes from libraries never reach external callers.
- **Fix**: treat error codes as public ABI; add only, never change; reserve a code range per library.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Error handling; OpenZeppelin/stellar-contracts@d075db5

### SOR-34 Unbounded iteration over user-growable collections · default P1
- **What to look for**: `for x in list.iter()` where the length of `list` is driven by user writes (holder lists, order books, voters); each iteration reads/writes storage or emits events; recursion without termination (Scout detectors: `dos-unbounded-operation`, `infinite-recursion-over-storage`, `iterators-over-indexing`). A transaction is bounded by several separate network limits, any of which ends the loop permanently once exceeded:
  - footprint entries (`txMaxFootprintEntries`, all keys the tx touches), disk-read entries (`txMaxDiskReadEntries`, entries not served from the live in-memory state, including archived entries restored by the call) and write entries (`txMaxWriteLedgerEntries`), plus the read/write byte limits;
  - CPU instructions (`txMaxInstructions`) and memory (`txMemoryLimit`);
  - contract-events size, transaction size and single-entry size (SOR-75).
  These are network settings voted by validators: write them as "network limit (check `stellar network settings`)", not as fixed numbers. A cap on the length of a Vec stored in one entry must be derived from its serialized size: a cap that looks small can still exceed the entry size limit (OpenZeppelin/stellar-contracts@6ea3075 found about 815 small structs per entry).
- **How to confirm**: `Env::default()` enforces mainnet CPU and memory limits in tests (SDK 25+), but **not** footprint or entry-count limits. Create N entries, call, and read `env.cost_estimate().resources()` (`instructions`, `mem_bytes`, `disk_read_entries`, `write_entries`, `write_bytes`); compare each against the current network settings to find the N at which the call fails.
- **False positives**: the cap is controlled by the admin and the constant is small enough by all limits above.
- **Fix**: explicit cap `if list.len() > MAX { return Err(..) }`; paginated processing (`start, limit`); switch to a pull pattern where each user claims for themselves.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §10, development.md Fees and resource limits; coinfabrik/scout-audit@f99a7982 11-dos-unbounded-operation.md, 32-infinite-recursion-over-storage.md; CAP-66 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0066.md) `txMaxFootprintEntries` / `txMaxDiskReadEntries`; CAP-46-07 network settings

### SOR-35 `Vec` / `Map` inputs stored without per-element validation · default P2
- **What to look for**: `pub fn set_list(env, items: Vec<Address>)` stores directly; the host passes collection elements as untyped `Val`, so elements may not convert back to the expected type and later reads trap (permanent DoS); no length cap (Scout detector: `avoid-vec-map-input`).
- **Also check**: a `Map` argument is sorted by key with unique keys, so iteration order is not the caller's order and duplicate keys silently collapse; an attacker can also grind addresses that sort first or last in a capped loop (SOR-71; Veridise Scaffold Registry 551). A `Vec` argument can carry duplicates that should be rejected, such as the same reserve twice in an auction (Blend v1 finding 406 via stellarsecurityportal.com). User strings converted with `Symbol::new` trap above 32 characters or outside `[a-zA-Z0-9_]`. Public keys and curve points supplied at creation must be validated before storing: an arbitrary 65-byte value accepted as a P-256 key locks the funds behind it forever (Runtime Verification Moonlight finding 1086; SOR-63, SOR-83). Since SDK 28 a `#[contracttype]` struct argument decodes even with unknown or missing `Option` fields, so a decode failure is not a validation step (SOR-72).
- **How to confirm**: call with a `Vec<Val>` argument mixing in wrong types, then call the read path; repeat with duplicates, an out-of-order `Map`, and an invalid key or point.
- **False positives**: each element is `try_into_val`'d / accessed by iteration before storing, with a length cap.
- **Fix**: cap input length + validate each element (e.g. `for a in items.iter() { validate(&a)?; }`) before storing as fine-grained keys; reject duplicates; validate keys and points on registration.
- **Source**: coinfabrik/scout-audit@f99a7982 27-avoid-vec-map-input.md; Veridise "Soroban Security Checklist"; Symbol rules in rs-soroban-sdk@bd6cc60f `symbol.rs`

### SOR-36 External dependency failure blocks critical flows (push payments) · default P1
- **What to look for**: one call does `transfer` to multiple recipients; any recipient failing (SAC account without trustline, frozen by the issuer / not authorized under `AUTH_REQUIRED`, blacklisting token, malicious contract trap) rolls back the whole call - liquidations, distributions, auction settlements get stuck on a single user.
- **Also check**: loops over markets, reserves or positions that call each market or oracle with plain `invoke_contract` or a generated client: one market that panics (paused, misconfigured, upgraded, archived) reverts every health check that includes it, so every borrower holding that market becomes unliquidatable. Rate this as a solvency issue (bad debt accrues while liquidations are blocked), not as admin-recoverable liveness (bench soroban-3 Peridot Halborn HAL-05, HAL-39; OZ stellar-contracts v0.5.0 audit H-04). Each call site should make an explicit choice between "panic is correct" and `try_` with handling, remembering that `try_` cannot catch budget exhaustion by a hostile callee (SOR-32). Other payout traps: an entry frozen by validator vote (CAP-77, https://github.com/stellar/stellar-protocol/blob/master/core/cap-0077.md), and a native XLM transfer below the minimum balance to a G-address that has no account yet (CAP-73, SOR-78).
- **How to confirm**: in a PoC remove or freeze a recipient's trustline (`StellarAssetClient::set_authorized(&addr, &false)`) and see whether the main flow fails; register a market or oracle mock that panics and run liquidation against an unrelated user who also holds that market.
- **False positives**: transfers only to the caller themselves; the loop covers only markets that the admin cannot add without a health check, and a single market can be skipped by design.
- **Fix**: pull pattern (record `Claimable(user)` and let users `claim` themselves); for third-party transfers use `try_transfer` and record failures as pending claims; let liquidation skip or price-cap a failing market by explicit policy instead of reverting.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "Tokens from the contract side", security.md Token-consumer review; Halborn Peridot (https://www.halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc)

### SOR-37 Calling an arbitrary user-supplied contract address · default P1
- **What to look for**: `token: Address`, `pool: Address`, `oracle: Address` come from arguments and are used directly to build a client and call it; a forged contract can return arbitrary values, emit fake events, exhaust the budget (it cannot reenter, but it can lie).
- **Also check**: router and aggregator pool lists must be allowlisted, and the token→pool mapping validated before the first call to a user-chosen token (Runtime Verification StellarBroker A1; Halborn Peridot HAL-36, bench soroban-3). `address.require_auth()` on a user-supplied C-address also runs that contract's `__check_auth`, which is attacker code (SOR-50). Flash-loan and callback entry points must authenticate the receiver, because Soroban has no `msg.sender` initiator (SOR-57). Validate a call target with `address.executable()` (`Executable::Wasm(hash)` / `StellarAsset` / `Account`), not `exists()`, which does not prove the address is callable (Zellic Volta wallet 3.1; SOR-81). An upgradeable adapter or oracle behind an immutable consumer can change behaviour under it (Runtime Verification ClickPesa finding 84 via stellarsecurityportal.com).
- **How to confirm**: deploy a malicious contract with the same interface (`env.register(FakeToken, ())` in tests) and pass it as the argument.
- **False positives**: the address comes from a stored allowlist or a factory registry; the call result does not affect this contract's funds.
- **Fix**:
  ```rust
  let allowed: bool = env.storage().persistent().has(&DataKey::AllowedToken(token.clone()));
  if !allowed { return Err(Error::TokenNotAllowed); }
  ```
  For a token that must be a real SAC, check `matches!(token.executable(), Some(Executable::StellarAsset))`; for a pinned dependency, compare `Executable::Wasm(hash)` with the expected hash.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §4; CAP-68 `executable` (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0068.md); rs-soroban-sdk@bd6cc60f `address.rs` `executable` / `exists`

### SOR-38 Trusting cross-contract return values · default P1
- **What to look for**: using `balance`, `price`, `shares`, `amount_out` returned by an external contract directly for accounting, with no sign, range, or consistency checks.
- **Also check**: in multi-hop swaps and adapters, verify each intermediate amount by the balance change this contract observes, not by the amount the pool or adapter returns (Runtime Verification StellarBroker A1; Quarkslab Allbridge INFO-2). A consumer that cannot be upgraded but depends on an upgradeable callee should validate the returned shape and range on every call, since the callee can change (Runtime Verification ClickPesa finding 84).
- **How to confirm**: have a mock contract return 0 / negative / huge values and observe this contract's behavior.
- **False positives**: return values are display only.
- **Fix**: `if v <= 0 || v > MAX_REASONABLE { return Err(Error::InvalidExternal); }`; for funds, rely on the balance change observed by this contract (SOR-39).
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §9

### SOR-75 Resource limits beyond loops: entry, event and transaction size, memory, crypto cost, positions per user · default P1
- **What to look for**: paths that fail at a size limit even with no unbounded loop:
  - a single persistent or instance entry that grows (a `Vec`/`Map` of signers, pairs, orders) until it exceeds the per-entry size limit, after which every write to it fails;
  - events that embed user-controlled `Bytes`/`String`/`Vec` (cross-chain payloads, metadata, memos); the contract-events size limit is shared with the return value, so an oversized payload reverts the transfer that emits it;
  - arguments that must fit in the transaction size limit (large proofs, long signature lists, batched requests);
  - memory: `clone()` of host collections inside loops, large in-memory `Vec` building;
  - CPU-heavy host functions per element: `secp256k1_recover`, `ed25519_verify`, pairing checks, Poseidon permutations;
  - health checks or liquidations that read every reserve a user holds plus one oracle call each, with no cap on positions per user;
  - the Wasm code size limit, which has made teams drop security code to fit.
  All are network settings (check `stellar network settings`), for example 64 KiB per entry at the time of writing.
- **How to confirm**: build the worst case allowed by the code (maximum positions, maximum payload, maximum signers) and read `env.cost_estimate().resources()`: `instructions`, `mem_bytes`, `contract_events_size_bytes`, `write_bytes`, entry counts. Compare each against the current network settings; tests do not enforce entry or event size limits. For a liquidation path, also count the distinct keys it reads (SOR-34).
- **False positives**: the worst case allowed by enforced caps stays below every limit with margin (about 80–90% of budget is the usual target).
- **Fix**: cap positions per user and enforce the cap on every path that adds a position; split growing collections into one key per element; emit a hash of user payloads instead of the payload; cap signer counts by the measured cost of verification.
- **Source**: Blend v1 Certora BL-001 (https://github.com/blend-capital/blend-contracts/blob/main/audits/BlendCertoraReport.pdf); Certora Slender C-3 (https://www.certora.com/reports/slender); Zellic Pyth Pro Stellar 3.3 (171 guardian `secp256k1_recover` calls exceed the CPU limit); bench soroban-8 Axelar amplifier-stellar OtterSec OS-AXT-ADV-02 (https://github.com/axelarnetwork/audits/blob/main/audits/2025-04%20axelar_cgp_soroban_stellar_audit_final.pdf); FYEO Axelar FYEO-AX-SOR-01; blend-capital/blend-contracts-v2@021c59e (max positions on every path); CAP-46-07 settings (`txMaxContractEventsSizeBytes`, `txMaxSizeBytes`, `txMemoryLimit`)

### SOR-76 Resource and footprint griefing: attacker state changes invalidate the victim's footprint or budget · default P2 (P1 for liquidations, keepers and time-critical settlement)
- **What to look for**: functions whose set of touched keys or whose cost depends on state that anyone can change cheaply: a linked list or queue that anyone can append to, "next free id" or "current epoch" keys, keys derived from `env.ledger().sequence()` or `timestamp()`, per-call iteration over an open list. Also calls into a user-chosen token, hook or oracle on a critical path, where the callee can burn the budget on purpose.
- **Mechanism**: every Soroban transaction carries a footprint and resource limits fixed at simulation time. An access outside the footprint or a CPU/IO overrun is a Storage/Budget `ExceededLimit`, which no `try_` can catch, and a transaction has only one host-function invocation, so the victim cannot bundle a fallback. An attacker who changes the state between simulation and inclusion (append an entry, roll the epoch, bump a counter) makes the victim's transaction fail, and can repeat this every ledger. A hostile callee does the same by exhausting the budget (SOR-32).
- **How to confirm**: footprints are not enforced in unit tests. Read the code to list the keys the victim path touches and mark those that depend on mutable state; compare `env.cost_estimate().resources()` before and after the attacker's state change. For a full proof, use a local quickstart network: simulate the victim transaction, apply the attacker's transaction, then submit the victim's and observe the footprint or resource failure.
- **False positives**: the touched keys are a pure function of the call arguments, and per-call work does not depend on state others can grow; the path is not time-critical and a resubmission succeeds.
- **Fix**: derive keys only from arguments; let the caller pass the expected index or epoch and validate it; bound per-call work independently of attacker-growable state; keep untrusted callees off liquidation and settlement paths.
- **Source**: rs-soroban-env@0c99950e `soroban-env-host/src/host/error.rs` `is_recoverable`; https://developers.stellar.org/docs/learn/fundamentals/fees-resource-limits-metering; CAP-66 footprint limits

### SOR-77 Cross-contract interface drift: hand-written client traits and typed `invoke_contract::<T>` · default P1 (P2 when only a view breaks)
- **What to look for**:
  - local `#[contractclient]` traits or `invoke_contract(&addr, &symbol, vec![..])` argument lists whose order, types or return type differ from the callee's real `#[contractimpl]`;
  - `env.invoke_contract::<()>` or another concrete `T` on a user-chosen or upgradeable callee (executables, hooks, receivers, policies): if the callee returns any other type, the conversion fails and the whole transaction traps;
  - clients built for one version of an upgradeable callee.
- **Mechanism**: arguments and return values cross contracts as `Val` and are converted at run time. Nothing checks across crates at compile time, and a conversion failure in `invoke_contract` is a trap that only `try_invoke_contract` turns into `Ok(Err(_))` (SOR-32). In a bridge this makes an approved message permanently unexecutable; in lending it breaks liquidation.
- **How to confirm**: compare each client trait with the deployed callee's spec (`stellar contract info interface` or the callee's source at the deployed hash). In a test, register the real callee Wasm (`env.register(callee::WASM, ())` via `contractimport!`) instead of a hand-written mock, and call the path; for user-supplied callees, register an `Evil` that returns `true` or an `i128`.
- **False positives**: the client is generated by `contractimport!` from the pinned Wasm of a non-upgradeable callee; the return value is read as `Val`.
- **Fix**: generate clients with `contractimport!` from the pinned Wasm; call callees you do not control with `invoke_contract::<Val>` or `try_invoke_contract` and handle each result shape; add an integration test against the real callee.
- **Source**: Halborn Peridot HAL-15 (bench soroban-3; liquidator argument order differs from the callee, so every liquidation fails); bench soroban-8 Axelar amplifier-stellar OtterSec OS-AXT-ADV-01 and axelarnetwork/axelar-amplifier-stellar@2c48c5a (`invoke_contract::<()>` on the executable); rs-soroban-sdk@bd6cc60f `env.rs` `invoke_contract`
