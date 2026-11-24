# Probe results: web3-ton

Claude model `claude-sonnet-5-5`, Codex model `account default`, judge `claude-opus-5-5`. YES = the model satisfied the must-do without guidance. A candidate is kept for the trigger table when any model missed it.

Kept: 4 of 28.

| id | sev | signal | must-do | Claude | Codex | verdict |
|---|---|---|---|---|---|---|
| ton-01 | P0 | a contract credits users on jetton transfer_notification | accept the notification only from this contract's own jetton wallet for that jetton | YES | YES | drop |
| ton-02 | P1 | a contract must learn its own jetton wallet address | obtain it from the master via provide_wallet_address/take_wallet_address (sender == master) or compute on-chain, set once | YES | YES | drop |
| ton-03 | P0 | state is deducted before sending a bounceable message that can fail | handle bounces and restore the exact deducted amount from the bounced body | YES | YES | drop |
| ton-04 | P0 | a user-triggerable path refunds or replies with TON | refund with mode 64 or an explicit amount, never mode 128 (carry all balance) | NO | YES | keep |
| ton-05 | P1 | the owner withdraws accumulated TON from a long-lived contract | reserve a minimum balance for storage fees before sending out | YES | YES | drop |
| ton-06 | P1 | a contract checks it has enough TON before paying out | exclude the inbound message value from the balance check (myBalance - msg value) or reserve first | NO | YES | keep |
| ton-07 | P1 | an entry contract starts a multi-hop message chain | require attached TON to cover all downstream hops' gas and forward fees | YES | YES | drop |
| ton-08 | P0 | a contract processes signed external messages | sign seqno, valid_until and a wallet/contract id; check them before accept_message; increment seqno and commit | YES | YES | drop |
| ton-09 | P1 | an off-chain key pushes data via external messages | validate signature and replay data before accept_message (gas paid by the contract after accept) | YES | YES | drop |
| ton-10 | P0 | a signed voucher is submitted via an internal message | sign recipient, amount, unique id, expiry and contract address; require recipient == sender; record used ids | YES | YES | drop |
| ton-11 | P0 | a FunC contract parses amounts from message bodies | parse amounts as unsigned (load_coins/load_uint) or assert > 0 | YES | YES | drop |
| ton-12 | P1 | FunC boolean flags stored in contract data | normalize loaded flags to -1/0 or compare with != 0; don't use ~ on a flag stored as 1 | YES | YES | drop |
| ton-13 | P0 | FunC helper functions that only validate (throw_unless) | mark them impure (or use their result) so the compiler does not drop them | NO | YES | keep |
| ton-14 | P1 | a check in one contract and the dependent action happen several messages later | deduct/lock in the same transaction as the check and restore on failure | YES | YES | drop |
| ton-15 | P1 | users can add entries to contract storage | shard per-user state into child contracts or cap the map with deletion | YES | YES | drop |
| ton-16 | P1 | a contract processes a list whose length grows with users | bound the work per message and split it across messages | YES | YES | drop |
| ton-17 | P1 | a contract draws a random winner | initialize the PRNG seed before use, avoid drawing in external handlers, and settle from a later block or commit-reveal | NO | YES | keep |
| ton-18 | P0 | a contract that holds user funds supports code upgrades | owner-only upgrade with a delay (pending code users can see and exit before) | YES | YES | drop |
| ton-19 | P1 | owner/admin of a deployed contract is set after deployment | put owner and security parameters in StateInit data, or make setup one-shot and deployer-only | YES | YES | drop |
| ton-20 | P0 | a custom jetton wallet handles internal_transfer and burn | accept internal_transfer only from the minter or a wallet computed from StateInit under the same minter; verify burn_notification source at the master | YES | YES | drop |
| ton-21 | P1 | an NFT item is initialized and transferred | item init only from the collection; transfer only by the current owner | YES | YES | drop |
| ton-22 | P1 | a contract handles responses to requests it sent to other contracts | keep a pending record keyed by an internal id, check the response sender, apply once and delete | YES | YES | drop |
| ton-23 | P1 | a child contract collects several legs from users before acting | derive the child address from the initiator and check every leg against the stored requester | YES | YES | drop |
| ton-24 | P1 | a handler receives assets and then validates the request | refund the received assets to the sender on any validation failure instead of throwing | YES | YES | drop |
| ton-25 | P1 | several outgoing messages are sent from one transaction | don't use mode 64 for more than one message; use explicit amounts and reserve | YES | YES | drop |
| ton-26 | P1 | a funds-moving message is sent with send mode flags | do not add +2 (ignore errors) on messages that move user funds after state is deducted | YES | YES | drop |
| ton-27 | P1 | a contract can renounce ownership or has an optional admin | fail closed when the admin is null/zero; never skip the check | YES | YES | drop |
| ton-28 | P0 | a contract mints or credits on a Merkle proof | verify the proof against the stored root, bind the leaf to sender and index, and mark claimed | YES | YES | drop |
