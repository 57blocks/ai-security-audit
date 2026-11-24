---
paths:
  - "**/*.move"
  - "**/Move.toml"
---
# 57blocks trigger table: Move (Sui, Aptos)
When what you are building matches a signal, do the must-do.

| Signal | Must-do | Ref |
|---|---|---|
| An Aptos function consumes randomness | Make it a private `#[randomness]` entry function, never public | MOV-38, MOV-39 |

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Read a cited card section (`sec-code`) or pack item only when you are unsure how to do the line.
