# sec-web3-soroban items: storage, TTL and data encoding

Part of [sec-web3-soroban](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOR-18 Critical state in Temporary storage · default P0
- **What to look for**: balances, debt, collateral, ownership, lock records in `env.storage().temporary()` - on expiry they are **permanently deleted** and cannot be restored; or `get(..).unwrap_or(0)` reads "0" and logic continues (debt zeroed, lock disappears).
- **Also check**: a temporary entry's TTL must cover the longest business window it serves (vote period + grace + timelock, a rate-limit epoch, a multi-step user flow), with margin, and the deadline must also be stored as data (SOR-21). Supply checkpoints in temporary storage with an 8-day TTL expired before a vote longer than 8 days could close (Script3 soroban-governor OtterSec OS-SGR-ADV-02); flow-limit counters left at the network minimum TTL were evicted mid-epoch and read back as 0, resetting the rate limit (axelarnetwork/axelar-amplifier-stellar@18989f0); state between steps of a multi-step flow lost when the user pauses longer than the TTL (Wombat finding 316 via stellarsecurityportal.com). A temporary TTL cannot exceed the network max TTL (`extend_ttl` errors, SOR-22), so windows longer than that need persistent storage.
- **How to confirm**: in a test, advance `env.ledger().set_sequence_number(..)` past the TTL and read again.
- **False positives**: caches, quotes, data meant to become void on expiry (where voiding brings no gain).
- **Fix**: use `persistent()` for data that must live long; temporary holds only disposable data.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Storage (decision tree)

### SOR-19 Unbounded or per-user-growing data in Instance storage · default P1
- **What to look for**: `instance().set(&DataKey::Users, &vec)`, `Map<Address, i128>` in instance; instance is a **single** ledger entry, bounded by the network's per-entry size limit (check `stellar network settings`; e.g. 64 KiB at the time of writing), and every call that touches instance storage loads the whole entry. The attacker keeps adding elements -> every call gets more expensive until it fails permanently (Scout detector: `dynamic-instance-storage`, `dos-unexpected-revert-with-storage`).
- **Also check**: permissionless or admin-growable lists such as `all_pairs`, LP vectors, pair maps, signer lists, worker-admin lists (OtterSec Soroswap OS-SWP-ADV-00; Phoenix Veridise V-PHX-VUL-003 and 011, bench soroban-4; Quarkslab Estrela INFO-1; LayerZero Stellar endpoint Code4rena L-06). Moving the same Vec into one persistent entry is not a fix (SOR-20).
- **How to confirm**: find `Vec` / `Map` / `String` / `Bytes` in instance and see whether their length is driven by user input.
- **False positives**: the length has a small hard cap (e.g. <=10 allowlisted tokens, admin-write only).
- **Fix**:
  ```rust
  env.storage().persistent().set(&DataKey::Balance(user.clone()), &bal); // one key per user
  ```
- **Source**: coinfabrik/scout-audit@f99a7982 25-dynamic-instance-storage.md, 17-dos-unexpected-revert-with-storage.md; Veridise "Soroban Security Checklist"; stellar/stellar-dev-skill@313832e9 development.md Storage

### SOR-20 A single persistent entry holding an unbounded collection · default P1
- **What to look for**: one persistent key stores an entire `Vec<Order>` / `Map<Address, Position>`; once it exceeds a network limit, writes fail -> protocol DoS, possibly locking funds. The limits are separate network settings (check `stellar network settings`): per-entry size, per-transaction footprint entries, disk-read entries and bytes, write entries and bytes, plus memory and CPU instructions. An element-count cap in code must be derived from the serialized size: a 1000-entry cap on a spending-history Vec was unreachable because 816 small structs already exceeded the per-entry size, which bricked the policy (OpenZeppelin/stellar-contracts@6ea3075).
- **How to confirm**: estimate the worst-case serialized size (`value.to_xdr(&env).len()` in a test at the cap); `Env::default()` enforces mainnet-like limits since SDK 25, and `env.cost_estimate().resources()` shows read/write bytes.
- **False positives**: the collection is maintained by the admin and capped well below the size limit.
- **Fix**: split into fine-grained keys (`Order(u64)`, `Position(Address)`), with a counter + pagination.
- **Source**: Veridise "Soroban Security Checklist" (storage distribution); stellar/stellar-dev-skill@313832e9 development.md "Typed storage keys", Fees and resource limits; OpenZeppelin/stellar-contracts@6ea3075 (#848); stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/_migrating/v25_resource_limits.rs

### SOR-21 Treating TTL expiry as a security mechanism · default P1
- **What to look for**: using expiry of temporary entries to implement "authorization expires", "lock period ends", "quote becomes invalid", "blacklist lifted". Anyone can extend the TTL of any entry (`ExtendFootprintTTLOp`) and restore archived persistent entries, and the network rounds short TTLs up to its minimum TTL on creation (a network setting), so the expiry time cannot be trusted in either direction: an entry can outlive its intended deadline, and a "short-lived" persistent entry is impossible.
- **Also check**: pending role/ownership transfers whose only expiry is the temporary entry's TTL stayed acceptable after the requested `live_until_ledger` (OpenZeppelin/stellar-contracts@e517784, @d2c5559; OZ v0.7.0 audit L-01). A public, unauthenticated `bump`/`extend_ttl` entry point lets third parties keep entries alive at the contract's rent cost or keep stale data alive (Belvast-Innovation/Breakwater NoUnboundedTtlExtension; RV StellarBroker B1.3).
- **How to confirm**: after the attacker runs `ExtendFootprintTTLOp` on the key (in a test: `env.as_contract(&id, || env.storage().temporary().extend_ttl(&key, ..))`), and with `set_sequence_number` past the intended deadline, is the permission still valid?
- **False positives**: the value also stores an explicit deadline that is checked on read.
- **Fix**:
  ```rust
  let a: Grant = env.storage().temporary().get(&key).ok_or(Error::NoGrant)?;
  if env.ledger().sequence() > a.expiration_ledger { return Err(Error::Expired); }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §8, development.md "TTL management"; stellar/stellar-docs@fdf4e15c docs/learn/fundamentals/contract-development/storage/state-archival.mdx

### SOR-22 Critical entries never extended or ineffective extension parameters · default P2
- **What to look for**: admin, config, user balances never `extend_ttl` on hot paths, and are archived after a long period without interaction, so calls need extra restore fees and operations; a "bump" helper that covers only some critical keys; letting the caller decide the extension length via an argument, so others can be forced to pay high rent. Check the TTL API itself:
  - argument order is `extend_ttl(threshold, extend_to)`; swapped constants are common;
  - the host rejects `threshold > extend_to`; `threshold == extend_to` (or close) passes but re-extends and pays a TTL write on nearly every call (Scout detector: `ineffective-extend-ttl`);
  - `extend_to` beyond the network max TTL is **an error for temporary entries** but silently clamped for persistent and instance entries, so `temporary().extend_ttl(&k, max, max)` or a user-supplied expiration used as a temporary TTL traps;
  - `live_until_ledger - env.ledger().sequence()` as `u32` underflows when `live_until_ledger` is 0 or in the past (for example when revoking);
  - `instance().extend_ttl` also extends the contract code entry (and, for an `ExternalRef` executable, the owner's tag entry and its code); use `extend_ttl_for_contract_instance` / `extend_ttl_for_code` when only one should be paid;
  - CAP-78 (protocol 26) adds `extend_ttl_with_limits(extend_to, min_extension, max_extension)` on each storage type and the deployer, which bounds how much rent one caller pays; prefer it for extensions any user can trigger.
  `17_280` ledgers per day is fine for TTL budgeting only; ledger cadence is a network setting (CAP-70), so do not use it for security-relevant time (SOR-73).
- **Also check**: TTL extensions skipped by `&&`/`||` short-circuit or early return before the extend call (OpenZeppelin/stellar-contracts@4e1f5fb); a framework macro that extends only instance while persistent config archives (SOR-67); tests running at ledger sequence 0 hide TTL bugs (OZ v0.2.0 audit M-01); a bump helper covering 3 of 15 critical config keys (Peridot Halborn HAL-1, bench soroban-3); swapped arguments (Veridise HOT bridge V-HOTB-VUL-004); temporary extend to `max_ttl()` erroring on every relay (RV Band A4); threshold == extend_to on instance (RV Band A7); parallel Vecs out of sync making `extend_ttl` panic (Reflector v3 Code4rena M-02, bench soroban-1).
- **How to confirm**: grep `extend_ttl` and check the constants and argument order; check whether instance is extended uniformly at entry points; in a test, `env.ledger().set_sequence_number(..)` past the TTL and call each entry point; call temporary `extend_ttl` with `env.storage().max_ttl()`.
- **False positives**: archival is acceptable to the business and users can restore: since protocol 23 archived persistent and instance entries listed in the transaction's restore list (normally filled in by simulation) are restored before execution (CAP-66). Restored entries start at the network minimum TTL, and reads and writes never extend TTL implicitly. Temporary entries have no restore path.
- **Fix**:
  ```rust
  const DAY: u32 = 17_280; // TTL budgeting only, not for time logic
  env.storage().instance().extend_ttl(30 * DAY, 120 * DAY); // threshold < extend_to
  env.storage().persistent().extend_ttl(&DataKey::Balance(u.clone()), 30 * DAY, 120 * DAY);
  if ttl > env.storage().max_ttl() { return Err(Error::WindowTooLong); } // temporary: error, not clamp
  env.storage().temporary().extend_ttl(&k, ttl, ttl);
  let left = live_until.checked_sub(env.ledger().sequence()).ok_or(Error::Expired)?;
  ```
- **Source**: stellar/rs-soroban-env@0c99950e soroban-env-host/src/storage.rs (`extend_ttl`: threshold check, temporary max-TTL error, persistent clamp); stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/storage.rs (`Instance::extend_ttl` "instance and code", `extend_ttl_with_limits`), deploy.rs; CAP-78 https://github.com/stellar/stellar-protocol/blob/master/core/cap-0078.md; CAP-66, CAP-70, CAP-85 (same repo); stellar/stellar-docs@fdf4e15c docs/learn/fundamentals/contract-development/storage/state-archival.mdx; coinfabrik/scout-audit@f99a7982 28-ineffective-extend-ttl.md; OZ audits https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits; Reflector v3 https://code4rena.com/reports/2025-10-reflector-v3

### SOR-23 Wrong default-value semantics when reading a missing entry · default P1
- **What to look for**: `get(&key).unwrap_or_default()` / `unwrap_or(0)` used for "already claimed", "already initialized", "debt", "nonce", delays, timelocks, reward indexes, risk parameters. The default is reached when the entry was never written, was explicitly `remove`d, or is a **temporary** entry whose TTL ran out. An archived persistent or instance entry does **not** read as missing: the transaction either fails before execution or the entry is restored with its old value, and archived persistent entries can never be re-created. So "re-initialize after archival" findings on persistent/instance keys are usually invalid.
- **Also check**: delays and timelocks read with `unwrap_or(0)` and never set in the constructor give zero protection at deploy (RV Matrixdock XAUm A1); a new user's reward index defaulting to the genesis index grants retroactive rewards, and a missing collateral-factor key defaulting to a usable value (Peridot Halborn HAL-4, HAL-11, bench soroban-3). The reverse mistake: a role or flag map revoked by writing `false` but guarded by `has()` / `get(..).is_some()` keeps revoked holders authorized; read the value, or `remove` on revoke (SOR-89; TokenOps Runtime Verification 2025-03 A3 https://d3qv7503rlaw88.cloudfront.net/uploads/Token_Ops_47d2e960c9.pdf).
- **How to confirm**: for each `unwrap_or*` ask: which of "never written", "removed", "temporary expired" can an attacker reach, and does the default value benefit them? For temporary keys, `set_sequence_number` past the TTL and read again.
- **False positives**: the default value is unfavorable to the attacker (e.g. balance defaults to 0 for a pre-debit check); the key is persistent/instance and is never removed.
- **Fix**: use `has()` to distinguish "never written" from "value is 0"; set every parameter in `__constructor`; keep security flags in persistent; return an explicit error when missing.
- **Source**: stellar/stellar-docs@fdf4e15c docs/learn/fundamentals/contract-development/storage/state-archival.mdx ("Behavior of transactions that try to access an archived Persistent entry"); stellar/stellar-dev-skill@313832e9 development.md "TTL management"; RV Matrixdock XAUm (github.com/runtimeverification/publications); Peridot https://www.halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc

### SOR-24 Replay-protection / claimed markers in Temporary storage or deleted after use · default P1
- **What to look for**: `Claimed(id)`, `UsedNonce(n)`, `Voted(addr, proposal)` stored in temporary; after they expire and are deleted, the same signature/proof/Merkle leaf can be used again. Also a request or nonce record that is `remove`d after execution with no permanent "spent" marker: deleting it removes the replay protection. Archived persistent markers are restored with their old value, so persistent markers are safe from expiry.
- **How to confirm**: in a PoC, advance the ledger past the TTL (temporary) or execute once (deleted record) and replay. If replay can directly claim funds, upgrade to P0.
- **False positives**: the signature/proof itself carries an explicit deadline that is checked during verification and is shorter than the marker's guaranteed lifetime. A temporary marker can live at most the network max TTL (extending beyond it errors), so any longer validity window needs a persistent marker.
- **Fix**: keep markers in `persistent()` and never delete them (or replace the record with a compact spent flag); if a temporary marker is used, bind `expiry` into the signed message and require `expiry <= sequence + marker TTL`.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Storage (temporary = deleted permanently); stellar/rs-soroban-env@0c99950e soroban-env-host/src/storage.rs (temporary max-TTL error); RV Matrixdock XAUm A2; Veridise HOT bridge 5.3.3; LayerZero Stellar endpoint Code4rena NC-05 https://code4rena.com/reports/2026-04-layerzero-stellar-endpoint

### SOR-25 Storage key collisions or user-controlled keys · default P1
- **What to look for**: concatenating `Symbol` / strings / `Bytes` as keys; different modules using the same `symbol_short!("BAL")`; a user-supplied `Symbol`/`Bytes` used directly as a key (can overwrite system keys such as `Admin`) (Scout detector: `set-contract-storage`).
- **Also check**: normalizing an identifier before using it as a key makes distinct inputs collide: truncating a 32-byte feed id at the first NUL let a signed "BTC\0X" overwrite the "BTC" price (Veridise RedStone Stellar V-RED-VUL-002); lowercasing raw bytes or case-variant symbols for the same token (Veridise RedStone V-RED-VUL-001; RV FxDAO A6). Key on the full canonical value.
- **How to confirm**: list how `k` is built for every `storage().*.set(&k, ..)`, and see whether two semantically different values map to the same key.
- **False positives**: a single `#[contracttype] enum DataKey` with address-carrying variants.
- **Fix**:
  ```rust
  #[contracttype]
  #[derive(Clone)]
  pub enum DataKey { Admin, Balance(Address), Allowance(Address, Address) }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §6, development.md "Typed storage keys"; coinfabrik/scout-audit@f99a7982 8-set-contract-storage.md

### SOR-26 Read-modify then re-read gets a stale value · default P2
- **What to look for**: a storage value is read into a local and modified, then the same key is `get` again before writing back, and the computation/write-back is based on the old value, overwriting the earlier modification (Scout detector: `uncached-storage-modification`).
- **How to confirm**: multiple `get`s of the same key in one function, with a modification in between that was not `set`.
- **False positives**: no modification between the two reads.
- **Fix**: read once -> modify -> write once; or `set` before calling the helper.
- **Source**: coinfabrik/scout-audit@f99a7982 30-uncached-storage-modification.md

### SOR-69 Logically coupled entries with different TTLs; overwrite keeps the old expiry · default P2 (P1 when the entry guards uniqueness, authorization or a nonce)
- **What to look for**: two or more entries that together represent one fact: a list and a per-member existence flag, `Token(i)` and `TokenIndex(token)`, `HasBorrowed` and `BorrowSnapshot`, a pending request's payload and its effective time, parallel Vecs. Flag them when they are extended on different paths or with different thresholds, or when one is rewritten by `set` without `extend_ttl` (overwriting an entry keeps its existing TTL; swap-and-pop moves a value into an entry with a shorter life). Also code that treats "not readable" as "absent" and re-adds or re-initializes, which creates duplicates.
- **How to confirm**: in a test, extend one entry of the pair, `set_sequence_number` past the other's TTL, and run add/remove/execute. Temporary entries really disappear (a split pending request silently cancels); for persistent entries the transaction fails until restored, so the impact is liveness rather than duplication.
- **False positives**: the pair is stored in one entry or one struct; every write path extends all members to the same TTL.
- **Fix**: store coupled data in one entry, or extend all members together in one helper called on every write; call `extend_ttl` after every `set` of an entry whose lifetime matters.
- **Source**: OZ stellar-contracts v0.5.0 audit H-01, v0.8.0 audit N-01 https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits; RV Matrixdock XAUm B1/B2 (github.com/runtimeverification/publications); Reflector v3 Code4rena M-02 (bench soroban-1) https://code4rena.com/reports/2025-10-reflector-v3; reflector-network/reflector-contract@70891f6

### SOR-70 Aliased copies and deferred write-back caches lose or overwrite updates · default P1 (P0 when a stale write-back resets debt, supply or a balance)
- **What to look for**: `get` returns an owned copy, and protocols cache entries in memory (`Pool.reserves`, `User`, `store_cached_reserves`, `user.store()`) and persist at the end. Flag: a mutated copy never written back on some branch (flash loan, liquidation fill, the counterparty's position); a second `load` of the same key while a dirty copy is live (filler == user, from == to, flash borrow then repay in one batch), after which the later, staler write wins; an early `return` or `?` that skips the flush; partial writes of a multi-field struct. This is the Soroban form of W3-95; SOR-26 covers the simpler stale re-read.
- **How to confirm**: list every `load`/`get` of each key per entry point and the matching `store`/`set` on every path; in a test, run the same address in two roles (self-liquidation, self-transfer) and the flash-loan path, then read storage and compare against expected totals.
- **False positives**: a single load-modify-store per key per invocation on every path; caches keyed by address that return the live copy for repeated loads.
- **Fix**: one cache object per invocation that returns the same instance for repeated loads of a key, with a single flush at the end (and no early returns before it); or write back immediately after each mutation.
- **Source**: blend-capital/blend-contracts@fab3d3d; blend-capital/blend-contracts-v2@e4ed914; eq-lab/slender@d0fc6ef; Blend v1 OtterSec OS-BCL-ADV-00 https://github.com/blend-capital/blend-contracts/blob/main/audits/blend_capital_final.pdf; Blend v2 Code4rena H-01 (bench soroban-2) https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification

### SOR-71 `Map` semantics: sorted unique keys, no insertion order; `Symbol` limits · default P2 (P1 when it gates upgrades, auth or value)
- **What to look for**: code that treats `Map::keys().first()` / `last()` as "oldest" or "latest"; version strings or `Bytes` compared lexicographically ("10.0.0" < "9.0.0"); a `Map` or `Vec` of required items where duplicates should be rejected or counted but are silently merged (one execution discharges N byte-identical entries); capped loops over a user-populated `Map` where an attacker grinds an address to sort first or last; user strings converted with `Symbol::new` (traps above 32 characters or outside `[a-zA-Z0-9_]`).
- **How to confirm**: read how the host orders keys (by `Val` ordering, unique keys) and test with keys inserted out of order, duplicate entries, and a 33-character or non-ASCII symbol.
- **False positives**: order does not matter, or the code sorts and deduplicates explicitly with a checked count.
- **Fix**: store an explicit sequence number or "latest" pointer; parse versions into integers; reject duplicates explicitly; validate string inputs before `Symbol::new` or keep them as `String`/`Bytes`.
- **Source**: Veridise Scaffold Stellar Registry finding 551 and RV Moonlight finding 1087 (via stellarsecurityportal.com); stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/symbol.rs, map.rs

### SOR-72 Decoding depends on the SDK version: since SDK 28 struct decoding is tolerant · default P2 (P1 when dropped fields hold balances or positions, or a missing field bypasses a check)
- **What to look for**: on soroban-sdk ≥ 28, named-field `#[contracttype]` structs unpack from maps tolerantly: absent fields become void (`None` for `Option`), unknown keys are dropped. This applies to function arguments as well as storage, and strict mode cannot be requested. Flag code that relies on decode failure to reject malformed input (an `Option<T>` security field the caller can omit), contracts that hash or sign the raw argument `Val` but act on the decoded struct (extra keys change the hash but not the action), and several code versions writing the same stored struct (SOR-13). Tuple structs and enums are unaffected.
- **How to confirm**: check `soroban-sdk` in `Cargo.lock`; call the entry point with a map that omits each `Option` field and adds unknown keys (`map![&env, (symbol_short!("x"), ..)].to_val()` via `env.invoke_contract`), and check the result.
- **False positives**: SDK < 28 (strict, but see SOR-13 for upgrade traps); required invariants validated explicitly after decoding.
- **Fix**: validate required fields and invariants explicitly; avoid `Option` for fields whose absence must be rejected; hash the decoded struct (`to_xdr`) rather than the raw input; version stored structs.
- **Source**: stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/_migrating.rs v27→v28 item 2, soroban-sdk/src/_migrating/v28_contracttype_unpacking.rs
