---
name: sec-wallet-dapp
description: >-
  Security knowledge pack for wallets / DApp frontends / Web3 backends. Load when the project depends on wagmi, viem, ethers, web3.js, @solana/web3.js, @solana/wallet-adapter, @stellar/stellar-sdk, stellar-wallets-kit, freighter, @mysten/dapp-kit, @aptos-labs/wallet-adapter, @tonconnect, WalletConnect, bip39, hdkey, or when code handles mnemonics/private keys, signing and approvals, SIWE login, relayers/paymasters, deposit crediting and withdrawals, or account abstraction.
user-invocable: false
---

# sec-wallet-dapp: wallets, signing, DApp frontends and Web3 backends

## Scope
Coding and auditing of wallet apps (browser extensions, mobile, web/embedded wallets), wallet-connected DApp frontends, signing and login flows, and Web3 backends such as relayers / indexers / deposits and withdrawals / key custody. Contract issues themselves are covered by `sec-web3-*`.

## Read first
- Severity definitions: [severity.md](../sec-core/severity.md). Private key/mnemonic leak or directly draining user funds = P0; **private key/funds issues are at least P1**.
- General Web issues are not repeated here; reference them directly: XSS [WEB-29/30](../sec-web/SKILL.md), `postMessage` [WEB-32](../sec-web/SKILL.md), secrets in the frontend bundle [WEB-33](../sec-web/SKILL.md), hardcoded secrets WEB-42, callback signature verification WEB-50, race conditions WEB-49, idempotency WEB-51, dependency supply chain WEB-55, PII in logs WEB-56.
- Contract-side signing rules (nonce, domain separation, parameter binding, expiry): [sec-web3-common](../sec-web3-common/SKILL.md) W3-28–32; deployment keys W3-48; prices W3-11/12; confused deputy W3-06. EVM details: `sec-web3-evm` EVM-20 (permit), EVM-21/22 (ecrecover), EVM-25 (ERC-1271). Soroban custom accounts: `sec-web3-soroban` SOR-06/07.
- What to verify for each signing standard: [refs/signing-standards.md](refs/signing-standards.md); historical incidents and lessons: [refs/incidents.md](refs/incidents.md).
- For native mobile storage/jailbreak/certificate pinning details, also load `sec-mobile` (if present).

