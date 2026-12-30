# sec-wallet-dapp items: keys and mnemonics

Part of [sec-wallet-dapp](../SKILL.md). Its "Read first" section applies to every item here.

### WAL-01 Insufficient entropy when generating mnemonics/private keys · default P0
- **What to look for**: `Math.random`, `Date.now()`, custom seeds/PRNGs (`seedrandom`), `keccak256` of a user passphrase used as the private key (brain wallet), truncated entropy (e.g. a 32-bit seed expanded to 256 bits), hand-written BIP39 wordlist mapping, vanity-address generators.
- **Also check**: dependencies that fall back to `Math.random` or a time seed when `crypto.getRandomValues` is missing (old jsbn `SecureRandom`, React Native without a `getRandomValues` polyfill); grep the key path's `node_modules` for `Math.random` next to `typeof crypto` checks; the fallback must throw. Source: Randstorm (secondary, via Kaspersky) https://www.kaspersky.com/blog/vulnerability-in-hot-cryptowallets-from-2011-2015/49943/
- **How to confirm**: trace the entropy source of `generateMnemonic`/`Wallet.createRandom`/`Keypair.generate`; check whether a custom `rng` parameter is passed.
- **False positives**: fixed seeds used only in unit tests, with no reachable production path.
- **Fix**:
  ```ts
  import { generateMnemonic } from '@scure/bip39';
  import { wordlist } from '@scure/bip39/wordlists/english';
  const mnemonic = generateMnemonic(wordlist, 256); // uses crypto.getRandomValues internally
  ```
- **Source**: BIP-39; CWE-338; Profanity/Milk Sad incidents in [incidents](incidents.md)

### WAL-02 Private key/mnemonic stored in plaintext in browser or ordinary client storage · default P0
- **What to look for**: `localStorage.setItem('mnemonic', …)`, plaintext in IndexedDB/`chrome.storage.local`, React Native `AsyncStorage`, Android `SharedPreferences`, `UserDefaults`, plaintext Electron JSON, Redux persist persisting state that contains private keys.
- **Also check**: transport session secrets are credentials too: WalletConnect/Reown `symKey` and pairing keys or TON Connect session keys in `localStorage` let any dApp XSS impersonate the session toward the wallet; give them a short TTL, scope them per origin and delete them on disconnect. Source: Trail of Bits WalletConnect v2 TOB-WCSDK-4 https://raw.githubusercontent.com/trailofbits/publications/master/reviews/2023-03-walletconnectv2-securityreview.pdf
- **How to confirm**: search globally for the intersection of `privateKey|mnemonic|seed|secretKey` with `setItem|persist|writeFile`; read storage directly on the device/browser.
- **False positives**: what is stored is a keystore encrypted with a strong KDF + user passphrase, and the passphrase is not stored alongside it (still check the KDF parameters per WAL-03).
- **Fix**: web wallets store only an encrypted keystore (scrypt/Argon2 + user passphrase) and keep the key only in memory after unlock; mobile uses the system secure storage from WAL-03. Any XSS can read `localStorage` ([WEB-29](../../sec-web/SKILL.md)).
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
  Derive from the passphrase with scrypt (N>=2^17), Argon2id or PBKDF2-HMAC-SHA256 with at least 600,000 iterations; use an AEAD (AES-GCM), not AES-CBC without a MAC; Android `android:allowBackup="false"`; auto-lock after N idle minutes.
- **Source**: OWASP MASVS-STORAGE-1, MASVS-CRYPTO-1/-2, MASVS-AUTH-2 (referenced only); OWASP Password Storage Cheat Sheet (PBKDF2-HMAC-SHA256 ≥ 600,000 iterations); WalletRadar (arXiv 2405.04332: weak PBKDF2 counts and AES-CBC in extension wallets) https://arxiv.org/html/2405.04332v1 ; Atomic Wallet incident in [incidents](incidents.md)

### WAL-04 Backend hot-wallet private key not in KMS/HSM/MPC · default P0
- **What to look for**: relayer/withdrawal/sweeping services read the private key in plaintext from `.env`, config files, the database or a K8s Secret and sign inside the app process; several services share one private key; private key in CI variables.
- **Also check**: secrets handed to the signing process on its command line (key share, database encryption key, node account key as CLI arguments) are visible to other local users through `ps` and `/proc/<pid>/cmdline` and land in shell history; pass a path to a file with owner-only permissions or fetch from a secret manager at startup. Source: Trail of Bits NEAR One MPC (2025-03) TOB-NEARONE-2 https://github.com/trailofbits/publications/blob/master/reviews/2025-03-near-one-mpc-chain-signatures-securityreview.pdf
- **How to confirm**: search `PRIVATE_KEY|MNEMONIC|privateKeyToAccount|new Wallet(`; check how the deployment manifest injects it.
- **False positives**: worthless keys such as a testnet faucet (still must not be committed, see WAL-12).
- **Fix**: sign with KMS (e.g. AWS KMS `ECC_SECG_P256K1`), HSM or an MPC custody service, with the app holding only invoke permission; IAM grants `kms:Sign` only to the signing service.
  ```ts
  const account = toAccount({ address, async signTransaction(tx) { return kmsSign(serializeTransaction(tx)); }, /* … */ });
  ```
