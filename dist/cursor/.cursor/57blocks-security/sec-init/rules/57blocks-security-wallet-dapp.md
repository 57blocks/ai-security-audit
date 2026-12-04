---
paths:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte}"
---
# 57blocks trigger table: wallets and dApps
When what you are building matches a signal, do the must-do.

| Signal | Must-do | Ref |
|---|---|---|
| A backend or aggregator API returns `to`, calldata or an approval spender the frontend will send | Check `to` and the spender against a hard-coded per-chain allowlist and check value and token before approving or sending | WAL-30, WAL-32 |
| Asking the wallet to sign | Use EIP-712 typed data or a readable message; never personal_sign or eth_sign an opaque hash | WAL-17, WAL-15 |
| Session keys so users skip approvals | Scope to specific contracts and functions, spend limits and a short expiry; never plaintext in localStorage | WAL-53 |
| A chain-data provider webhook (Alchemy, Helius, QuickNode) triggers crediting | Verify the signature over the raw body in constant time, then re-check the transfer on chain (token, status, confirmations) | WAL-49, WAL-47 |
| Backend credits on-chain deposits from blocks or logs | Credit at the finalized (or safe) block, or after a per-chain confirmation depth with finalized on L2s and Solana; store the block hash and reverse credits from blocks that were reorganized out | WAL-45 |
| Shared deposit address with memo/tag per user (TON, Stellar, XRP, Cosmos) | Parse the memo strictly; missing or invalid memo is held for review, never auto-credited | WAL-46 |
| Recent recipients or history offered for reuse | Hide zero-value and unverified-token transfers and show enough of the address to spot look-alikes | WAL-40 |
| Wallet handles WalletConnect / Reown proposals | Act on the Verify API result, show the verified origin, approve only supported chains and methods | WAL-27 |

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Only when you cannot do a line without help, read the one card section (`sec-code`) or pack item it cites, not the whole file.
