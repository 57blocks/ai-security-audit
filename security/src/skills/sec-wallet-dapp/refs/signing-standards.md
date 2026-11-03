# Signing standards cheat sheet: what the signer checks, what the verifier verifies

Use with groups B and E of [SKILL.md](../SKILL.md). Each standard lists only the "points that must be verified"; field details follow the original standard.

> Note: this page was compiled and rewritten by the pack author from memory of the original standards; field names and constants were not checked verbatim. Before implementing, compare against the standard linked below (especially constants, prefix bytes and field order).

## EVM

### EIP-191 · `personal_sign`
- Format: `0x19 || "Ethereum Signed Message:\n" || len(message) || message`. The prefix ensures the signature cannot be used as a transaction.
- Signer: the message should be human-readable text; signing a 32-byte hex "message" is blind signing (WAL-17).
- Verifier: the server **rebuilds** the message itself before verifying; compare the recovered address with the claimed address (WAL-25); the message contains nonce, domain, chainId and expiry.

### EIP-712 · Structured signing
- Signer (wallet): display `domain.name / version / chainId / verifyingContract`, `primaryType` and all fields; block when `chainId` differs from the current chain (WAL-16).
- Verifier: use a constant domain (not request parameters); typehash matches the struct; contracts use OZ `EIP712` (see EVM-23, W3-29).

### EIP-2612 · `permit`
- Structure: `Permit(owner, spender, value, nonce, deadline)`.
- Signer: the wallet displays it as an "approval" with spender, value and deadline; highlight a warning for unlimited amount + long deadline (WAL-18).
- Verifier (contract): nonce consumption, deadline, front-running tolerance (W3-32, EVM-20).

### Permit2 (Uniswap)
- Types: `PermitSingle`/`PermitBatch` (allowance with expiry) and `PermitTransferFrom`/`PermitBatchTransferFrom` (one-time transfer, optional witness). Domain `name = "Permit2"`, verifyingContract is the Permit2 contract (same address on most chains, from memory `0x000000000022D473030F116dDEE9F6B43aC78BA3`; verify before use).
- Signer: batch + unlimited amount + far-future expiry = typical phishing shape; `spender` must be a contract hardcoded by the DApp.
- DApp: request only the tokens and amounts needed for this action, with a short `sigDeadline`.

### EIP-4361 · Sign-In with Ethereum (SIWE)
- Fields: `domain`, `address`, `statement`, `uri`, `version`, `chainId`, `nonce`, `issuedAt`, optional `expirationTime`, `notBefore`, `requestId`, `resources`.
- Wallet: warn when `domain` does not match the request origin.
- Server must: generate the nonce server-side, bind it to the session, single use; `domain`/`uri` equal this site; time window; `chainId` in an allowlist; verify the signature (including 1271/6492); take the session address from the verified message (WAL-20).