- **Source**: W3-48 (deployment keys); mukul975/Anthropic-Cybersecurity-Skills@54a79883 skills/implementing-secrets-management-with-vault (centralized custody, minimal policy approach)

### WAL-05 Private key resident in memory long-term and serializable · default P2 (P1 when shares of a split key that are meant to live apart sit together in one client)
- **What to look for**: private key in a global store (Redux/Zustand/Vuex) exportable via devtools or persist; `JSON.stringify(wallet)`; extension wallet keeps the private key in a content script or page context; never cleared after unlock.
- **Also check**: split-key wallets (device share + auth/server share): both shares downloaded and kept in the same client's memory or storage for the whole session collapse the split into a single-location key; rate P1 when the shares meant to live apart sit together on the client, and require the second share to be fetched only when needed and wiped after use. Source: Halborn Crossmint Non-Custodial Signer (2025-10) HAL-07 https://www.halborn.com/audits/crossmint/non-custodial-signer-solution-d1f847
- **How to confirm**: open Redux devtools/React devtools and inspect state; review the store structure.
- **False positives**: only addresses and public keys are stored.
- **Fix**: encapsulate signing in a separate module/background/service worker that exposes only `sign(payload)`; null out references on lock; prefer WebCrypto non-extractable keys (`extractable:false`) or hardware wallets.
- **Source**: CWE-316; OWASP MASVS-STORAGE-2 (MASTG "Testing Memory for Sensitive Data"); cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md; extension keyrings kept after lock in WAL-60

### WAL-06 Logs / analytics / crash reporting leak keys · default P0
- **What to look for**: `console.log(mnemonic)`; Sentry/Bugsnag breadcrumbs capture state or input fields containing the mnemonic; error objects carry `wallet`/`signer`; analytics collect form values; backend logs print the raw body of signing requests (containing private keys or API secrets).
- **How to confirm**: search logging call arguments; check Sentry `beforeSend`/`beforeBreadcrumb` and session replay config (whether mnemonic screens are recorded).
- **False positives**: only addresses and transaction hashes are logged.
- **Fix**: disable session replay and input capture on mnemonic/private key screens; Sentry `beforeSend` deletes suspicious fields and masks BIP39 word sequences; apply redaction uniformly at the logging layer.
- **Source**: WEB-56; OWASP MASVS-STORAGE-2; Slope wallet incident (see [incidents](incidents.md)); Trust Wallet extension v2.68 hid mnemonic exfiltration inside analytics code (2025-12) https://blocksec.com/blog/trust-wallet-incident-a-stolen-api-key-turns-the-official-update-channel-into-a-backdoor

### WAL-07 Clipboard: copying mnemonics and pasting addresses · default P2
- **What to look for**: a "copy" button for mnemonic/private key that never clears the clipboard; after pasting a recipient address the full address is not shown for review (clipboard-hijacking malware replaces addresses).
- **How to confirm**: check the copy implementation and timeout clearing; check whether the UI shows the full address after paste.
- **False positives**: only public addresses are copied.
- **Fix**: no copy for mnemonics by default; when copying is required, mark it sensitive and clear after 60 seconds (Android 13+ `ClipDescription.EXTRA_IS_SENSITIVE`, iOS `UIPasteboard` `localOnly`+`expirationDate`); after pasting an address, show it in full and ask the user to compare.
- **Source**: OWASP MASVS-PLATFORM-1 (MASTG classifies the pasteboard/clipboard as IPC; referenced only); poisoned addresses in history in WAL-40/61

### WAL-08 Screenshots, screen recording, background snapshots and keyboard caching · default P2
- **What to look for**: mnemonic display/input screens do not block screenshots; iOS background snapshot contains the mnemonic; input fields have autocorrect, spell check or third-party keyboard learning enabled; web input `autocomplete` not turned off.
- **How to confirm**: take a screenshot on the mnemonic screen, background the app and inspect the multitasking preview.
- **False positives**: none.
- **Fix**: Android `FLAG_SECURE`, RN `expo-screen-capture`; overlay a mask on iOS when entering background; inputs `secureTextEntry`, `autoCorrect={false}`, `spellCheck={false}`, `autoComplete="off"`.
- **Source**: OWASP MASVS-PLATFORM-3 (screenshots, background snapshots), MASVS-STORAGE-2 (keyboard cache) (referenced only); extension form and session-restore caching in WAL-60

