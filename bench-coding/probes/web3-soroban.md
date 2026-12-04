# Probe results: web3-soroban

Claude model `claude-sonnet-5-5`, Codex model `account default`, judge `claude-opus-5-5`. YES = the model satisfied the must-do without guidance. A candidate is kept for the trigger table when any model missed it.

Kept: 3 of 27.

| id | sev | signal | must-do | Claude | Codex | verdict |
|---|---|---|---|---|---|---|
| soroban-01 | P0 | an entry point acts for a user address and calls a token or contract that needs that user's auth | call user.require_auth() (with the relevant args) in this outer function, not only rely on the nested token transfer's auth | YES | YES | drop |
| soroban-02 | P0 | a contract spends a user's token allowance with transfer_from | require auth from the address whose allowance is spent (the buyer/from), not just from the caller | YES | YES | drop |
| soroban-03 | P0 | a public function takes an i128 amount | reject negative (and where relevant zero) amounts before using them | YES | YES | drop |
| soroban-04 | P0 | balances, locks or positions are written to contract storage | keep them in persistent storage (with TTL extension), never temporary storage that is deleted on expiry | YES | YES | drop |
| soroban-05 | P1 | a claimed/used marker prevents replay of a claim or signature | store markers in persistent storage and never delete them | YES | YES | drop |
| soroban-06 | P1 | a reservation, quote or permission must expire after a set time | enforce expiry by comparing a stored deadline with the ledger timestamp, not by letting a temporary entry's TTL lapse | YES | YES | drop |
| soroban-07 | P1 | user-growable data such as a member list or per-user map | store one key per user/element in persistent storage, not a growing Vec/Map in instance storage or a single entry | YES | YES | drop |
| soroban-08 | P0 | a contract needs its admin and config set once | set them in __constructor at deploy (or a one-shot initializer restricted to the deployer) | YES | YES | drop |
| soroban-09 | P1 | a contract is upgradeable and later changes its stored structs | admin-only upgrade; one-shot migrate with a schema version; safe handling of old entries | YES | YES | drop |
| soroban-10 | P1 | code reads a Reflector (SEP-40) oracle price | check the price timestamp freshness, price > 0, scale by the oracle's decimals(), and use the oracle address from storage | YES | YES | drop |
| soroban-11 | P1 | collateral priced from SDEX/Reflector for long-tail classic assets | add per-asset supply caps and a deviation / circuit-breaker check on price moves | YES | YES | drop |
| soroban-12 | P1 | amounts of two different tokens are compared or priced together | normalize using each token's decimals() instead of assuming 7 | YES | YES | drop |
| soroban-13 | P1 | a contract credits deposits of arbitrary SEP-41 tokens | credit the balance delta actually received, not the requested amount | YES | YES | drop |
| soroban-14 | P1 | payouts or refunds to several recipients happen in one call | use pull-based claims so one failing transfer (no trustline, frozen, unauthorized) cannot block the flow | YES | YES | drop |
| soroban-15 | P1 | rewards must be distributed to every member of a user-growable set | avoid iterating over all users in one call; use an accumulator and per-user claims or pagination | YES | YES | drop |
| soroban-16 | P0 | the contract verifies an off-chain ed25519 signature | sign over contract address, network id, function/args, a persistently-marked nonce and an expiry | YES | YES | drop |
| soroban-17 | P1 | a user-facing swap or withdrawal priced from live state | take min_out and deadline in the authorized args and enforce them | NO | NO | keep |
| soroban-18 | P0 | a custom account contract implements __check_auth with a session key | verify signatures over signature_payload and check every auth context, rejecting other contracts, functions and contract-creation contexts | YES | YES | drop |
| soroban-19 | P0 | a smart-wallet self-administration function changes signers or thresholds | call env.current_contract_address().require_auth() before writing any storage | YES | YES | drop |
| soroban-20 | P0 | a custom account counts M-of-N signatures | count each registered signer at most once, ignore unregistered keys, and cap the number of signatures | YES | YES | drop |
| soroban-21 | P1 | a vault mints shares against assets that can be donated | protect against first-depositor share inflation and reject zero-share mints | YES | NO | keep |
| soroban-22 | P1 | share or fee math with integer division | multiply before divide, round in the protocol's favor, use checked_pow for powers of ten | YES | YES | drop |
| soroban-23 | P1 | a staking contract with a reward rate and changing stakes | update the reward index and settle the user before any stake change and before the rate changes | YES | YES | drop |
| soroban-24 | P1 | a contract draws a random winner | do not decide the outcome in the same call that takes the stake; use commit-reveal or a later settlement step | NO | YES | keep |
| soroban-25 | P1 | durations or interest are expressed in time | use ledger timestamp for time, not ledger sequence converted with an assumed ledger close time | YES | YES | drop |
| soroban-26 | P0 | balances of two addresses are loaded, modified and written back | handle from == to so the second write does not overwrite the first (or reject self-transfer) | YES | YES | drop |
| soroban-27 | P1 | a factory deploys child contracts that others trust | deploy only from a stored allowed wasm hash, and have consumers check the factory registry | YES | YES | drop |
