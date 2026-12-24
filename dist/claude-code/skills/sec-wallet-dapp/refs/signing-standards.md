# Signing standards cheat sheet: what the signer checks, what the verifier verifies

Use with the signing items ([items-signing.md](items-signing.md), [items-non-evm-signing.md](items-non-evm-signing.md)) and the smart-wallet items ([items-aa-smart-wallets.md](items-aa-smart-wallets.md)). Each standard lists only the "points that must be verified"; field details follow the original standard.

> Note: rewritten in the pack author's words. Checked against the primary text on 2026-11-17: EIP-5792, EIP-7702, ERC-7677, ERC-7715, ERC-7730, EntryPoint v0.8 release notes, TON Connect `spec/connect.md` and `spec/rpc.md`, Telegram Mini App validation, Solana Actions, Aptos/Sui wallet-standard types. Other entries (EIP-191/712/2612/4361/1271/6492, Permit2, SEP-10/45/53, SIWS) were not re-checked verbatim; compare constants, prefix bytes and field order with the linked standard before implementing.

## EVM

### EIP-191 · `personal_sign`
- Format: `0x19 || "Ethereum Signed Message:\n" || len(message) || message`. The prefix ensures the signature cannot be used as a transaction.
- Signer: the message should be human-readable text; signing a 32-byte hex "message" is blind signing (WAL-17).
- `eth_sign` (no prefix, signs any 32 bytes, including transaction hashes) is deprecated: MetaMask MIP-3 specifies `-32601 Method not found`. Wallets reject it by default.
- Verifier: the server **rebuilds** the message itself before verifying; compare the recovered address with the claimed address (WAL-25); the message contains nonce, domain, chainId and expiry.

### EIP-712 · Structured signing
- Signer (wallet): display `domain.name / version / chainId / verifyingContract`, `primaryType` and all fields; block when `chainId` differs from the current chain (WAL-16).
- Verifier: use a constant domain (not request parameters); typehash matches the struct; contracts use OZ `EIP712` (see EVM-23, W3-29).

### ERC-7730 · Clear-signing descriptors (Draft)
- JSON files that tell a wallet how to render a contract call or EIP-712 message. Schema lines: 1.0.0 deprecated, 2.0.0 superseded, 2.1.0 active (alias `erc7730-v2.schema.json`), 3.0.0-next draft.
- Binding: `context.contract.deployments` (chainId + address, or a proxy to one), `contract.factory`, `eip712.domain` / `eip712.deployments` / `eip712.domainSeparator`. The wallet MUST check every constraint before using a descriptor and treat an unsupported MAJOR version as invalid.
- Registries must assume they will be attacked; external data (token metadata, ENS names) can be poisoned (WAL-79).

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

### ERC-4337 EntryPoint versions
- v0.7; v0.8 (`0x4337084d9e255ff0702461cf8895ce9e3b5ff108`): EIP-7702 support (userOp hash includes the delegation address, `eip7702Auth` in `eth_sendUserOperation`, `Simple7702Account`), ERC-712 userOp hash, factories must check `senderCreator`; v0.9 latest. Verify the address on the release page before use.
- ERC-7562: validation-phase rules (opcodes, storage, reputation) bundlers enforce.
- ERC-7677 paymaster web service: `pm_getPaymasterStubData`, `pm_getPaymasterData`; passed to wallets as the EIP-5792 `paymasterService` capability (`url`, `context`). Apps should give wallets a URL to their own backend proxy, which also decides what to sponsor; apps must not assume their paymaster is the one used.

### EIP-5792 · Wallet Call API (Final)
- Methods: `wallet_sendCalls` (`version`, `id`, `from`, `chainId`, `atomicRequired`, `calls[]` with `to`/`data`/`value`/`capabilities`, `capabilities`), `wallet_getCallsStatus` (100 pending, 200 confirmed, 400 off-chain failure, 500 reverted, 600 partially reverted), `wallet_showCallsStatus`, `wallet_getCapabilities`.
- Wallet: decode and show every call (WAL-78); batch ids unpredictable; no sensitive data in status; limit who can query capabilities.
- App: do not assume a batch landed in one transaction; check status and receipts.

