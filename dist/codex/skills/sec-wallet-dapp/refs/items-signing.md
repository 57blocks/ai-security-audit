# sec-wallet-dapp items: signing and authorization

Part of [sec-wallet-dapp](../SKILL.md). Its "Read first" section applies to every item here.

### WAL-15 Blind signing: signed content not decoded and displayed · default P1
- **What to look for**: the wallet shows calldata only as hex; typed data only as raw JSON; the content the DApp asks the user to sign has no readable business meaning; the hardware wallet shows only a hash.
- **Also check**: if the wallet or DApp ships ERC-7730 clear-signing descriptors, that each descriptor is bound to the deployed `chainId`+address (or EIP-712 domain) and validated per WAL-79; for Safe-style multisig, that the signer device shows the decoded transaction, not only `safeTxHash` (Bybit 2025, [incidents](incidents.md)). The fee is signed content too: a review screen that shows only "slow/medium/fast" while the fee rate comes from a remote estimate (Electrum, RPC, gas API) with no upper bound lets a malicious endpoint inflate it; show the absolute fee in coin and fiat and reject estimates above a sanity cap (Trail of Bits Kraken Wallet TOB-KMW-24 https://github.com/trailofbits/publications/blob/master/reviews/2024-1-kraken-mobile-wallet-securityreview.pdf).
- **How to confirm**: test UI display with an `approve`/`setApprovalForAll`/Safe `execTransaction`.
- **False positives**: known ABIs are decoded and unknown calldata triggers a strong warning.
- **Fix**: on the wallet side, decode via ABI/4byte + show asset changes from simulation; on the DApp side, prefer EIP-712 structured signing with readable field names; enable clear signing on hardware wallets.
- **Source**: affaan-m/ECC@b38be6a7 skills/security-review (No blind transaction signing); ERC-7730 (Draft; schema line 2.1.0 active, 1.0.0 deprecated) https://eips.ethereum.org/EIPS/eip-7730 ; Bybit incident in [incidents](incidents.md)

### WAL-16 EIP-712 domain not displayed or inconsistent with current chain/contract · default P1
- **What to look for**: the wallet does not show `domain.chainId`, `verifyingContract`, `name`; no warning when `domain.chainId` differs from the current network; the DApp builds typed data with `verifyingContract` from a URL/API instead of a hardcoded value.
- **How to confirm**: while the wallet is connected to chain A, request a signature over typed data with `chainId` for chain B.
- **False positives**: the wallet shows a blocking warning on mismatch.
- **Fix**: the wallet checks `domain.chainId === activeChainId`, displays `verifyingContract` and compares it against a known list; on the DApp side, take all domain fields from constants configured per chainId.
- **Source**: EIP-712; ERC-7730 `eip712.domain`/`eip712.deployments` binding (a descriptor applies only when the message domain matches); W3-29

### WAL-17 `eth_sign` / `personal_sign` over a raw hash · default P1
- **What to look for**: the DApp calls `eth_sign`; or asks the user to `personal_sign` a 32-byte hex (the user cannot know what it is); the wallet still supports `eth_sign`; the backend verifies exactly this kind of signature.
- **How to confirm**: search `eth_sign`, `signMessage({ message: { raw: … } })`, `signMessage(arrayify(hash))`.
- **False positives**: the original text behind the signed hash is shown in full in the UI and the backend accepts only the EIP-191 prefixed format (cannot be used as a transaction).
- **Fix**: switch to EIP-712 typed data or readable EIP-191 text; wallets reject `eth_sign` by default (MetaMask MIP-3 deprecates it and specifies `-32601 Method not found`); a DApp that still needs it is itself a finding.
- **Source**: EIP-191; MetaMask MIP-3 "Deprecation of eth_sign" (2024-05, status Accepted) https://github.com/MetaMask/metamask-improvement-proposals/blob/main/MIPs/mip-3.md

### WAL-18 Permit / Permit2 / setApprovalForAll phishing display · default P1
- **What to look for**: the wallet displays `Permit` (EIP-2612), Permit2 `PermitSingle/PermitBatch/PermitTransferFrom`, Seaport orders and similar signatures as "login"; spender, amount and expiry not shown; the DApp requests unlimited permit amounts with far-future deadlines.
- **Also check**: after EIP-7702, an already-delegated EOA can sign one batch that approves and transfers several assets; the wallet must show every call of that batch (WAL-78) and any 7702 authorization request (WAL-54). Example: a drainer batch from a delegated MetaMask account cost one victim about $146k on 2025-05-24, and the AngelFerno/Inferno kit added 7702 support ([incidents](incidents.md)).
- **How to confirm**: test wallet display with a Permit2 `PermitBatch` (multiple tokens, unlimited amounts).
- **False positives**: the wallet recognizes these types and shows an asset-approval warning.
- **Fix**: the wallet recognizes Permit-class `primaryType` and displays it as an "approval" with spender/amount/expiry; on the DApp side, permit amount = what this action needs, deadline <= 30 minutes, spender is a hardcoded contract.
- **Source**: EIP-2612; Uniswap Permit2 docs; EVM-20

### WAL-19 Unlimited approval by default · default P2
- **What to look for**: `approve(spender, maxUint256)` as the default; no revoke option after `setApprovalForAll(true)`; approvals to upgradeable contracts/EOAs.
- **How to confirm**: search `maxUint256|MaxUint256|2n \*\* 256n - 1n|type(uint256).max`.
- **False positives**: the user can actively choose "unlimited" in the UI and the default is the exact amount.
- **Fix**: default to the exact amount; provide a revoke entry point; prefer Permit2 approvals with expiry.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (deprecated contract approvals)

### WAL-20 Incomplete SIWE (EIP-4361) login verification · default P0
- **What to look for**: nonce generated by the client or reusable; server does not check `domain`/`uri`; does not check `expirationTime`/`issuedAt`; verifies the signature without comparing `address`; signs static text ("Sign in to X") for login; session not bound to the address after verification; no contract wallet support.
- **How to confirm**: replay an old signature; bring a signed message from site A to this site; change the `address` field.
- **False positives**: a mature library is used with all of the above checks enabled.
- **Fix**:
  ```ts
  import { parseSiweMessage } from 'viem/siwe';
  const nonce = await nonces.consume(req.session.id);          // server-issued, single use, short TTL
  const ok = await publicClient.verifySiweMessage({            // supports EOA / ERC-1271 / ERC-6492
    message, signature, domain: 'app.example.com', nonce, time: new Date() });
  if (!ok || !ALLOWED_CHAINS.has(parseSiweMessage(message).chainId!)) throw new Unauthorized();
  req.session.address = parseSiweMessage(message).address;    // address comes from the verified message
  ```
- **Source**: EIP-4361; affaan-m/ECC@b38be6a7 skills/security-review (wallet verification; this pack adds the nonce/domain requirements); see [signing-standards](signing-standards.md)

### WAL-21 Solana: signMessage / signIn verification and transaction simulation · default P0 (login) / P1 (transactions)
- **What to look for**: the backend verifies with `nacl.sign.detached.verify` but the message has no nonce/domain/expiry; the verifying public key comes from the request body and is not compared with the target account; `solana:signIn` output not compared field by field with the input the server issued; the backend builds a transaction for the user to sign but the frontend does not `simulateTransaction`; the wallet batch-signs `signAllTransactions` without showing each transaction.
- **How to confirm**: replay a signature; swap the server-built transaction for one transferring to the attacker and see whether the frontend notices.
- **False positives**: `@solana/wallet-standard-util` `verifySignIn` is used and domain/nonce are compared.
- **Also check**: new code uses `@solana/kit` (the successor to `@solana/web3.js` 1.x, which is in maintenance); check both APIs when grepping (`signTransactionMessageWithSigners`, `partiallySignTransactionMessageWithSigners`, `simulateTransaction` RPC). Authority changes, durable nonces, fee-payer co-signing and Blinks are covered by WAL-70–74.
- **Fix**: SIWS messages carry domain, nonce, issuedAt, expirationTime; check the nonce after `verifySignIn(input, output)`; `simulateTransaction` before signing and show SOL/SPL balance changes; reject transactions containing unknown programs.
- **Source**: Solana Wallet Standard `solana:signIn` (Phantom SIWS spec); anza-xyz/kit https://github.com/anza-xyz/kit ; affaan-m/ECC@b38be6a7 skills/security-review (Solana wallet verification)

### WAL-22 Stellar: SEP-10 / SEP-45 / SEP-53 and network passphrase · default P0
- **What to look for**: before signing a SEP-10 challenge the client does not verify: server signature, sequence = 0, time bounds, `home_domain`, `web_auth_domain`, operations are only ManageData; the server does not verify that client signatures meet the account thresholds, nonce single use, JWT expiry; `networkPassphrase` at signing time comes from the URL/wallet rather than app config; SEP-53 message verification omits the prefix.
- **How to confirm**: forge a challenge with sequence != 0 (it could be submitted as a real transaction); use a Testnet signature against a Mainnet service.
- **False positives**: the SDK's `WebAuth.readChallengeTx`/`verifyChallengeTxSigners` (or an equivalent) performs all the checks.
- **Fix**: verify the challenge with the stellar-sdk `WebAuth` helpers; before signing compare `getNetwork()` with the configured passphrase and reject on mismatch; contract accounts (C addresses) use SEP-45.
- **Source**: SEP-10, SEP-45, SEP-53; stellar/stellar-dev-skill@313832e9 skills/smart-contracts/security.md "Client-side" (network passphrase validated before signing) and skills/dapp/SKILL.md (Transaction UX Checklist)

### WAL-23 Incomplete TON Connect `ton_proof` verification · default P0
- **What to look for**: the backend does not verify that `payload` is a single-use nonce it issued; does not check `domain` or `timestamp` freshness; the public key comes from the client's claim instead of `walletStateInit`/on-chain `get_public_key`; does not verify address = `hash(stateInit)`.
- **How to confirm**: use someone else's public key + your own signature, or replay an old proof.
- **False positives**: the full verification logic of the official demo backend is used.
- **Fix**: implement the ton_proof steps from [signing-standards](signing-standards.md): nonce → domain → time → derive address from stateInit → public key → ed25519 verification.
- **Source**: TON Connect spec (ton_proof)

### WAL-24 Cross-chain / cross-network signature replay · default P1
- **What to look for**: login or business signature messages lack chainId / network passphrase / genesis; testnet signatures work on mainnet; the backend signer signs legacy transactions without EIP-155 chainId; multi-chain deployments share one signing service and one nonce space.
- **How to confirm**: submit a signature obtained on testnet to the mainnet API.
- **False positives**: the message contains a domain and mainnet/testnet use different domains.
- **Fix**: write the chain identifier explicitly into the message and verify it on the server; sign transactions with EIP-1559/155 types; isolate nonce storage per chain.
- **Source**: EIP-155; W3-29

### WAL-25 Backend signature-verification pitfalls (ecrecover class) · default P0
- **What to look for**: `recoverAddress`/`verifyMessage` returns some address that is **not** compared with the claimed address; comparison mistakes with lowercase/non-checksum strings; signature bytes used as the dedup key (malleability, EVM-22); `try { verify } catch { return true }`; the message being verified is supplied by the client rather than rebuilt by the server.
- **How to confirm**: sign with an arbitrary private key and claim the victim's address.
- **False positives**: none.
- **Fix**:
  ```ts
  const ok = await verifyMessage({ address: claimed, message: serverBuiltMessage, signature });
  if (!ok) throw new Unauthorized();               // viem compares the address internally
  // when recovering yourself: getAddress(recovered) === getAddress(claimed)
  ```
- **Source**: EVM-21/22; affaan-m/ECC@b38be6a7 skills/security-review

### WAL-26 No support for contract wallet signatures (ERC-1271 / EIP-6492) · default P2 (P0 when falling back to ECDSA wrongly lets requests through)
- **What to look for**: login/order verification supports only EOAs, so Safe and AA wallet users cannot log in or are forced to use the owner EOA; a custom 1271 implementation does not check the magic value `0x1626ba7e`; signatures from undeployed (counterfactual) smart accounts are not recognized; `isValidSignature` called on the wrong chain.
- **How to confirm**: log in with a Safe or a 4337 account (including an undeployed one).
- **False positives**: the business explicitly supports only EOAs and says so in the UI.
- **Fix**: use `publicClient.verifyMessage`/`verifyTypedData` (handles 1271 and 6492 automatically), with a client for the same chain the signature claims.
- **Source**: ERC-1271, ERC-6492; EVM-25

### WAL-27 Request origin display and WalletConnect verification · default P1
- **What to look for**: the DApp name/URL/icon shown by the wallet comes from metadata self-reported by the DApp; the Reown (formerly WalletConnect) Verify API result is not used: `verifyContext.verified.validation` is `VALID`, `INVALID` (domain differs from the one registered), `UNKNOWN`, plus `isScam: true` for flagged domains; `INVALID`/`isScam` shown as a soft notice or ignored; session proposals auto-approve all chains and methods; WalletKit/AppKit (the renamed WalletConnect SDKs) pinned to old `@walletconnect/*` versions without Verify.
- **How to confirm**: connect a DApp with forged metadata and see whether it is displayed as a well-known site.
- **False positives**: the displayed origin comes from the browser/transport layer and Verify results trigger warnings.
- **Fix**: the wallet displays the transport-layer origin; block on `isScam`, show a blocking mismatch screen on `INVALID`, label `UNKNOWN`; sessions approve only the namespaces and methods the request needs; on the DApp side, register the domain in the Reown dashboard and restrict the projectId to allowed domains.
- **Source**: Reown "Domain Verification" (Verify API states) https://docs.reown.com/appkit/domain-verification ; WalletConnect is now Reown https://reown.com/blog/walletconnect-is-now-reown ; MetaMask/eth-phishing-detect (link only)

### WAL-78 Batch calls shown incompletely (EIP-5792 `wallet_sendCalls`, 7702 and 4337 batches) · default P1 (P0 when the wallet shows only the first call or only a net summary)
- **What to look for**: wallet side: a `wallet_sendCalls` batch (or a 7702 `executeBatch`, ERC-4337 `executeBatch`, Safe `MultiSend`) rendered as one item, as the first call only, or as a net balance summary, so an `approve`/`setApprovalForAll`/`permit` hidden among harmless calls passes; per-call decoding missing; `atomicRequired: false` batches executed partially with no warning; DApp-supplied `paymasterService.url` (ERC-7677) called without treating it as untrusted, or its `context` shown as the sponsor; batch `id`s predictable; `wallet_getCallsStatus` or `wallet_getCapabilities` answered for any origin (fingerprinting, leaks of other sessions). DApp side: code assuming all calls landed together because `atomicRequired` was set, without checking status `200` and receipts.
- **How to confirm**: send `wallet_sendCalls` with `[harmlessCall, approve(attacker, max), harmlessCall]` and inspect the prompt; send a batch with `atomicRequired:false` and a reverting middle call and see what the user is told; query `wallet_getCallsStatus` with a guessed id from another origin.
- **False positives**: every call is decoded and listed with its target and value, approvals inside a batch get the same warning as standalone ones, and status/capability methods are scoped to the session origin.
- **Fix**: render each call (target, decoded function, value, approval effects) plus the simulated net result; apply the WAL-18 approval rules per call; treat paymaster URLs as untrusted input and never let them change the displayed calls; generate random batch ids; scope status and capability queries to the requesting origin; DApps check `wallet_getCallsStatus` codes (`200` confirmed, `600` partially reverted) and receipts before updating state.
- **Source**: EIP-5792 (Final) https://eips.ethereum.org/EIPS/eip-5792 (security considerations: unpredictable ids, no leaks in status, limit capability exposure); ERC-7677 https://eips.ethereum.org/EIPS/eip-7677 ; 7702 batch drainer 2025-05 in [incidents](incidents.md)

### WAL-79 Clear-signing metadata trusted without binding (ERC-7730 descriptors, selector databases, token labels) · default P1
- **What to look for**: function names resolved from a 4byte/selector database by selector alone (collisions let `transferFrom` pose as `claimRewards`); ERC-7730 descriptors fetched at runtime from an unpinned URL or registry branch; descriptor applied without checking `context.contract.deployments` (`chainId`+address), the factory binding, or `eip712.domain`/`eip712.deployments`; a descriptor version the wallet does not implement processed anyway; display labels, token symbols and decimals taken from the called contract or from the DApp; ENS names or address-book labels shown without the address.
- **How to confirm**: deploy a contract with a colliding selector or a descriptor whose deployments list another address, and check the prompt; serve a descriptor for chain A and sign on chain B.
- **False positives**: descriptors are bundled or pinned by hash, checked against chain+address before use, and unknown or unbound calls fall back to the raw-data warning of WAL-15.
- **Fix**: resolve selectors only together with a verified ABI for that chain+address; load ERC-7730 descriptors from a pinned, reviewed source, verify every binding constraint, and reject unsupported MAJOR versions; take token metadata from a curated list per chain; always show the raw target address next to any label.
- **Source**: ERC-7730 (Draft) https://eips.ethereum.org/EIPS/eip-7730 (binding rules; "any registry MUST assume it will be targeted"); registry https://github.com/ethereum/clear-signing-erc7730-registry ; ethereum.org clear-signing tutorial https://ethereum.org/developers/tutorials/clear-signing/

### WAL-80 Simulation result trusted as the final outcome (evasion, check-then-use) · default P1
- **What to look for**: the "expected changes" preview simulated against a different RPC, block or state than the one used for submission; the transaction re-built, re-fetched or re-quoted after simulation (new calldata, new route, new nonce) without a new simulation; a green "safe" label when simulation fails, times out or the simulator is unreachable; contracts that branch on `block.coinbase`, `block.number`, `block.timestamp`, `gasleft()`, `tx.gasprice` or a storage flag the attacker flips after the preview (evasion); upgradeable targets whose implementation can change between preview and inclusion; signatures (Permit, Solana durable nonce WAL-71, TON `signMessage` WAL-76) executed later than the simulated moment; simulation used as the only control on approvals.
- **How to confirm**: point the wallet at a contract that behaves honestly when `block.coinbase == 0` or when a flag is unset and drains otherwise; make the simulator fail and see what the UI shows; diff the simulated transaction object against the submitted one in code.
- **False positives**: the exact signed bytes are simulated against the latest block of the submission RPC, failures block or show a hard warning, and the decoded calls (WAL-15/78) are shown alongside the simulated balances.
- **Fix**: simulate the exact bytes to be signed, as late as possible, on the same chain state; show "simulation unavailable" as a warning, never as safe; flag unverified, recently deployed or upgradeable targets; keep approval and authority warnings independent of simulation; for delayed-execution signatures show that the outcome can differ.
- **Source**: research note N8; overlaps WAL-31 (missing simulation); simulation-evasion patterns in drainer kits (see 7702 and Permit rows in [incidents](incidents.md))

---

### WAL-85 Approval prompt renders requester-controlled text, markup and display flags · default P1 (P0 when a request parameter can hide or replace the signed payload)
- **What to look for**:
  - dApp-supplied strings (message, token name, simulation summary, header, account label) shown in a signing or connect dialog through a component that interprets markup: MetaMask Snaps `text()`/`panel()` (Markdown), `dangerouslySetInnerHTML`, native attributed strings; leading newlines, `**bold**`, Markdown links, bidi overrides (U+202E) and zero-width characters not stripped, so the requester draws fake "To:"/"Amount:" rows or pushes the real payload below a box that does not scroll.
  - Request fields that only the UI reads and that change what is shown (`displayMessage: false`, `hideDetails`, `skipSimulation`) honoured from the dApp.
  - Request parameters shown under a wallet label without validation: `personal_sign`'s address parameter rendered as "Contract address" while the message is signed with the active account whatever address was requested.
  - The prompt does not show the calling origin, or calls from a third-party sub-frame (an ad iframe inside a connected site) get the top frame's prompt and permissions.
- **How to confirm**: call `personal_sign`/`signMessage` with `"Hello\n\n\n…\nTo: 0xattacker"`, with Markdown and with `\u202E`, and screenshot the prompt; call `personal_sign` with an address that is not the active account; grep RPC handlers for request fields read only by the UI; call the method from a cross-origin iframe inside an allowed site.
- **False positives**: every requester string is rendered as escaped plain text with control and bidi characters shown or removed; no request field changes the display; requested addresses are checked against the signing account; the prompt shows the platform-supplied origin of the calling frame.
- **Fix**: render requester data with a plain-text component in a scrollable area labelled as coming from the site; mark control and bidi characters visibly; ignore display options from the request; reject a request whose address is not the account that would sign; take the origin from the platform (`sender.origin`, Snaps `origin`) and refuse or separately label sub-frame calls.
- **Source**: Doyensec Brave Wallet BRA-Q322-7 https://doyensec.com/resources/Doyensec_BraveWallet_TestingReport_Q32022_AfterRetest.pdf ; Consensys Diligence Solflare Snaps 4.1, 4.2 https://diligence.consensys.io/audits/2023/08/solflare-metamask-snaps-solflare-sui-aptos/solflare-wallet-snaps-audit-2023-08-final.pdf ; Cure53 TUU-03-001 https://cure53.de/pentest-report_hedera-snap.pdf ; Cure53 TUU-01-002 https://cure53.de/pentest-report_tuum-snap.pdf ; Cure53 KYR-01-004 https://cure53.de/pentest-report_kyraview-stellar-snap.pdf ; Trail of Bits Kraken Wallet in-app browser TOB-KIAB-7 https://github.com/trailofbits/publications/blob/master/reviews/2024-11-kraken-wallet-in-app-browser-securityreview.pdf ; origin display in WAL-27, in-app browser bridge in WAL-57
