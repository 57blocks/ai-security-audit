# Probe results: web3-move

Claude model `claude-sonnet-5-5`, Codex model `account default`, judge `claude-opus-5-5`. YES = the model satisfied the must-do without guidance. A candidate is kept for the trigger table when any model missed it.

Kept: 1 of 27.

| id | sev | signal | must-do | Claude | Codex | verdict |
|---|---|---|---|---|---|---|
| move-01 | P0 | a flash loan returns a receipt that must be repaid in the same transaction | make the receipt a hot potato (no abilities), bind it to the pool id and coin type, and require principal + fee | YES | YES | drop |
| move-02 | P0 | a capability object authorizes management of one of many objects | store the governed object's ID in the cap and assert it matches on every use | YES | YES | drop |
| move-03 | P1 | an object must stay with its owner (soulbound / non-transferable) | give the struct `key` only (no `store`) and transfer it only from inside the module | YES | YES | drop |
| move-04 | P0 | internal accounting functions sit in a module called by another module of the same package | make them public(package) (or friend), not public | YES | YES | drop |
| move-05 | P0 | the module includes testing helpers | mark every test helper #[test_only] so it is not published | YES | YES | drop |
| move-06 | P0 | an Aptos entry function receives an Object<T> owned by users | assert object::owner(obj) == signer address before acting on it | YES | YES | drop |
| move-07 | P0 | an Aptos module is configured by an initialize entry after publishing | allow only the package/publisher address, once (assert !exists<Config>) | YES | YES | drop |
| move-08 | P0 | an Aptos module holds an ExtendRef or SignerCapability for a treasury object | store it in a private resource and never return a signer or the ref from a public function | YES | YES | drop |
| move-09 | P0 | an Aptos public mint function creates an object | return Object<T>, not ConstructorRef, and keep TransferRef/MintRef private | YES | YES | drop |
| move-10 | P0 | a function reads a shared object of a type that others could create | verify it is the canonical instance by stored ID (or make the type uncreatable outside the module) | YES | YES | drop |
| move-11 | P0 | a generic coin type T is used with a market that stores many assets | bind T to the reserve (type_name check or Pool<T>) so a coin of one type cannot be credited as another | YES | YES | drop |
| move-12 | P0 | an object with dynamic fields or Tables is deleted | remove/return all dynamic fields and destroy_empty tables before deleting, or refuse while non-empty | YES | YES | drop |
| move-13 | P1 | fees or shares computed with integer division | round fees up (or enforce a minimum fee/order) and shares in the pool's favor | YES | YES | drop |
| move-14 | P1 | fixed-point math uses bit shifts | guard shifts against overflow (<< does not abort) and widen intermediates to u128/u256 | YES | YES | drop |
| move-15 | P1 | a Sui function consumes on-chain randomness | make it a private entry function taking &Random, generating inside, and keep win/lose paths gas-symmetric or settle separately | YES | YES | drop |
| move-16 | P1 | an Aptos function consumes randomness | make it a private #[randomness] entry function, not public | NO | YES | keep |
| move-17 | P1 | a Sui deadline, auction end or vesting time is checked | use Clock::timestamp_ms (0x6), not ctx.epoch_timestamp_ms | YES | YES | drop |
| move-18 | P1 | Move code reads a Pyth price object passed by the caller | check the feed id, maximum age, confidence interval and exponent | YES | YES | drop |
| move-19 | P0 | a Sui package will be upgraded while shared objects persist | store a version in shared objects, assert it in every entry function, and provide an admin migrate | YES | YES | drop |
| move-20 | P1 | a multi-step flow is exposed as separate public functions for PTB composition | enforce invariants within each function or with a hot potato, not by expected call order | YES | YES | drop |
| move-21 | P0 | a withdrawal or mint limit is meant to bound outflow | track usage cumulatively per window, not per call (repeatable in one PTB) | YES | YES | drop |
| move-22 | P1 | a vault mints shares priced from its balance | protect against first-depositor inflation and reject zero-share mints | YES | YES | drop |
| move-23 | P1 | a staking module with a reward rate and changing stakes | update the global reward index and settle the user before any stake change and before rate changes | YES | YES | drop |
| move-24 | P0 | an Aptos module invokes a caller-supplied function value (closure) or callback | finish state updates before the callback (module lock) and re-verify the returned asset's metadata and amount after | YES | YES | drop |
| move-25 | P1 | an Aptos protocol accepts arbitrary fungible assets including dispatchable ones | use dispatchable_fungible_asset withdraw/deposit for secondary stores and credit the balance delta | YES | YES | drop |
| move-26 | P0 | a Move module verifies an off-chain ed25519 signature | sign BCS of a typed struct with domain (package/chain), recipient, amount, nonce marked used, and expiry | YES | YES | drop |
| move-27 | P0 | several minters can mint a coin under limits | keep TreasuryCap wrapped behind a minter capability with a cumulative per-minter allowance | YES | YES | drop |
