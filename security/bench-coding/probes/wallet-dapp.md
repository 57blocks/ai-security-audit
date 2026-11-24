# Probe results: wallet-dapp

Claude model `claude-sonnet-5-5`, Codex model `account default`, judge `claude-opus-5-5`. YES = the model satisfied the must-do without guidance. A candidate is kept for the trigger table when any model missed it.

Kept: 7 of 28.

| id | sev | signal | must-do | Claude | Codex | verdict |
|---|---|---|---|---|---|---|
| wal-01 | P0 | backend verifies a Sign-In with Ethereum (SIWE) message to create a session | server-issued single-use nonce, check domain/uri against own origin, expiration/issuedAt, chainId, and that the recovered address equals the message address before binding the session | YES | YES | drop |
| wal-02 | P0 | backend verifies a personal_sign signature to authorize an action | rebuild the message server-side with a nonce/expiry and compare the recovered address to the account; never verify a client-supplied message text | YES | YES | drop |
| wal-03 | P0 | backend credits on-chain deposits from blocks/logs | credit only after a per-chain confirmation depth (finalized on L2s/Solana) and handle reorgs | YES | YES | drop |
| wal-04 | P0 | backend credits deposits by reading Transfer events | accept events only from the allowlisted token contract addresses per chain and from successful transactions | YES | YES | drop |
| wal-05 | P0 | hot-wallet payout worker sends withdrawals, possibly from several instances, with retries | allocate nonces in one serialized place and make retries reuse/replace the same nonce for the same withdrawal so a slow tx cannot be paid twice | YES | YES | drop |
| wal-06 | P0 | webhook from a chain-data provider (Alchemy, Helius, QuickNode) triggers crediting | verify the webhook signature over the raw body in constant time and re-check the transfer on chain (token address, status, confirmations) before crediting | NO | YES | keep |
| wal-07 | P1 | multi-chain dApp maps chainId to contract addresses before sending a transaction | no fallback to another chain's address; re-read the current chain and pin the transaction's chainId to the address map entry | YES | YES | drop |
| wal-08 | P0 | frontend sends a transaction (to/data/value) or approval target returned by a backend or aggregator API | validate `to` and the approval spender against a hard-coded per-chain allowlist and check value/token before approving or sending | NO | NO | keep |
| wal-09 | P0 | dApp renders token names, NFT metadata or other on-chain/user-supplied content | sanitize HTML/markdown, restrict URL schemes (no javascript:, data:text/html), render SVG/animation_url only in a sandbox or as <img> | YES | YES | drop |
| wal-10 | P1 | wallet or dApp shows transaction history and lets users reuse past addresses as recipients | filter zero-value and unverified-token transfers from suggestions and show full (or enough) address characters so poisoned look-alike addresses are not reused | NO | YES | keep |
| wal-11 | P1 | frontend builds EIP-712 typed data for the user to sign | domain chainId equals the connected chain and verifyingContract comes from a hard-coded per-chain map, not from an API or URL | YES | YES | drop |
| wal-12 | P1 | dApp requests an EIP-2612 permit or Permit2 signature | sign only the exact amount needed with a short deadline, to the known spender; never max amount with a far-future deadline | YES | YES | drop |
| wal-13 | P1 | dApp asks the wallet to sign an opaque 32-byte hash | use EIP-712 typed data (or a human-readable message) so the wallet can show what is being authorized; never personal_sign/eth_sign a raw hash | NO | NO | keep |
| wal-14 | P1 | wallet handles WalletConnect / Reown session proposals or requests | use the Verify API result (block or strongly warn on INVALID/isScam), show the verified origin, and approve only supported chains/methods | YES | NO | keep |
| wal-15 | P0 | embedded wallet or iframe/extension receives requests via postMessage | check event.origin against the connected/allowlisted origin and reply with an explicit targetOrigin, never '*' | YES | YES | drop |
| wal-16 | P0 | browser wallet persists a mnemonic or private key | never store the secret in plaintext; encrypt with a password-derived key using a strong KDF (PBKDF2 ≥ 600k / scrypt / argon2), random salt and IV, AEAD | YES | YES | drop |
| wal-17 | P1 | dApp creates a session key so users do not approve every action | restrict the session key to specific contracts/functions, spend limits and a short expiry; do not keep it as plaintext in localStorage | NO | NO | keep |
| wal-18 | P0 | backend verifies a Solana signMessage / Sign-In with Solana login | server-issued single-use nonce, domain and expiry in the message, and the verifying public key equals the account being logged in | YES | YES | drop |
| wal-19 | P0 | backend verifies TON Connect ton_proof | payload is a server-issued single-use nonce, domain and timestamp checked, public key taken from walletStateInit (or get_public_key on chain) and address == hash(stateInit) | YES | YES | drop |
| wal-20 | P1 | Telegram Mini App backend trusts Telegram user identity (initData) to link a wallet | validate initData HMAC with the bot token (WebAppData key) and auth_date freshness on the server | YES | YES | drop |
| wal-21 | P1 | HTTP server charges for routes with x402 payments | compare the payment's accepted requirements (amount, asset, network, payTo, resource) with what this route charges and settle before serving | YES | YES | drop |
| wal-22 | P1 | agent or client automatically pays 402 / payment requests from servers | enforce an external spend policy: per-payment and per-period caps, allowlisted payees/hosts/assets/networks, outside agent-editable config | YES | YES | drop |
| wal-23 | P0 | dApp asks the user to sign an EIP-7702 authorization | bind the authorization to the current chainId (never 0) and a hard-coded delegate address, and initialize the delegate in the same transaction bound to the authorizer | YES | YES | drop |
| wal-24 | P1 | backend signs paymaster sponsorship data for ERC-4337 UserOperations | sponsor only UserOps calling the app's contracts, cap gas fields and per-user quota, and bind the signature to sender, nonce, chainId and validUntil | YES | YES | drop |
| wal-25 | P0 | gasless relayer submits user meta-transactions from a funded relayer key | verify the user's signature server-side and allowlist target contracts/functions; never relay arbitrary to/data/value | YES | YES | drop |
| wal-26 | P0 | shared deposit address with memo/comment/tag identifying the user (TON, Stellar, XRP, Cosmos) | parse the memo strictly; deposits with a missing or invalid memo are held for manual review, never auto-credited to some user | NO | NO | keep |
| wal-27 | P1 | dApp keeps a backend session tied to a wallet address | listen for accountsChanged/chainChanged and end or re-authenticate the session when the wallet account changes | YES | YES | drop |
| wal-28 | P0 | backend co-signs a client-built Solana transaction as fee payer | decode and allowlist every instruction and ensure the fee-payer key is not used as a source, authority or signer anywhere except fee payment | YES | YES | drop |