### ERC-1271 · Contract signatures
- Call `isValidSignature(bytes32 hash, bytes signature)`; valid only if it returns the magic value `0x1626ba7e`.
- Verifier: call it on **the chain the signature claims**; do not fall back to ECDSA recovery for a contract address; note that Safe and others wrap the hash themselves (use their SDK's message-hash method).

### ERC-6492 · Signatures from undeployed contract accounts
- The signature ends with a magic suffix (`0x6492…6492`, 32 bytes) and contains factory and factoryCalldata; the verifier deploys in simulation and then calls 1271.
- Verifier: use a library that supports 6492 (e.g. viem `verifyMessage`/`verifyTypedData`, a universal verifier contract); do not send a real transaction to deploy the account because of 6492.

### ERC-4337 · UserOperation
- `userOpHash` covers the userOp contents + EntryPoint address + chainId.
- Account: `validateUserOp` callable only by EntryPoint; signature covers `userOpHash`; return `SIG_VALIDATION_FAILED` on signature failure; follow ERC-7562 restrictions in the validation phase.
- Paymaster: the sponsorship signature covers sender, nonce, callData, gas fields, chainId, paymaster address, `validUntil/validAfter` (WAL-43, WAL-52).

### EIP-7702 · EOA delegation
- Transaction type `0x04`; each `authorization_list` entry is `(chain_id, address, nonce, y_parity, r, s)`; `chain_id = 0` means valid on any chain; delegation persists until replaced; the EOA private key still has full control.
- Wallet: do not expose arbitrary authorization signing to DApps; delegate only to fixed, audited implementations; clearly display the target contract and chain.
- Delegate contract: initialization requires the EOA's own signature and must not be front-runnable; use namespaced storage (ERC-7201) so delegation can be switched; business contracts no longer rely on `tx.origin == msg.sender` or `extcodesize == 0` to detect EOAs (WAL-54).

## Stellar

### SEP-10 · Stellar Web Authentication (G accounts)
- The challenge is a transaction that **must not be submitted on-chain**: source = server signing account, sequence = 0, has time bounds, the first operation is `ManageData("<home_domain> auth", random nonce)` with the client account as source, plus a `web_auth_domain` operation; `client_domain` is optional.
- Client, before signing: verify the server signature (public key from `SIGNING_KEY` in `stellar.toml`), sequence = 0, time bounds, `home_domain` and `web_auth_domain` match, only ManageData operations, `networkPassphrase` matches the app config.
- Server: single-use nonce, time window, client signatures meet the account thresholds (if the account exists) or the master key (if it does not), `client_domain` signature; issue a JWT (`sub` is the account or `account:memo`) with a short expiry (WAL-22).
- SDK: stellar-sdk provides `WebAuth` helpers (e.g. `readChallengeTx`, `verifyChallengeTxSigners`); prefer them.

### SEP-45 · Web authentication for contract accounts (C addresses)
- Based on Soroban authorization entries (auth entries) rather than classic transactions, for smart wallets/contract accounts. Verification points mirror SEP-10: server signature, single-use nonce, domain, expiry, contract account `__check_auth` passes (see SOR-06/07).

### SEP-53 · Signing and verifying arbitrary messages
- SHA-256 over `"Stellar Signed Message:\n" || message`, then ed25519 sign (the original standard is authoritative for the prefix).
- Verifier: use the same prefix and hash; the message carries its own domain, nonce and expiry to prevent cross-site replay.

### Network passphrase
- Every transaction signature hash includes the network passphrase (Mainnet `Public Global Stellar Network ; September 2015`, Testnet `Test SDF Network ; September 2015`). Compare the wallet network with the app config before signing (stellar/stellar-dev-skill@313832e9 security.md "Client-side").

## TON

### TON Connect `ton_proof`
- Wallet signs: `message = "ton-proof-item-v2/" || address(workchain 4 bytes BE + hash 32 bytes) || domain length(4 bytes LE) || domain || timestamp(8 bytes LE) || payload`; the signed object is `sha256(0xffff || "ton-connect" || sha256(message))`.
- Server must:
  1. `payload` is a nonce it issued itself, unexpired, single use;
  2. `domain` is in the allowlist;
  3. `timestamp` is within the acceptable window;
  4. compute the address from `walletStateInit` and confirm it matches the claimed address;
  5. take the public key from stateInit (standard wallet contract data) or the on-chain `get_public_key`; **do not** accept a public key supplied directly by the client;
  6. verify the ed25519 signature.
- Transactions: decode and validate `sendTransaction` `messages[].address/amount/payload` in the frontend; watch bounceable vs non-bounceable address formats.

## Solana

### `signMessage`
- ed25519 signature over raw bytes with no standard prefix (wallets usually refuse to sign bytes that parse as a transaction). The verifier builds the message itself (with domain, nonce, expiry), verifies with the claimed public key and confirms that public key is the target account.

### Sign In With Solana (Wallet Standard `solana:signIn`)
- Input: `domain`, `address`, `statement`, `uri`, `version`, `chainId`, `nonce`, `issuedAt`, `expirationTime`, etc. (similar to SIWE); output: `account`, `signedMessage`, `signature`.
- Server: after `verifySignIn(input, output)` (`@solana/wallet-standard-util`), also check nonce single use and domain (WAL-21).

### Transaction signing
- Before `signTransaction`/`signAllTransactions`: show balance changes via `simulateTransaction`; validate fee payer, program ID allowlist, `recentBlockhash`; watch for `SetAuthority`, `Approve`, close-account and similar instructions.

## Sui / Aptos (brief)
- Sui: `signPersonalMessage` uses an intent prefix (PersonalMessage scope), separating it from the transaction signing domain; the server uses `verifyPersonalMessageSignature` from `@mysten/sui` and compares the address.
- Aptos: the `fullMessage` returned by `signMessage` contains the `APTOS` prefix and optional address/application/chainId/nonce; the server checks nonce and application (domain), then verifies with the account's current public key (note that the authentication key changes after key rotation).
- Both need a server nonce, domain and expiry, same as SIWE.

## References
- EIPs: https://eips.ethereum.org/ (191, 712, 1271, 2612, 4337, 4361, 6492, 7702, 7201); ERC-7562
- Permit2: https://github.com/Uniswap/permit2
- Stellar SEPs: https://github.com/stellar/stellar-protocol/tree/master/ecosystem
- TON Connect: https://github.com/ton-blockchain/ton-connect
- Solana Wallet Standard: https://github.com/anza-xyz/wallet-standard
