---
paths:
  - "**/*.rs"
---
# 57blocks trigger table: Soroban contracts
When what you are building matches a signal, do the must-do.

| Signal | Must-do | Ref |
|---|---|---|
| A user-facing swap or withdrawal priced from live state | Take min_out and deadline in the authorized arguments and enforce them | SOR-43, SOR-49 |
| A vault mints shares against assets that can be donated | Protect against first-depositor inflation and reject zero-share mints | W3-22, SOR-30 |
| A contract draws a random winner | Do not decide in the call that takes the stake; commit-reveal or a later settlement step | SOR-44 |

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Only when you cannot do a line without help, read the one card section (`sec-code`) or pack item it cites, not the whole file.
