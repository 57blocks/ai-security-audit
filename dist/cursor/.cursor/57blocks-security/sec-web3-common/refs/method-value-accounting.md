# Method: value accounting, one row per value write

Use with [SKILL.md](../SKILL.md), perspective 2 (funds flow); a chain pack may run it as its own lens (sec-web3-ton lens 7). The items already exist (W3-17~21, W3-56, W3-61, W3-63, W3-69, W3-110 and the chain items below), but audits miss them when a function is judged as a whole: the defect is in one term of one comparison or division. One row per value write makes every term explicit, so a column that cannot be filled becomes a candidate.

## 1. Inventory
List every **value write**: each place that changes a token or native balance the protocol holds, a user's balance, shares, debt, collateral, an index or exchange rate, a fee or reward accumulator, a cap, quota or limit counter, and each place that sends value out. Include writes inside callbacks, bounce or error handlers, cranks, keepers, admin settlement and migration paths. Number them V1, V2, …; the count goes into the appendix.

## 2. One row per value write
Fill every column from the code, with `file:line`. "Same as above" and "standard" are not values.

| Column | What to write | Items |
|---|---|---|
| **Amount source** | Where the amount comes from: caller argument, measured balance delta, stored value, computed (show the formula) | W3-56, W3-100 |
| **Requested / moved / recorded** | The three amounts for this operation, and whether they can differ. In a branch for "balance smaller than the amount" (shortfall, partial burn, pending reduction), check that the amount recorded as owed is the shortfall, not the full amount: fee-on-transfer and transfer fees, minimum or rent reserves, partial fills, dust left behind, gas or forwarding fees paid from the amount | W3-23, W3-56, W3-63 |
| **Fees in this check** | For every balance, allowance, minimum-out or sufficiency check on this path: which fees and reserves are on each side of the comparison (protocol fee, transfer fee, network or forwarding fee, storage or rent reserve). A check made on the amount before a fee that is paid afterwards is a candidate | W3-56, W3-63 |
| **Units** | Unit and scale of each operand (token decimals, oracle decimals, fixed-point scale, raw vs normalized/index-adjusted amount). Every place two units meet | W3-14, W3-20, W3-69 |
| **Rounding** | Every division and every conversion (assets↔shares, amount↔debt, price↔quantity): direction (floor/ceil/truncate toward zero) and **who benefits**. The protocol side must not lose: mint, credit and payout round down; burn, debit and charge round up. Also write where each operation's residue goes: when it stays in a stored quantity that feeds a price, NAV or share rate, check the drift over many operations | W3-17, W3-18, W3-19 |
| **Bound compared** | For every cap, limit, minimum or health check: the exact quantity on each side, and whether it includes accrued but unsettled amounts (interest, pending mints, queued withdrawals, unclaimed fees). A bound that adds an increment to its own limit, or compares a gross amount with a net limit, is a candidate. For a cap or clamp, also check that every function the bounded value flows into accepts the whole range up to the cap: a cap above a downstream math limit (tick, price or ratio bounds, a narrower integer type) makes every call at the top of the range revert. A balance treated as available must exclude what is already owed from it (rent or fees due for past periods, pending claims) | W3-61, W3-102 |
| **Freshness** | Every rate, index, price, report or cached total the row reads: which call updates it, and whether that update runs on **this** path before the read (or only on some sibling path, or only on a read path a third party may or may not call) | W3-110, W3-112 |
| **Counterpart** | The row that reverses or settles this one (deposit↔withdraw, mint↔burn, borrow↔repay, lock↔unlock, outer layer↔inner layer). Fill in the next section | W3-22, W3-24 |

## 3. Pair the counterparts
For every pair from the Counterpart column, put the two rows side by side and compare each column.
- **Round trip**: deposit then withdraw (and the other pairs) with small values: 1 unit, the smallest amount that is not rounded to zero, an amount just below and just above a fee or decimal boundary. Can the user end with more than they put in, or the protocol with less than it holds? Write the numbers.
- **Layers**: when value crosses two components (vault and strategy, router and pool, controller and pool, wrapper and underlying), each layer rounds and charges on its own. Compare the outer layer's conversion with the inner layer's for the same operation. If the outer layer credits or pays what the user asked for while the inner layer delivers or records a rounded or fee-reduced amount, the difference is paid by other users: a candidate.
- **Conservation within one call**: where one instruction or message carries several entries that debit and credit the same asset (compress/decompress lists, batch transfers, multi-leg swaps, netted settlements), the sum per asset must be checked for equality. A check that only rejects a negative remainder lets value be subtracted and never re-added.
- **Order of updates**: in each pair, is the rate, index or report brought up to date before value is computed, in both directions? An update that runs before one side and after the other is a candidate (W3-110).

