# Method: storage lifecycle and precision

Use with [SKILL.md](../SKILL.md), lens 7. Soroban state has three storage types with their own lifetimes, every entry has its own TTL, and `get` returns a copy. Bugs hide in the gap between what the code assumes about an entry and what the host does to it, and in the units and rounding of i128 arithmetic.

## Storage table
1. **List every key**: each `DataKey` variant and every other key type, from `set`, `get`, `has`, `remove`, `extend_ttl` call sites (grep `storage().instance()`, `.persistent()`, `.temporary()`). Note the storage type, the value type, who writes it and on which entry points, and its growth (fixed, one per user or id, unbounded).
2. **Lifetime column**: who extends it and with what threshold and target; what happens when it expires (temporary: gone, read as missing; persistent/instance: archived and restored with the old value, SOR-18, SOR-21~24); whether an expiry-based rule has an explicit deadline stored in the value.
3. **Coupled keys**: group keys that represent one fact (a list and its membership flags, a record and its index, a request and its effective time). Each group must be extended and overwritten together (SOR-69).
4. **Copies**: for each function, every place a stored value is loaded into a local, changed and written back. Check every path writes it back once (no early return without a flush), no second load of the same key while a changed copy is live, and no two arguments that can name the same record are written back separately (SOR-26, SOR-70, W3-95).
5. **Size**: values that grow with users (a `Vec` or `Map` in instance or in one persistent entry) against the network entry-size and footprint limits (SOR-19, SOR-20, SOR-75). Struct and enum shapes that changed across upgrades (SOR-13, SOR-72).

## Precision table
1. **Units**: for every amount, price, rate and index: its decimals (token `decimals()`, oracle decimals, 7 for SAC, fixed-point scale), and every place two units meet (pricing, slippage bounds, collateral value). A product or comparison that does not normalize both sides is a candidate (SOR-41).
2. **Rounding**: for every division, its direction and who benefits; mint and payout round down, burn and charge round up; negative i128 divisions truncate toward zero (SOR-30, SOR-74).
3. **Boundaries**: zero, one unit, the cap, `i128::MAX`/`i64::MAX` (SAC), an empty collection, the first and last element, the same ledger timestamp twice (SOR-28, SOR-29, SOR-73, W3-92).
4. **Wide arithmetic**: `I256`/`U256`, `ethnum`, fixed-point helpers (`fixed_mul_floor/ceil`), `overflow-checks` in the workspace root profile (SOR-27, SOR-74).

## What to write
The storage table and the precision table go into the funds/accounting write table appendix, with boundary counterexamples (inputs and the observed or computed result). Each candidate row ends as a finding or a dismissal.