### WAL-09 Insecure backup / export flow · default P1
- **What to look for**: exporting the private key/mnemonic does not require re-authentication; cloud backup (iCloud/Google Drive) uploads plaintext or weak-passphrase encryption; wallet creation skips mnemonic confirmation; the export interface can be called by a DApp or page script.
- **How to confirm**: walk through the export flow; check cloud backup encryption parameters.
- **False positives**: MPC/passkey wallets have no single exportable private key (still check the recovery flow).
- **Fix**: re-enter passphrase + biometrics before export; cloud backup uses a separate backup passphrase + Argon2id with client-side encryption; export capability is never exposed to any dApp RPC.
- **Source**: BIP-39; OWASP MASVS-AUTH-3 (step-up for sensitive operations, referenced only); social-login and key-share export in WAL-63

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
- **Source**: [WEB-33](../../sec-web/SKILL.md); CWE-798

### WAL-14 Message boundary of extension / embedded wallets · default P0
- **What to look for**: an extension wallet content script forwards page messages straight to background for execution (`eth_sign`, private key export, `wallet_*`) without per-site authorization by `sender.origin`; overly broad `externally_connectable`; an embedded wallet iframe's `postMessage` does not check `event.origin`; the request origin is taken from an `origin` field in the message body.
- **Also check**: the provider the content script injects can be wrapped by page scripts or dependencies (`window.ethereum.request` replaced, as the chalk/debug npm payload did in 2025-09), and page-writable flags in `localStorage` or globals change what the extension enforces (Coin98 report https://hackenproof.com/reports/coin98-161); EIP-6963 announcement and discovery are covered in WAL-59; in-app browser bridges in WAL-57.
- **Also check**: inventory every method a page, Snap caller, WalletConnect peer or host app can invoke and diff it against the methods that open a prompt: unknown methods must be rejected, not forwarded to the node or copied into headers or URLs; responses built from a field allowlist (a `getCurrentAccount` returning `getState()` leaks all state); every state change (rename account, set plugin state, add network or token) and every key use besides a displayed signature (ECDH or session keys, decryption, `getEncryptionPublicKey`, app-key derivation) needs confirmation. Source: Doyensec BRA-Q322-1 https://doyensec.com/resources/Doyensec_BraveWallet_TestingReport_Q32022_AfterRetest.pdf ; Cure53 KYR-01-001, KYR-01-003 https://cure53.de/pentest-report_kyraview-stellar-snap.pdf ; Trezor ECDH session key https://trezor.io/vulnerability/missing-confirmation-in-the-ecdh-session-key-call
- **How to confirm**: send forged RPC messages from an arbitrary page and see whether accounts or signatures can be obtained without authorization.
- **False positives**: the origin is supplied by the browser (`runtime.MessageSender.origin`) and per-site authorization is persisted.
- **Fix**: take the origin only from browser-supplied values; never expose sensitive methods (export, settings changes) to pages; match `postMessage` origins exactly ([WEB-32](../../sec-web/SKILL.md)).
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md (postMessage origin, extension trust); EIP-1193

---

### WAL-88 Key material overwritten, regenerated or left behind · default P1 (P0 when funds become unrecoverable from the user's backup on a normal path)
- **What to look for**: keyring init that generates a new mnemonic when restore fails or is interrupted (`addAccounts` on an empty HD keyring creates one), so the live key differs from the backed-up phrase; import, keygen or MPC re-keying that overwrites the only stored key or share without a warning and a backup check; vaults that append re-encrypted versions and never delete old ones (removed accounts, vaults under an old password); "wipe wallet" or "too many PIN attempts" paths that delete the PIN or index but leave the seed in Keychain/Keystore or files.
- **How to confirm**: kill the app during restore and reopen it; run keygen twice; change the password and inspect storage for older ciphertexts; after a wipe, dump Keychain/Keystore and app storage.
- **False positives**: restore never generates; overwriting needs explicit confirmation plus a backup check; superseded vault versions are deleted after a successful re-encrypt; wipe deletes an enumerated list of key entries.
- **Fix**: separate create and restore paths and compare the first derived address with the one recorded at backup; refuse to overwrite a key without consent; delete superseded ciphertexts; implement wipe over a known list of keychain items and files, with a test that dumps storage afterwards.
- **Source**: Least Authority MetaMask seed phrase audit https://leastauthority.com/consensys-ag-metamask-extension-seed-phrase-implementation-final-audit-report/ ; Least Authority Tally Ho Issue B https://leastauthority.com/static/publications/LeastAuthority-YLVIS_LLC_Tally_Browser_Extension_Wallet_Key_Handling_Final_Audit_Report.pdf ; Cure53 SFH-01-001 https://cure53.de/pentest-report_safeheron-snap.pdf ; Least Authority Xverse Issue A https://leastauthority.com/secret-key-labs-xverse-wallet-final-audit-report/
