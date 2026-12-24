# Method: storage lifecycle

Use with [SKILL.md](../SKILL.md), lens 7. Soroban state has three storage types with their own lifetimes, every entry has its own TTL, and `get` returns a copy. Bugs hide in the gap between what the code assumes about an entry and what the host does to it. Units and rounding of i128 arithmetic are covered by the value-accounting table ([method-value-accounting.md](../../sec-web3-common/refs/method-value-accounting.md), Soroban section), filled by perspective 2.

## Storage table
1. **List every key**: each `DataKey` variant and every other key type, from `set`, `get`, `has`, `remove`, `extend_ttl` call sites (grep `storage().instance()`, `.persistent()`, `.temporary()`). Note the storage type, the value type, who writes it and on which entry points, and its growth (fixed, one per user or id, unbounded).
2. **Lifetime column**: who extends it, on which paths (writes only, or also reads and public getters anyone can call), and with what threshold and target; what happens when it expires (temporary: gone, read as missing; persistent/instance: archived and restored with the old value, SOR-18, SOR-21~24); whether an expiry-based rule has an explicit deadline stored in the value.
3. **Coupled keys**: group keys that represent one fact (a list and its membership flags, a record and its index, a request and its effective time). Each group must be extended and overwritten together (SOR-69).
4. **Copies**: for each function, every place a stored value is loaded into a local, changed and written back. Check every path writes it back once (no early return without a flush), no second load of the same key while a changed copy is live, and no two arguments that can name the same record are written back separately (SOR-26, SOR-70, W3-95).
5. **Size**: values that grow with users (a `Vec` or `Map` in instance or in one persistent entry) against the network entry-size and footprint limits (SOR-19, SOR-20; other resource limits are SOR-75, perspective 4). Struct shapes read by more than one code version (SOR-72; upgrade migration is SOR-13, perspective 4).

## What to write
The storage table goes into the funds/accounting write table appendix. A stored rate, baseline, cache or total whose TTL is extended only on some paths, or by anyone through a public read, is handed to perspective 2 as a freshness candidate for its value-accounting row. Each candidate row ends as a finding or a dismissal.