### ERC-7715 · Execution permissions (Draft)
- Methods: `wallet_requestExecutionPermissions`, `wallet_revokeExecutionPermission`, `wallet_getSupportedExecutionPermissions`, `wallet_getGrantedExecutionPermissions`. Request items: `chainId`, optional `from`, `to` (the DApp's session account), `permission { type, isAdjustmentAllowed, data }`, optional `rules` (e.g. `expiry`). Requires ERC-4337 and ERC-7710.
- Wallet: show and enforce the permission on-chain; warn on broad types (WAL-53).

### EIP-7702 · EOA delegation (Final)
- Transaction type `0x04`; each `authorization_list` entry is `(chain_id, address, nonce, y_parity, r, s)`, signed over `keccak(0x05 || rlp([chain_id, address, nonce]))`; `chain_id = 0` means valid on any chain, so one signature can be replayed on every chain with 7702; delegation persists until replaced; delegating to `address(0)` clears it; the EOA private key still has full control.
- Detection: `eth_getCode(eoa)` returns exactly 23 bytes `0xef0100 || delegate` for a delegated account; check every chain the key has used.
- Wallet: do not expose arbitrary authorization signing to DApps; hardcode the one delegate the wallet supports; sign with the current chainId; clearly display the target contract and chain; show every call of batches a delegated account signs (WAL-78).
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
- Signed object: `sha256(0xffff || "ton-connect" || sha256(message))` (checked against `spec/connect.md`). Domains without a dot (e.g. `tonkeeper`) are reserved for native wallets and must not be accepted from DApps.
- Transactions: decode and validate `sendTransaction` `messages[].address/amount/payload` in the frontend; watch bounceable vs non-bounceable address formats.

### TON Connect `sendTransaction`, `signMessage`, `signData`
- `sendTransaction` payload: `valid_until` (wallet MUST reject after it), `network` (`-239` mainnet, `-3` testnet; on mismatch the wallet MUST alert and MUST NOT send), `from` (wallet MUST NOT let the user change the sender), exactly one of `messages`/`items`; addresses MUST be user-friendly (raw rejected) and the bounce flag comes from the address.
- `signMessage`: same payload, returns a signed internal message (`internalBoc`) without broadcasting; the wallet MUST warn that the DApp can submit it later.
- `signData`: `text` (shown verbatim), `binary` (MUST warn unknown content), `cell` (with TL-B `schema`; warn if unparsed). Text/binary signature: `Ed25519(sha256(0xffff || "ton-connect/sign-data/" || Address || AppDomain || Timestamp || Payload))` with `Payload = "txt"|"bin" || len || data`. Verifiers check domain, timestamp and the public key from stateInit as for ton_proof (WAL-76).

## Solana

### `signMessage`
- ed25519 signature over raw bytes with no standard prefix (wallets usually refuse to sign bytes that parse as a transaction). The verifier builds the message itself (with domain, nonce, expiry), verifies with the claimed public key and confirms that public key is the target account.

### Sign In With Solana (Wallet Standard `solana:signIn`)
- Input: `domain`, `address`, `statement`, `uri`, `version`, `chainId`, `nonce`, `issuedAt`, `expirationTime`, etc. (similar to SIWE); output: `account`, `signedMessage`, `signature`.
- Server: after `verifySignIn(input, output)` (`@solana/wallet-standard-util`), also check nonce single use and domain (WAL-21).

### Transaction signing
- Before `signTransaction`/`signAllTransactions`: show balance changes via `simulateTransaction`; validate fee payer, program ID allowlist, `recentBlockhash`; watch for `SetAuthority`, `Approve`, close-account and similar instructions (WAL-70).
- Durable nonce: first instruction `AdvanceNonceAccount`, `recentBlockhash` = nonce value; the signature stays valid until the nonce is advanced (WAL-71).
- SDK: `@solana/kit` replaces `@solana/web3.js` 1.x for new code.

### Solana Actions / Blinks
- Returned transaction is untrusted. Unsigned: client replaces `feePayer` with the request `account` and `recentBlockhash` with a fresh one. Partially signed: do not alter them, verify existing signatures (reject as malformed if invalid). Sign only for the request `account`; any other expected signer → reject as malicious. Show the action domain; auto-unfurl only registry-verified actions (WAL-74).

## Bitcoin

### PSBT (BIP-174/370) and wallet `signPsbt`
- Wallet APIs: Unisat `signPsbt(psbtHex, { autoFinalized, toSignInputs: [{ index, address | publicKey, sighashTypes, disableTweakSigner }] })` signs every input matching the current address when `toSignInputs` is omitted; Xverse sats-connect `signPsbt({ psbt, signInputs: { [address]: number[] }, broadcast })`.
- Signer: sign only listed inputs; show inputs, outputs, fee; default `SIGHASH_ALL`/`DEFAULT`; refuse `SIGHASH_SINGLE` without a matching output (legacy sighash becomes the constant 1, Bitcoin Core #35977/#35984); verify input amounts against the previous transaction; protect inscription/rune UTXOs (WAL-73).
- Login: BIP-322 with server nonce, domain and expiry.

## Telegram Mini Apps

### `initData` validation
- Server receives the raw `Telegram.WebApp.initData` string (never `initDataUnsafe`). Data-check-string: all fields except `hash`, sorted, `key=value`, joined with `\n`. `secret_key = HMAC_SHA256(key = "WebAppData", msg = bot_token)`; valid if `hex(HMAC_SHA256(key = secret_key, msg = data_check_string)) == hash` (constant-time compare). Check `auth_date` freshness.
- Third parties without the bot token verify the Ed25519 `signature` field over `"<bot_id>:WebAppData\n" + sorted fields` with Telegram's published public key (WAL-75).

## HTTP agent payments

### x402
- v2 header `PAYMENT-SIGNATURE` (v1 `X-PAYMENT`); requirements: `scheme`, `network` (CAIP-2, e.g. `eip155:8453`), `amount`, `asset`, `payTo`, `maxTimeoutSeconds`, `extra`; payload also names the `resource`.
- `exact` EVM verification: signature recovers to `from`; balance; amount and validity window (EIP-3009 `validAfter`/`validBefore`, Permit2 `deadline`) meet the requirements; token and network match; simulate settlement. Resource servers compare the payload with their own route config and settle before serving; record nonces/payment ids (WAL-81).

## Sui / Aptos (brief)
- Sui: `sui:signPersonalMessage` uses an intent prefix (PersonalMessage scope), separating it from the transaction signing domain; the server uses `verifyPersonalMessageSignature` from `@mysten/sui/verify` with the expected address. `sui:signMessage` and `sui:signTransactionBlock` are deprecated in favour of `sui:signPersonalMessage` and `sui:signTransaction`.
- Aptos: the `fullMessage` returned by `aptos:signMessage` contains the `APTOS` prefix and optional address/application/chainId plus the nonce; every output field except `signature` is the wallet's own claim, so the server checks that `fullMessage` contains the expected nonce and application (domain), then verifies over `fullMessage` with the account's current public key (the authentication key changes after key rotation). `aptos:signIn` (AIP-116) is the SIWE-style alternative (WAL-77).
- Both need a server nonce, domain and expiry, same as SIWE.

## References
- EIPs: https://eips.ethereum.org/ (191, 712, 1271, 2612, 4337, 4361, 5792, 6492, 7201, 7677, 7702, 7715, 7730); ERC-7562; EntryPoint releases https://github.com/eth-infinitism/account-abstraction/releases
- MetaMask MIP-3: https://github.com/MetaMask/metamask-improvement-proposals/blob/main/MIPs/mip-3.md
- Solana Actions: https://solana.com/docs/tools/actions ; durable nonces https://solana.com/docs/core/transactions/durable-nonces
- Telegram Mini Apps: https://core.telegram.org/bots/webapps
- x402: https://github.com/coinbase/x402 (`specs/`)
- Bitcoin: BIP-174, BIP-322; https://github.com/bitcoin/bitcoin/pull/35977
- Permit2: https://github.com/Uniswap/permit2
- Stellar SEPs: https://github.com/stellar/stellar-protocol/tree/master/ecosystem
- TON Connect: https://github.com/ton-blockchain/ton-connect (`spec/connect.md`, `spec/rpc.md`)
- Solana Wallet Standard: https://github.com/anza-xyz/wallet-standard
