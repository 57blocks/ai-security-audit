---
paths:
  - "**/*.rs"
  - "**/Anchor.toml"
---
# 57blocks trigger table: Solana programs
When what you are building matches a signal, do the must-do.

| Signal | Must-do | Ref |
|---|---|---|
| An off-chain signature authorizes an on-chain payout | Sign over a per-deployment domain (cluster), program id or config, a nonce marked used on chain, and an expiry | SOL-30, W3-28, W3-29 |
| One instruction pays SOL to many recipients | Pull-based claims, or keep each recipient rent-exempt and skip failures, so one recipient cannot block everyone | SOL-64, W3-39 |
| A vault prices shares from its token balance | Virtual shares/assets or dead initial shares with internal accounting; reject zero-share mints | W3-22 |
| An admin can set fees or economic parameters | Enforce a hard-coded on-chain maximum | SOL-66, W3-46 |
| A program draws a random winner | VRF or commit-reveal, never slot, timestamp, recent blockhash or SlotHashes | SOL-44 |

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Only when you cannot do a line without help, read the one card section (`sec-code`) or pack item it cites, not the whole file.
