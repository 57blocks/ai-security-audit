---
paths:
  - "**/*.{fc,func,tact,tolk}"
---
# 57blocks trigger table: TON contracts
When what you are building matches a signal, do the must-do.

| Signal | Must-do | Ref |
|---|---|---|
| An off-chain key pushes data or actions through external messages | Before accepting the message, check the signature, a sequence number or round, and an expiry; the contract pays the gas once it accepts | TON-05, TON-06 |
| A user-triggerable path refunds or replies with TON | Use mode 64 or an explicit amount, never mode 128 | TON-13, TON-18 |
| A contract checks it has enough TON before paying out | Exclude the inbound message value from the balance (or reserve first) | TON-41 |
| FunC helpers that only validate (`throw_unless`) | Mark them `impure` or use their result so the compiler keeps them | TON-37 |
| A contract draws a random winner | Seed the PRNG before use, avoid drawing in external handlers, settle in a later block or with commit-reveal | TON-28 |

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Only when you cannot do a line without help, read the one card section (`sec-code`) or pack item it cites, not the whole file.