## Hard defaults when writing code (AI-generated code must follow these)
1. Private keys/mnemonics **never** go into: `localStorage`/`sessionStorage`/plain files/plaintext database/logs/analytics/error reporting/URLs/frontend env vars/git.
2. Use only CSPRNG for randomness (`crypto.getRandomValues`, `crypto.randomBytes`, the library's own `generateMnemonic`), never `Math.random`, timestamps or user-passphrase derivation.
3. Before signing, show the user the **decoded** content: chain, contract, function, amount, recipient/spender, expiry; never request a signature over a raw hash.
4. Login signatures (SIWE / SIWS / SEP-10 / ton_proof) always: server-generated single-use nonce + verify domain + verify time + verify the recovered address matches the claimed address.
5. Hardcode contract addresses, token lists and chain config per `chainId` in code; re-read the current chain and account and compare them before sending a transaction.
6. Backend crediting accepts only: allowlisted contract/asset + successful transaction + required confirmation depth + re-check against your own node; withdrawals go through limits, allowlist, review and idempotency.
7. Approvals default to the amount needed, not `MaxUint256`; relayers/paymasters sponsor only allowlisted targets and functions.

---

## Checklist

### A. Keys and mnemonics

### WAL-01 Insufficient entropy when generating mnemonics/private keys · default P0
- **What to look for**: `Math.random`, `Date.now()`, custom seeds/PRNGs (`seedrandom`), `keccak256` of a user passphrase used as the private key (brain wallet), truncated entropy (e.g. a 32-bit seed expanded to 256 bits), hand-written BIP39 wordlist mapping, vanity-address generators.
- **How to confirm**: trace the entropy source of `generateMnemonic`/`Wallet.createRandom`/`Keypair.generate`; check whether a custom `rng` parameter is passed.
- **False positives**: fixed seeds used only in unit tests, with no reachable production path.
- **Fix**:
  ```ts
  import { generateMnemonic } from '@scure/bip39';
  import { wordlist } from '@scure/bip39/wordlists/english';
  const mnemonic = generateMnemonic(wordlist, 256); // uses crypto.getRandomValues internally
  ```
- **Source**: BIP-39; CWE-338; Profanity/Milk Sad incidents in [incidents](refs/incidents.md)

### WAL-02 Private key/mnemonic stored in plaintext in browser or ordinary client storage · default P0
- **What to look for**: `localStorage.setItem('mnemonic', …)`, plaintext in IndexedDB/`chrome.storage.local`, React Native `AsyncStorage`, Android `SharedPreferences`, `UserDefaults`, plaintext Electron JSON, Redux persist persisting state that contains private keys.
- **How to confirm**: search globally for the intersection of `privateKey|mnemonic|seed|secretKey` with `setItem|persist|writeFile`; read storage directly on the device/browser.
- **False positives**: what is stored is a keystore encrypted with a strong KDF + user passphrase, and the passphrase is not stored alongside it (still check the KDF parameters per WAL-03).
- **Fix**: web wallets store only an encrypted keystore (scrypt/Argon2 + user passphrase) and keep the key only in memory after unlock; mobile uses the system secure storage from WAL-03. Any XSS can read `localStorage` ([WEB-29](../sec-web/SKILL.md)).
- **Source**: OWASP MASVS-STORAGE; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md (browser storage trust)

### WAL-03 Mobile/desktop not using system secure storage, or weak local encryption · default P1
- **What to look for**: not using iOS Keychain (`kSecAttrAccessibleWhenUnlockedThisDeviceOnly`)/Android Keystore (StrongBox/TEE); encryption key stored with the ciphertext; a 4–6 digit PIN used directly as the AES key; low PBKDF2 iteration count; no auto-lock; no limit on unlock attempts; iCloud/ADB backups allowed to include wallet files.
- **How to confirm**: check the keychain accessibility level and `allowBackup`; check KDF parameters; export app data on a jailbroken/rooted device.
- **False positives**: the key is generated in secure hardware, is non-exportable and is used only for signing (e.g. Secure Enclave P-256 for passkey smart wallets).
- **Fix**:
  ```ts
  await Keychain.setGenericPassword('wallet', encSeed, {
    accessible: Keychain.ACCESSIBLE.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
    accessControl: Keychain.ACCESS_CONTROL.BIOMETRY_CURRENT_SET,
  });
  ```
  Derive from the passphrase with scrypt (N>=2^17) or Argon2id; Android `android:allowBackup="false"`; auto-lock after N idle minutes.
- **Source**: OWASP MASVS-STORAGE/MASVS-CRYPTO (referenced only); Atomic Wallet incident in [incidents](refs/incidents.md)

### WAL-04 Backend hot-wallet private key not in KMS/HSM/MPC · default P0
- **What to look for**: relayer/withdrawal/sweeping services read the private key in plaintext from `.env`, config files, the database or a K8s Secret and sign inside the app process; several services share one private key; private key in CI variables.
- **How to confirm**: search `PRIVATE_KEY|MNEMONIC|privateKeyToAccount|new Wallet(`; check how the deployment manifest injects it.
- **False positives**: worthless keys such as a testnet faucet (still must not be committed, see WAL-12).
- **Fix**: sign with KMS (e.g. AWS KMS `ECC_SECG_P256K1`), HSM or an MPC custody service, with the app holding only invoke permission; IAM grants `kms:Sign` only to the signing service.
  ```ts
  const account = toAccount({ address, async signTransaction(tx) { return kmsSign(serializeTransaction(tx)); }, /* … */ });
  ```
- **Source**: W3-48 (deployment keys); mukul975/Anthropic-Cybersecurity-Skills@54a79883 skills/implementing-secrets-management-with-vault (centralized custody, minimal policy approach)

### WAL-05 Private key resident in memory long-term and serializable · default P2
- **What to look for**: private key in a global store (Redux/Zustand/Vuex) exportable via devtools or persist; `JSON.stringify(wallet)`; extension wallet keeps the private key in a content script or page context; never cleared after unlock.
- **How to confirm**: open Redux devtools/React devtools and inspect state; review the store structure.
- **False positives**: only addresses and public keys are stored.
- **Fix**: encapsulate signing in a separate module/background/service worker that exposes only `sign(payload)`; null out references on lock; prefer WebCrypto non-extractable keys (`extractable:false`) or hardware wallets.
- **Source**: CWE-316; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md

### WAL-06 Logs / analytics / crash reporting leak keys · default P0
- **What to look for**: `console.log(mnemonic)`; Sentry/Bugsnag breadcrumbs capture state or input fields containing the mnemonic; error objects carry `wallet`/`signer`; analytics collect form values; backend logs print the raw body of signing requests (containing private keys or API secrets).
- **How to confirm**: search logging call arguments; check Sentry `beforeSend`/`beforeBreadcrumb` and session replay config (whether mnemonic screens are recorded).
- **False positives**: only addresses and transaction hashes are logged.
- **Fix**: disable session replay and input capture on mnemonic/private key screens; Sentry `beforeSend` deletes suspicious fields and masks BIP39 word sequences; apply redaction uniformly at the logging layer.
- **Source**: WEB-56; Slope wallet incident (from memory, see [incidents](refs/incidents.md))

### WAL-07 Clipboard: copying mnemonics and pasting addresses · default P2
- **What to look for**: a "copy" button for mnemonic/private key that never clears the clipboard; after pasting a recipient address the full address is not shown for review (clipboard-hijacking malware replaces addresses).
- **How to confirm**: check the copy implementation and timeout clearing; check whether the UI shows the full address after paste.
- **False positives**: only public addresses are copied.
- **Fix**: no copy for mnemonics by default; when copying is required, mark it sensitive and clear after 60 seconds (Android 13+ `ClipDescription.EXTRA_IS_SENSITIVE`, iOS `UIPasteboard` `localOnly`+`expirationDate`); after pasting an address, show it in full and ask the user to compare.
- **Source**: OWASP MASVS-PLATFORM (referenced only)

### WAL-08 Screenshots, screen recording, background snapshots and keyboard caching · default P2
- **What to look for**: mnemonic display/input screens do not block screenshots; iOS background snapshot contains the mnemonic; input fields have autocorrect, spell check or third-party keyboard learning enabled; web input `autocomplete` not turned off.
- **How to confirm**: take a screenshot on the mnemonic screen, background the app and inspect the multitasking preview.
- **False positives**: none.
- **Fix**: Android `FLAG_SECURE`, RN `expo-screen-capture`; overlay a mask on iOS when entering background; inputs `secureTextEntry`, `autoCorrect={false}`, `spellCheck={false}`, `autoComplete="off"`.
- **Source**: OWASP MASVS-PLATFORM / MASVS-STORAGE (referenced only)

### WAL-09 Insecure backup / export flow · default P1
- **What to look for**: exporting the private key/mnemonic does not require re-authentication; cloud backup (iCloud/Google Drive) uploads plaintext or weak-passphrase encryption; wallet creation skips mnemonic confirmation; the export interface can be called by a DApp or page script.
- **How to confirm**: walk through the export flow; check cloud backup encryption parameters.
- **False positives**: MPC/passkey wallets have no single exportable private key (still check the recovery flow).
- **Fix**: re-enter passphrase + biometrics before export; cloud backup uses a separate backup passphrase + Argon2id with client-side encryption; export capability is never exposed to any dApp RPC.
- **Source**: BIP-39; OWASP MASVS-AUTH (referenced only)

### WAL-10 Hot wallet with no limits and no hot/cold separation · default P1
- **What to look for**: all assets in a single server-side hot wallet; no per-transaction/daily limit; no automatic sweep to a cold wallet/multisig; an AI agent or bot directly controls the main funds wallet.
- **How to confirm**: check balance thresholds and sweep logic in the withdrawal/signing service; check the share of on-chain balance held in the hot wallet.
- **False positives**: gas wallets with very small balances.
- **Fix**: keep only N hours of liquidity in the hot wallet and sweep the excess to a multisig cold wallet automatically; enforce per-transaction/daily limits inside the signing service (independent of the caller); agents use a separate limited wallet.
- **Source**: affaan-m/ECC@b38be6a7 skills/llm-trading-agent-security (hard spend limits, wallet isolation)

### WAL-11 No key rotation or leak response · default P2
- **What to look for**: signing keys/relayer keys/API signing keys have no versioning or rotation process; the signer address in the contract cannot be changed; after a leak there is no way to pause, migrate assets or invalidate old signatures.
- **How to confirm**: ask "what happens if this key leaks", and check whether code and contracts support it.
- **False positives**: none.
- **Fix**: the contract signer can be changed by a multisig and old epochs invalidated (W3-31); backend keys carry a `kid`; prepare a runbook: pause → rotate → sweep → notify.
- **Source**: W3-31, W3-48; NIST SP 800-57 (referenced only)

### WAL-12 Test private keys or default mnemonics committed or used on mainnet · default P0 (when funds or production use are involved)
- **What to look for**: `.env`, `hardhat.config` or fixtures in the repo contain private keys/mnemonics; the Hardhat/Anvil default mnemonic `test test … junk` or its derived addresses configured as production owner/relayer; private keys from example code copied into production config.
- **How to confirm**: `gitleaks git -v .` (with the custom rules in the README); compare addresses in production config against the Anvil/Hardhat default accounts.
- **False positives**: public local-development default accounts used only on localhost.
- **Fix**: inject test keys from the environment and add them to `.gitignore`; CI checks that the production owner address is not in the list of known default accounts; treat a leaked key as compromised and migrate assets immediately.
- **Source**: WEB-42; W3-48

### WAL-13 Private key/signing key in frontend environment variables · default P0
- **What to look for**: `NEXT_PUBLIC_PRIVATE_KEY`, `VITE_RELAYER_KEY`, `REACT_APP_MNEMONIC`, `EXPO_PUBLIC_*`; the frontend uses a server private key to "sign on behalf" (e.g. mint allowlist signatures, gasless signatures).
- **How to confirm**: `grep -rE "0x[0-9a-fA-F]{64}" .next/static dist build`, then manually exclude hashes.
- **False positives**: public addresses, contract ABIs, public RPC URLs.
- **Fix**: do all signing on the backend or in KMS, the frontend only receives the signature; rotate exposed keys immediately and migrate assets.
- **Source**: [WEB-33](../sec-web/SKILL.md); CWE-798

### WAL-14 Message boundary of extension / embedded wallets · default P0
- **What to look for**: an extension wallet content script forwards page messages straight to background for execution (`eth_sign`, private key export, `wallet_*`) without per-site authorization by `sender.origin`; overly broad `externally_connectable`; an embedded wallet iframe's `postMessage` does not check `event.origin`; the request origin is taken from an `origin` field in the message body.
- **How to confirm**: send forged RPC messages from an arbitrary page and see whether accounts or signatures can be obtained without authorization.
- **False positives**: the origin is supplied by the browser (`runtime.MessageSender.origin`) and per-site authorization is persisted.
- **Fix**: take the origin only from browser-supplied values; never expose sensitive methods (export, settings changes) to pages; match `postMessage` origins exactly ([WEB-32](../sec-web/SKILL.md)).
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md (postMessage origin, extension trust); EIP-1193

---

### B. Signing and authorization

### WAL-15 Blind signing: signed content not decoded and displayed · default P1
- **What to look for**: the wallet shows calldata only as hex; typed data only as raw JSON; the content the DApp asks the user to sign has no readable business meaning; the hardware wallet shows only a hash.
- **How to confirm**: test UI display with an `approve`/`setApprovalForAll`/Safe `execTransaction`.
- **False positives**: known ABIs are decoded and unknown calldata triggers a strong warning.
- **Fix**: on the wallet side, decode via ABI/4byte + show asset changes from simulation; on the DApp side, prefer EIP-712 structured signing with readable field names; enable clear signing on hardware wallets.
- **Source**: affaan-m/ECC@b38be6a7 skills/security-review (No blind transaction signing); Bybit incident in [incidents](refs/incidents.md)

### WAL-16 EIP-712 domain not displayed or inconsistent with current chain/contract · default P1
- **What to look for**: the wallet does not show `domain.chainId`, `verifyingContract`, `name`; no warning when `domain.chainId` differs from the current network; the DApp builds typed data with `verifyingContract` from a URL/API instead of a hardcoded value.
- **How to confirm**: while the wallet is connected to chain A, request a signature over typed data with `chainId` for chain B.
- **False positives**: the wallet shows a blocking warning on mismatch.
- **Fix**: the wallet checks `domain.chainId === activeChainId`, displays `verifyingContract` and compares it against a known list; on the DApp side, take all domain fields from constants configured per chainId.
- **Source**: EIP-712; W3-29

### WAL-17 `eth_sign` / `personal_sign` over a raw hash · default P1
- **What to look for**: the DApp calls `eth_sign`; or asks the user to `personal_sign` a 32-byte hex (the user cannot know what it is); the wallet still supports `eth_sign`; the backend verifies exactly this kind of signature.
- **How to confirm**: search `eth_sign`, `signMessage({ message: { raw: … } })`, `signMessage(arrayify(hash))`.
- **False positives**: the original text behind the signed hash is shown in full in the UI and the backend accepts only the EIP-191 prefixed format (cannot be used as a transaction).
- **Fix**: switch to EIP-712 typed data or readable EIP-191 text; disable `eth_sign` in the wallet.
- **Source**: EIP-191; MetaMask docs (eth_sign disabled by default)

### WAL-18 Permit / Permit2 / setApprovalForAll phishing display · default P1
- **What to look for**: the wallet displays `Permit` (EIP-2612), Permit2 `PermitSingle/PermitBatch/PermitTransferFrom`, Seaport orders and similar signatures as "login"; spender, amount and expiry not shown; the DApp requests unlimited permit amounts with far-future deadlines.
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
- **Source**: EIP-4361; affaan-m/ECC@b38be6a7 skills/security-review (wallet verification; this pack adds the nonce/domain requirements); see [signing-standards](refs/signing-standards.md)

### WAL-21 Solana: signMessage / signIn verification and transaction simulation · default P0 (login) / P1 (transactions)
- **What to look for**: the backend verifies with `nacl.sign.detached.verify` but the message has no nonce/domain/expiry; the verifying public key comes from the request body and is not compared with the target account; `solana:signIn` output not compared field by field with the input the server issued; the backend builds a transaction for the user to sign but the frontend does not `simulateTransaction`; the wallet batch-signs `signAllTransactions` without showing each transaction.
- **How to confirm**: replay a signature; swap the server-built transaction for one transferring to the attacker and see whether the frontend notices.
- **False positives**: `@solana/wallet-standard-util` `verifySignIn` is used and domain/nonce are compared.
- **Fix**: SIWS messages carry domain, nonce, issuedAt, expirationTime; check the nonce after `verifySignIn(input, output)`; `simulateTransaction` before signing and show SOL/SPL balance changes; reject transactions containing unknown programs.
- **Source**: Solana Wallet Standard `solana:signIn` (Phantom SIWS spec); affaan-m/ECC@b38be6a7 skills/security-review (Solana wallet verification)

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
- **Fix**: implement the ton_proof steps from [signing-standards](refs/signing-standards.md): nonce → domain → time → derive address from stateInit → public key → ed25519 verification.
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
- **What to look for**: the DApp name/URL/icon shown by the wallet comes from metadata self-reported by the DApp; the WalletConnect Verify API result (`verified`/`invalid`/`isScam`) is not used; session proposals auto-approve all chains and methods.
- **How to confirm**: connect a DApp with forged metadata and see whether it is displayed as a well-known site.
- **False positives**: the displayed origin comes from the browser/transport layer and Verify results trigger warnings.
- **Fix**: the wallet displays the transport-layer origin; block when Verify returns invalid/scam; sessions approve only the namespaces and methods the request needs; on the DApp side, restrict the WalletConnect projectId to allowed domains.
- **Source**: WalletConnect (Reown) Verify API docs; MetaMask/eth-phishing-detect (link only)

---

### C. DApp frontend

### WAL-28 Trusting cached wallet account and chain state · default P1
- **What to look for**: `address`/`chainId` recorded at connect time and never updated; no listener for `accountsChanged`/`chainChanged`; the current chain is not re-read before sending; the `address` returned by the wallet used directly as backend identity (no SIWE).
- **How to confirm**: after connecting, switch account or network in the wallet, then click "Submit".
- **False positives**: wagmi `useAccount`/`useChainId` reactive state, with a `switchChain` check before sending.
- **Fix**:
  ```ts
  const { chainId } = getAccount(config);
  if (chainId !== TARGET.id) await switchChain(config, { chainId: TARGET.id });
  await writeContract(config, { ...req, chainId: TARGET.id }); // wagmi asserts the chain matches
  ```
- **Source**: EIP-1193; stellar/stellar-dev-skill@313832e9 skills/dapp/SKILL.md (network mismatch handling)

### WAL-29 Missing network switching and per-chain address mapping · default P1
- **What to look for**: `ADDRESSES[chainId] ?? ADDRESSES[1]` falls back to a default chain; L2/testnet addresses mixed up; the same contract address on another chain may have been deployed by someone else (CREATE addresses are predictable).
- **How to confirm**: switch to an unsupported chain and see whether the DApp still allows sending.
- **False positives**: interaction is disabled outright on unsupported chains.
- **Fix**: `const addr = ADDRESSES[chainId]; if (!addr) throw new UnsupportedChain()`; type the address table `as const`.
- **Source**: EIP-155; compiled by this pack

### WAL-30 Transaction parameters decided only by the frontend and tamperable · default P1
- **What to look for**: `amount`/`recipient`/`slippage`/`minOut`/`deadline` read from URL query, `localStorage`, postMessage; the backend builds a transaction (e.g. a swap routing API returns calldata) and the frontend sends it to the wallet without checking `to`/`value`/`minOut`; conversely, the backend blindly signs parameters submitted by the frontend.
- **How to confirm**: change URL parameters or intercept the routing API response and inspect the final signing request.
- **False positives**: the wallet simulates and displays, and key fields come from hardcoded values.
- **Fix**: the frontend decodes backend-returned calldata and asserts `to ∈ allowlist`, `recipient === account`, `minOut >= quote*(1-slippageMax)`; hardcode a slippage cap (e.g. <= 5%).
- **Source**: W3-33/34; WEB-48

### WAL-31 No simulation and no asset-change display before sending · default P2
- **What to look for**: direct `writeContract`/`sendTransaction` without `simulateContract`; Solana without `simulateTransaction`; Stellar/Soroban submitted without simulating first; no readable error on failure.
- **How to confirm**: inspect the call chain before submission.
- **False positives**: the wallet already simulates (the DApp should still validate key outputs itself).
- **Fix**: `const { request } = await simulateContract(config, args); await writeContract(config, request);`; show the expected received amount and approval changes.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md "Client-side" (simulated before submission); affaan-m/ECC@b38be6a7 llm-trading-agent-security (simulate before sending)

### WAL-32 Contract addresses / token lists / routing config from untrusted sources · default P0
- **What to look for**: `?contract=0x…`, `?spender=`, `?router=`; contract addresses editable in a CMS/admin panel; unsigned remote token lists; a `spender` returned by an API used directly in `approve`.
- **How to confirm**: modify parameters/CMS fields and see whether the approval target changes.
- **False positives**: display-only, with interaction addresses coming from code constants.
- **Fix**: make interaction addresses per-chainId constants in code, changed only through code review; use remote lists only for display and intersect them with the allowlist.
- **Source**: W3-43 (same issue on the contract side); stellar/stellar-dev-skill@313832e9 security.md (contract addresses verified against known deployments)

### WAL-33 Security decisions based on a single trusted RPC · default P2 (P0 when backend crediting depends on it, see WAL-45/47)
- **What to look for**: users may set a custom RPC and its results drive "safe" displays; the backend credits deposits based on a free public RPC; simulation, balances and allowances come from one provider only; the `chainId` returned by the RPC is not checked.
- **How to confirm**: tamper with RPC responses through a proxy and observe UI/backend behavior.
- **False positives**: display-only with a clear notice.
- **Fix**: base security decisions on a self-hosted node or cross-check across multiple providers; check `eth_chainId`/genesis at startup; backend RPC over TLS without trusting HTTP redirects.
- **Source**: compiled by this pack; cloudflare/security-audit-skill@c1c8a8c1 SUPPLY-CHAIN-AND-RELEASE.md (root-of-trust approach)

### WAL-34 RPC / indexing API keys exposed in the frontend · default P2
- **What to look for**: paid Alchemy/Infura/Helius/QuickNode keys in `NEXT_PUBLIC_*` with no origin domain, contract or method allowlist; the exposed key is a write/admin key (e.g. a webhook management token).
- **How to confirm**: inspect the bundle; send requests with the key from another domain.
- **False positives**: the provider has a domain allowlist + quota set.
- **Fix**: set an allowlist and quota on frontend keys; route sensitive/paid calls through a rate-limited backend proxy; keep management tokens server-side only.
- **Source**: [WEB-33](../sec-web/SKILL.md), WEB-54

### WAL-35 Frontend dependency supply chain (poisoned wallet libraries) · default P1 (P0 when a known malicious version is in the lockfile)
- **What to look for**: wallet connection libraries (wallet SDK, connect kit, web3modal, etc.) with `^`/`latest` version ranges; `@latest` loaded dynamically from a CDN at runtime (the cause of the Ledger connect-kit incident); no lockfile or CI uses `npm install`; dependencies with `postinstall` that can reach build-machine secrets.
- **How to confirm**: `osv-scanner scan source -r .` (reports `MAL-` malicious-package advisories); `npm query ':attr(scripts, [postinstall])'`; search for dynamic `import()` of `cdn.jsdelivr|unpkg`.
- **False positives**: exact versions + lockfile + reviewed upgrades.
- **Fix**: pin wallet-related dependencies exactly and review the diff on upgrade; CI `npm ci --ignore-scripts` (allowlist when necessary); forbid loading remote scripts at runtime; monitor build artifact hashes.
- **Source**: WEB-55; mukul975/Anthropic-Cybersecurity-Skills@54a79883 detecting-malicious-npm-packages (install-script and obfuscation heuristics); Ledger connect-kit incident in [incidents](refs/incidents.md)

### WAL-36 Third-party scripts, missing CSP and SRI · default P1
- **What to look for**: the DApp's main domain loads analytics, support chat, A/B or tag-manager scripts (tampering with any one can replace transaction parameters); no CSP or `script-src *`/`'unsafe-inline'`; CDN scripts without `integrity`; unrestricted `connect-src`, letting injected scripts exfiltrate data.
- **How to confirm**: inspect response headers and the `<script>` list.
- **False positives**: third-party scripts isolated in an iframe on a different origin.
- **Fix**:
  ```
  Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self' https://rpc.example.com wss://relay.walletconnect.org; frame-ancestors 'none'
  ```
  (Take WalletConnect and other domains from the official docs.) Add `integrity` + `crossorigin` to static third-party scripts.
- **Source**: WEB-31; W3C SRI; BadgerDAO incident in [incidents](refs/incidents.md)

### WAL-37 Domain / DNS / hosting account hijacking · default P1
- **What to look for**: no registrar lock and 2FA at the registrar; DNS hosting and Vercel/Cloudflare/S3 accounts without 2FA or shared; no DNSSEC/CAA; no integrity monitoring of the live bundle; CI deploy tokens with excessive permissions.
- **How to confirm**: mostly outside the repo; mark as "needs-verification" in the audit and list what the client must confirm.
- **False positives**: none.
- **Fix**: registrar lock + hardware 2FA; least-privilege deploy tokens; monitoring that alerts when live JS hashes differ from build artifacts; prepare an announcement channel for domain compromise.
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 SUPPLY-CHAIN-AND-RELEASE.md (release authorization); Curve/Galxe DNS incidents in [incidents](refs/incidents.md)

### WAL-38 Clickjacking · default P2
- **What to look for**: the DApp can be embedded in an iframe by any site, luring clicks on "approve/sign" buttons.
- **How to confirm**: response headers lack `frame-ancestors`/`X-Frame-Options`.
- **False positives**: wallet signing pop-ups are separate windows, so clickjacking alone rarely completes a signature (hence default P2).
- **Fix**: `frame-ancestors 'none'`; when the DApp must be embedded (e.g. as a Safe App), allowlist the specific origins.
- **Source**: OWASP Clickjacking Defense Cheat Sheet (referenced only)

### WAL-39 XSS in a DApp equals wallet theft · default P0
- **What to look for**: token names/symbols, NFT metadata, ENS text records, user profiles or on-chain messages rendered with `dangerouslySetInnerHTML`/`v-html`/markdown without sanitization; NFT `image`/`animation_url` allows `javascript:` or inline SVG scripts.
- **How to confirm**: deploy a token or NFT named `<img src=x onerror=…>` and see how the DApp renders it.
- **False positives**: interpolation escaped by the framework by default.
- **Fix**: treat on-chain/metadata content as untrusted input: render as plain text, DOMPurify, load SVG via `<img>`, allowlist URL schemes; treat XSS as P0 by default (it can directly trigger `eth_sendTransaction`/permit).
- **Source**: [WEB-29/30](../sec-web/SKILL.md)

### WAL-40 Address display, address poisoning and ENS/homoglyph spoofing · default P1
- **What to look for**: only the first and last 4 characters shown as `0x1234…abcd`; one-click address copy from transaction history (poisoned addresses mixed in); zero-value/fake-token transfer records not filtered; checksum not verified; ENS resolved forward only and not normalized (ENSIP-15), allowing homoglyphs; Solana/Stellar/TON address formats not validated (TON bounceable/non-bounceable, Stellar muxed).
- **How to confirm**: send the wallet a zero-value transfer from an address with the same prefix and suffix and check history and the address book.
- **False positives**: none.
- **Fix**: `isAddress(a, { strict: true })` + `getAddress`; show a longer middle segment or the full address; hide zero-value/non-allowlisted token transfers in history; resolve ENS names after `normalize()` and show the name only when reverse resolution matches; warn on the first transfer to a new address.
- **Source**: ENSIP-15; EIP-55; address poisoning incident in [incidents](refs/incidents.md)

### WAL-41 IPFS / ENS-hosted frontends · default P2
- **What to look for**: access through path-style gateways (`gateway/ipfs/<cid>`), where multiple DApps share one origin's storage and permissions; ENS `contenthash` controlled by a single EOA; the frontend loads scripts at runtime from mutable IPNS/gateways.
- **How to confirm**: check the recommended access URL and the owner of the ENS record.
- **False positives**: subdomain gateways (`<cid>.ipfs.<gw>`) or access via a local node.
- **Fix**: use subdomain gateways or your own domain; ENS name and resolver controlled by a multisig; publish CIDs for users to verify.
- **Source**: IPFS docs (subdomain gateway / origin isolation); compiled by this pack

---

### D. Backend / relayer / indexer / deposits and withdrawals

### WAL-42 Relayer signs arbitrary transactions on behalf of users · default P0
- **What to look for**: a meta-tx/gasless relayer accepts arbitrary `to`/`data`/`value`; user signatures not verified or verified only in the frontend; the relayer address holds contract roles or assets and can be used as a confused deputy; ERC-2771 forwarder not restricted.
- **How to confirm**: submit `to = token contract, data = transfer(attacker, …)` to the relayer.
- **False positives**: the relayer calls only a fixed forwarder, and the forwarder verifies the user's EIP-712 signature.
- **Fix**: allowlist `to` + function selector + parameter constraints; the relayer wallet holds only gas money; verify user signature and nonce; rate-limit (per user/per IP).
- **Source**: W3-06; ERC-2771; stellar/stellar-dev-skill@313832e9 skills/dapp/smart-accounts.md (fee sponsorship via relayer)

### WAL-43 Gas sponsorship / paymaster policy abuse · default P1
- **What to look for**: the sponsorship signing service signs any UserOp; no per-user/daily quota; no limit on `callGasLimit`/`maxFeePerGas`; sponsorship signature not bound to sender, nonce, validUntil, chainId; newly registered accounts can claim without limit (Sybil).
- **How to confirm**: create accounts in bulk and request sponsorship; submit a UserOp with a high gas limit.
- **False positives**: sponsored amounts are tiny and there is a global budget circuit breaker.
- **Fix**: enforce policy inside the signing service: target/selector allowlist, gas cap, quota, expiry; the signature covers all key userOp fields; stop when the global daily budget is reached.
- **Source**: ERC-4337; affaan-m/ECC@b38be6a7 skills/agent-payment-x402 (spending policy set by the orchestrator)

### WAL-44 Sender nonce management races and duplicate payouts · default P0 (duplicate withdrawals) / P2 (stuck transactions only)
- **What to look for**: multiple instances/workers send concurrently from the same hot wallet, each calling `getTransactionCount('pending')`; a retry re-signs the same withdrawal with a new nonce (the old transaction may still land → double payment); no replacement mechanism for stuck transactions.
- **How to confirm**: trigger two withdrawals concurrently; simulate an RPC timeout followed by a retry.
- **False positives**: single-writer queue + persisted nonce + withdrawals idempotent by business ID.
- **Fix**: a single writer per signing address (DB row lock/distributed lock); bind withdrawal records to `(address, nonce, txHash)`; on timeout only do a **same-nonce fee-bump replacement**, and never pay out again until the old transaction is confirmed invalid.
- **Source**: WEB-49, WEB-51; compiled by this pack

### WAL-45 Crediting before confirmation depth, no reorg handling · default P0
- **What to look for**: deposits credited and withdrawable on pending/1 confirmation; the same confirmation count for every chain; L2 relying only on sequencer soft confirmation; Solana crediting large amounts at `processed`/`confirmed`; no rollback of credits after a reorg; trusting only the indexer database without reconciling against the chain.
- **How to confirm**: review the crediting state machine and confirmation parameters; check for reorg rollback logic.
- **False positives**: small amounts shown as "processing" first and not withdrawable/tradeable before confirmation.
- **Fix**: tier by chain and amount: large EVM amounts wait for the `finalized` block tag; Solana `finalized`; Stellar is final when the ledger closes but still check transaction success; at crediting time re-confirm the block hash is still on the canonical chain; reconcile on-chain balances periodically.
- **Source**: W3-55 (source-chain finality); official docs of each chain (finality/commitment)

### WAL-46 Wrong attribution of deposit address / memo / tag · default P0
- **What to look for**: a shared deposit address distinguishes users by memo (Stellar memo, TON comment, XRP destination tag, Cosmos memo): a missing memo is automatically credited to some user or dropped; memo type confusion (`MEMO_ID` vs `MEMO_TEXT`, leading zeros/spaces); Stellar muxed addresses (`M…`) not parsed into an ID; withdrawals to exchange addresses do not check SEP-29 `memo_required`.
- **How to confirm**: send deposits with no memo, with `" 123"`, `0123`, and to a muxed address.
- **False positives**: one address per user.
- **Fix**: parse memos strictly into canonical form and match exactly; missing/unmatched memos go to a manual queue; parse muxed addresses; before withdrawing, check the destination account's `config.memo_required` data entry and require a memo.
- **Source**: SEP-29; stellar/stellar-dev-skill@313832e9 skills/standards/SKILL.md (CAP/SEP index for muxed addresses)

### WAL-47 Crediting from events without verifying the event source (fake tokens) · default P0
- **What to look for**: listening for `Transfer(…, to = deposit address, …)` from any contract; `log.address` not compared against an allowlist; `receipt.status` not checked; native coins only check `tx.value` and ignore internal transfers/failures; Solana does not check the mint and token account owner; Stellar compares asset code but not issuer; TON jetton does not verify that the jetton wallet belongs to the correct master.
- **How to confirm**: deploy a fake token with the same name and symbol and transfer it to the deposit address.
- **False positives**: none.
- **Fix**:
  ```ts
  const logs = await client.getLogs({ address: TOKEN_ALLOWLIST, event: transferEvent,
    args: { to: depositAddrs }, fromBlock, toBlock: 'finalized' });
  // then call getTransactionReceipt for each to confirm status === 'success'; parse amounts with allowlisted decimals
  ```
  Stellar compares `asset_code + asset_issuer`; TON derives the jetton wallet via the master's `get_wallet_address` and compares.
- **Source**: W3-43; compiled by this pack

### WAL-48 Withdrawal flow lacks risk controls · default P0
- **What to look for**: no re-authentication/2FA; no cooldown for new addresses; no per-transaction/daily limit; no manual review for large amounts; withdrawals allowed immediately after password/2FA changes; balance deduction and payout not atomic; no idempotency key on the API.
- **How to confirm**: withdraw to a new address with a stolen session; submit concurrently.
- **False positives**: none.
- **Fix**: 2FA + address allowlist (24–48 hour cooldown with notification after adding); tiered limits and manual review thresholds; freeze withdrawals for 24 hours after security setting changes; atomic deduction (WEB-49) + idempotency (WEB-51); re-check limits on the signing service side (WAL-51).
- **Source**: WEB-48, WEB-49, WEB-51; affaan-m/ECC@b38be6a7 llm-trading-agent-security (hard spend limits)

### WAL-49 On-chain event webhooks not verified or used directly for crediting · default P0
- **What to look for**: Alchemy/Helius/QuickNode/Moralis webhook endpoints do not verify the signature (e.g. `X-Alchemy-Signature` HMAC) or auth header; non-constant-time comparison; crediting directly from the amount/token in the payload.
- **How to confirm**: forge a webhook request body.
- **False positives**: the webhook is only a trigger to "go query the chain".
- **Fix**: compute the HMAC over the raw body and compare with `timingSafeEqual`; the webhook only triggers a job, and amount/token/confirmations are re-queried from your own node (WAL-45/47).
- **Source**: [WEB-50](../sec-web/SKILL.md); webhook docs of each provider

### WAL-50 Backend uses manipulable or stale prices · default P1
- **What to look for**: withdrawal limits, risk controls, points or liquidations use the spot price of a single DEX pool or a single CEX API; no freshness check; on price API failure fall back to 0 or the last value.
- **How to confirm**: check price sources and error handling.
- **False positives**: display only.
- **Fix**: multi-source median + freshness + deviation-threshold circuit breaker; reject on failure instead of using a default value.
- **Source**: W3-11, W3-12, W3-16

### WAL-51 Signing service / custody API lacks authorization and policy · default P0
- **What to look for**: the internal `/sign` endpoint has no service-to-service authentication; it can sign any payload/transaction; policy (allowlist, limits) lives in the caller rather than the signing service; no audit log; KMS key policy grants `kms:Sign` to too many roles.
- **How to confirm**: call the signing endpoint directly from any internal service.
- **False positives**: an MPC/custody platform policy engine is configured and enforced before signing (check the configuration).
- **Fix**: mTLS/service identity authentication for the signing service; accept only structured intents (withdrawal ID, amount, destination) and build the transaction itself; enforce policy and limits inside the signing boundary; full audit logging + anomaly alerts.
- **Source**: W3-48; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md (Workload identity and IAM)

---

### E. Account abstraction / smart wallets

### WAL-52 ERC-4337 account and paymaster validation · default P0
- **What to look for**: `validateUserOp` does not restrict `msg.sender == entryPoint`; signature check does not cover `userOpHash` (including entryPoint and chainId); reverts on signature failure instead of returning `SIG_VALIDATION_FAILED` (breaks simulation/bundling); `execute` callable by anyone; paymaster `validatePaymasterUserOp` does not check the fields covered by the sponsorship signature or `validUntil`; accounting errors in `postOp`.
- **How to confirm**: call the account's `execute` directly; modify unsigned fields in paymasterAndData.
- **False positives**: an audited implementation is used (e.g. eth-infinitism `BaseAccount`, Safe 4337 module, Kernel, Biconomy) without changes to core validation.
- **Fix**: inherit audited base classes; `require(msg.sender == address(entryPoint()))`; signature covers `userOpHash`; paymaster signature covers sender/nonce/callData hash/gas fields/chainId/paymaster address/validity window.
- **Source**: ERC-4337, ERC-7562; see [signing-standards](refs/signing-standards.md)

### WAL-53 Session key scope, expiry and storage · default P1
- **What to look for**: session keys with no target contract/function/amount/count limits and no expiry; private key in plaintext in `localStorage`; not revoked on logout; a session key held by a backend agent has owner-level permissions.
- **How to confirm**: use the session key to call an unexpected contract or transfer out all assets.
- **False positives**: on-chain policy (permission module) enforces scope, and expiry is <= 24 hours.
- **Fix**: enforce target + selector + value cap + validity period on-chain; in the browser use WebCrypto non-extractable keys (P-256, requires account support) or encrypted storage; revoke on-chain on logout/anomaly.
- **Source**: ERC-7715 / ERC-7579 permission modules (conceptual reference); affaan-m/ECC@b38be6a7 agent-payment-x402 (agents cannot set their own limits); SOR-07

### WAL-54 EIP-7702 delegation risks · default P0
- **What to look for**: the wallet lets DApps request 7702 authorization signatures; authorization `chain_id = 0` (valid on all chains); delegation to unaudited/upgradeable contracts; delegate contract initialization can be front-run (anyone initializes on the EOA's storage); storage layout collisions when switching delegate contracts; business code uses `tx.origin == msg.sender` or `extcodesize == 0` to decide "is an EOA".
- **How to confirm**: check whether the wallet exposes authorization signing externally; check permissions on the delegate contract's `initialize`; search `tx.origin == msg.sender`.
- **False positives**: the wallet delegates only to its own audited fixed contract, and initialization requires the EOA's own signature.
- **Fix**: the wallet does not expose arbitrary 7702 signing to DApps; authorization bound to a specific chainId; delegate initialization requires the EOA signature and completes in the same transaction; use namespaced storage (ERC-7201); stop relying on EOA detection for security controls.
- **Source**: EIP-7702; see [signing-standards](refs/signing-standards.md)

### WAL-55 Safe multisig: modules, guards, delegatecall and signature verification · default P0
- **What to look for**: unaudited modules enabled (`execTransactionFromModule` bypasses the threshold); a buggy guard can brick the Safe; fallback handler replaced; signers confirm only in the web UI without computing `safeTxHash` independently; transactions with `operation = 1` (delegatecall) not treated as highest risk; automation scripts sign on behalf of signers.
- **How to confirm**: read the Safe's modules/guard/fallbackHandler; review the operation field of historical transactions.
- **False positives**: none.
- **Fix**: module and guard changes themselves require offline review by all signers; before signing, recompute `safeTxHash` with an independent tool and compare it on the hardware wallet; reject `operation=1` by default unless the target is a known MultiSend; signers use dedicated devices.
- **Source**: Safe docs (modules / guards); Bybit 2025 incident in [incidents](refs/incidents.md)

---

## Self-check workflow
1. **Identify the type**: wallet (holds user keys) / DApp frontend (requests signatures) / backend (holds service keys or credits and pays out) / smart account. Multiple may apply.
2. **Find all keys**: search `mnemonic|seed|privateKey|secretKey|Keypair|fromSecretKey|HDKey|Wallet\(|privateKeyToAccount|PRIVATE_KEY` and map each key's lifecycle: generate → store → use → back up → rotate → destroy (group A).
3. **Find all signing requests**: search `signMessage|signTypedData|personal_sign|eth_sign|signTransaction|signAllTransactions|signIn|tonProof|signAuthEntry|WebAuth`, and for each ask: can the user understand it? Who verifies it and what is verified (group B + refs/signing-standards)?
4. **Find all transaction sends**: trace the parameters of `writeContract|sendTransaction|sendRawTransaction|submitTransaction` back to constants or to user/URL/API input (group C).
5. **Find all crediting and payouts**: event listeners, webhooks, withdrawal APIs, signing services (group D); draw the state machines: detect → confirm → credit → available; request → risk check → sign → broadcast → confirm.
6. **Run tools**: see the README (semgrep, gitleaks + custom rules, osv-scanner).
7. **Conclusion**: P0/P1 findings include `file:line` + exploit path + impact; mark out-of-repo configuration (DNS, KMS policy, Safe settings) as "needs-verification".

### Noise reduction: usually do **not** report
- Public addresses, ABIs, public RPC URLs, WalletConnect projectId (when domain-restricted) appearing in the frontend.
- Hardhat/Anvil default accounts used in test files (report WAL-12 only when they appear in production config).
- Display issues that are the wallet's responsibility (on the DApp side only report "requested an unnecessary dangerous signature", e.g. WAL-17/18/19).
- Only `X-Frame-Options` missing while signing requires a separate wallet pop-up (P3 suggestion).

---

## Audit perspectives
For a full audit, make one pass per perspective (can be split across sub-agents in parallel); each perspective outputs "checked list + findings".

### 1. Key lifecycle
- List every key (user mnemonic, derived accounts, service hot wallet, relayer, paymaster signer, SIWE/JWT signing key, session keys, deployer) and where it lives.
- For each key answer: entropy source, storage at rest, memory residency, who can trigger signing, whether logs/telemetry could leak it, backup and export, rotation and leak response, balance cap.
- Items: WAL-01–14, WAL-51, WAL-53; W3-48.

### 2. Signing and authorization display
- Enumerate all signature types (transactions, EIP-191, EIP-712, Permit/Permit2, SIWE/SIWS, SEP-10/45/53, ton_proof, 7702 authorization, UserOp) and check each against [signing-standards](refs/signing-standards.md): "what the signer sees / what the verifier verifies".
- Check the replay surface: nonce source and consumption, domain, chain, expiry, address comparison, contract wallet support.
- Items: WAL-15–27, WAL-52, WAL-54, WAL-55.

### 3. Frontend and supply chain
- Start from "can an attacker change what the user signs": XSS, third-party scripts, dependency poisoning, CDN, DNS/hosting accounts, URL parameters, routing APIs, RPC responses, address display.
- Check CSP, SRI, lockfiles, `postinstall`, integrity monitoring of the live bundle, 2FA on domain and deployment accounts (list out-of-repo items as needs-verification).
- Items: WAL-28–41; WEB-29–33, WEB-55.

### 4. Funds in and out
- Crediting: asset allowlist, transaction success, confirmation depth/finality, reorg rollback, memo/tag matching, webhook signature verification, re-check against your own node, periodic reconciliation.
- Payouts: authentication/2FA, address allowlist cooldown, limits, manual review, idempotency, single nonce writer, retries without duplicate payouts, signing service policy, hot wallet sweeping.
- Try: fake tokens, failed transactions, zero-value transfers, missing memo, concurrent withdrawals, retry after RPC timeout, forged webhooks.
- Items: WAL-10, WAL-42–51; WEB-48–51.

---

## Further reading
- Signing standards cheat sheet: [refs/signing-standards.md](refs/signing-standards.md); incidents and lessons: [refs/incidents.md](refs/incidents.md)
- EIP-191 / 712 / 1271 / 2612 / 4337 / 4361 / 6492 / 7702: https://eips.ethereum.org/
- Stellar SEP-10 / 45 / 53 / 29: https://github.com/stellar/stellar-protocol/tree/master/ecosystem
- TON Connect spec: https://github.com/ton-blockchain/ton-connect
- Solana Wallet Standard / Sign In With Solana: https://github.com/anza-xyz/wallet-standard
- SlowMist Knowledge-Base (no license, link only): https://github.com/slowmist/Knowledge-Base
- MetaMask eth-phishing-detect (link only): https://github.com/MetaMask/eth-phishing-detect
- OWASP MASVS (mobile storage and platform, CC-BY-SA, referenced only): https://mas.owasp.org/MASVS/