## 4. Same location, every column
When a row already has a candidate, still fill its remaining columns. Two defects needing different fixes are two findings (sec-audit Step 4 "Merging"); when a candidate and this row disagree about the cause, write both and let Step 4 settle them.

## 5. Counterexamples
For every row where a column is a candidate (rounding favours the user, a fee is missing from a check, units differ, a bound excludes an increment, a read is stale), write one concrete sequence with numbers: the starting state (supply, balances, rate), the calls, and the resulting amounts. A row whose candidate cannot be given numbers stays a candidate with the missing number named; "the deviation is small" is not a dismissal (severity.md funds rules: estimate at the supply at attack time, rate by the worst reachable state).

## 6. Chain specifics
Read the section for the chain under audit; the items named are the ones to apply per row.

### Solana
- Token-2022 transfer fee: the amount that arrives is `amount - fee`, and for an exact-out or fee-inclusive input the fee is added on top; check which of the two each instruction's caller argument means, and that every check and record uses the same one (SOL-35, SOL-36). Transfer hooks can change balances during the transfer (SOL-37). For a payout anyone can trigger (leftover, fee or reward sweeps to a fixed receiver), check whether the trigger's timing changes what the receiver gets: a transfer fee that is active now and zero later, or that the fee authority can raise, lets anyone push the funds at the worst moment.
- Lamports: rent-exempt minimums held in an account are not spendable value; any per-account top-up, refund or charge computed in a loop over accounts or entries must count each distinct account once, even when one account appears in several entries (SOL-20, SOL-55, SOL-64, W3-85).
- `u64`/`u128` truncation, checked vs saturating arithmetic, and casts between them (SOL-32).
- Amounts read from an account after a CPI that changed it: write the reload line (or "none") in Freshness. SOL-25, and deltas measured across a CPI or callback (W3-100, SOL-75), are judged by lens 7; return a `hand-off` instead of filing them.

### Soroban
- `i128` division truncates toward zero, so a negative quotient rounds up; fixed-point helpers have floor and ceil variants: name the one used per row (SOR-30, SOR-74).
- Decimals: SAC tokens have 7, other tokens report their own; oracle decimals differ again (SOR-41).
- Measured amounts: reconcile with the balance actually received for non-standard tokens (SOR-39).
- Freshness includes TTL: a stored rate, baseline or cache that only some paths extend, or that a public read path extends for anyone, changes which value a later write reads (SOR-21, SOR-22, SOR-69). Same-ledger caches and timestamps (SOR-73). Write the extend path and same-ledger reads in the Freshness column; SOR-21, SOR-22 and SOR-69 are judged by lens 7 and SOR-73 by perspective 3, so return a `hand-off` rather than filing under those ids.
- Overflow and sign: `overflow-checks` in the release profile, unchecked arithmetic and casts, `I256` intermediates, SAC `i64::MAX` caps (SOR-27, SOR-28); every `i128` amount from a caller checked to be non-negative before it is used in a row (SOR-29).

### TON
- Fees paid from the attached value: each hop's gas, forwarding and storage fees come out of the message value or the contract balance. In every sufficiency check, write which of them are on each side; `myBalance()` already includes the inbound value (TON-19, TON-21, TON-41). A claim that an attached amount is too small needs the computed fee for that hop (gas used × gas price, forward fee for the cells sent including any `state_init`, from the config parameters or a sandbox `printTransactionFees`); severity.md Evidence applies until it is written.
- Amount types (`coins` vs signed `int`), division and rounding direction, divide before multiply (TON-26).
- Bounced and failed hops: the value and the bookkeeping both come back, and the rollback restores the recorded amount, not a recomputed one. Write the rollback as the Counterpart row; whether the bounce is handled, parsed and restored exactly is lens 6's verdict (TON-08, TON-09, TON-43): hand it off.
- Lending, staking and pool contracts: also use [proto-lending-pool.md](../../sec-web3-ton/refs/proto-lending-pool.md).

### Other chains
EVM, Move and others use the general columns above with their pack's arithmetic items (for example EVM fee-on-transfer and rebasing tokens, W3-56, W3-57).

## What to write
The value-accounting table (V id, function, `file:line`, the eight columns) and the pair comparisons go into the funds/accounting write table appendix of sec-audit, with the counterexamples. Every column marked candidate ends as a finding, a merge into a finding whose fix covers it, or a dismissal that meets the Step 4 dismissal rules.
