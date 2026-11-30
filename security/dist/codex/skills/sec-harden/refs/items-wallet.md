# Wallet products

Items `HWAL-01`…`HWAL-27`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HWAL-01 Encrypt mobile keys and seeds with a hardware keystore; never store plaintext · default Must
- **Tags**: `wallet-mobile`
- **Do**: On iOS, generate a non-exportable P-256 wrapping key in the Secure Enclave (the Secure Enclave does not support secp256k1, so it can only encrypt the secp256k1 key or seed) and store the ciphertext in Keychain with kSecAttrAccessibleWhenUnlockedThisDeviceOnly. On Android, use Android Keystore with setIsStrongBoxBacked(true) (fall back to TEE when unsupported) and keep the seed only as ciphertext in app-private storage. Never store it in plaintext in SharedPreferences/UserDefaults/AsyncStorage/SQLite.
- **Breaks**: Stops seed plaintext leaks through device backups, file reads after jailbreak/root, or malicious apps reading the sandbox.
- **Applies when**: Mobile wallets (iOS/Android/React Native/Flutter)
- **Self-hosted**: For react-native-keychain / expo-secure-store, confirm the backend uses Keychain/Keystore with ThisDeviceOnly; MobSF static scan.
- **Verify**: grep -rnE 'AsyncStorage|SharedPreferences|UserDefaults|MMKV' combined with 'mnemonic|seed|privateKey' to find plaintext storage; on iOS check that kSecAttrAccessible values contain no Always or non-ThisDeviceOnly values; on Android grep 'setIsStrongBoxBacked|KeyGenParameterSpec'; on a rooted test device use adb shell run-as to check /data/data/<pkg> has no plaintext.
- **Incident**: Slope wallet 2022: the mobile app sent mnemonics to its self-hosted Sentry logging service, and 9,000+ Solana wallets were drained.
- **Source**: OWASP MASVS v2: MASVS-STORAGE / MASVS-CRYPTO; Apple Platform Security: Secure Enclave; Apple Developer: Protecting keys with the Secure Enclave; Android Developers: Android Keystore system (StrongBox)

### HWAL-02 Require device-level user verification bound to biometrics before signing or key export · default Should
- **Tags**: `wallet-mobile`
- **Do**: Configure the wrapping key with Android setUserAuthenticationRequired(true)+setInvalidatedByBiometricEnrollment(true), or iOS SecAccessControl with .biometryCurrentSet or .userPresence, so decrypting the seed requires system-level biometrics or PIN. After a new fingerprint is enrolled, the key becomes invalid and the user must restore from the mnemonic. An app-level PIN is only a supplement and cannot replace system-level authentication.
- **Breaks**: Reduces the risk that a stolen device or a remote-control app silently triggers signing or mnemonic export.
- **Applies when**: Mobile wallets
- **Verify**: grep -rnE 'setUserAuthenticationRequired|biometryCurrentSet|userPresence|BiometricPrompt|LAContext'; test manually that the old key is invalidated after adding a fingerprint.
- **Source**: OWASP MASVS v2: MASVS-AUTH; Android Developers: Android Keystore system; Apple Developer: SecAccessControlCreateFlags

### HWAL-03 Encrypt the extension vault with a strong KDF; keep decrypted keys in the background context and auto-lock · default Must
- **Tags**: `wallet-extension`
- **Do**: Derive the key from the password with scrypt/Argon2id or high-iteration PBKDF2 (see OWASP Password Storage recommended parameters) and store the vault ciphertext in chrome.storage.local. After unlock, keep keys only in service worker / offscreen memory, use chrome.storage.session for short-lived sessions, and auto-lock on idle. Never inject keys into content scripts or the page context.
- **Breaks**: Reduces the risk of local malware stealing extension storage and brute-forcing the password offline, and of page scripts reading private keys from memory.
- **Applies when**: Browser extension wallets
- **Self-hosted**: See how MetaMask @metamask/browser-passworder does it; audit KDF parameters.
- **Verify**: grep -rnE 'pbkdf2|scrypt|argon2|iterations' and check the parameters; grep -rn 'chrome.storage.session|autoLock|lockTimeout'; confirm no mnemonic/privateKey variables appear in the content script directory.
- **Incident**: Many infostealer families (such as RedLine-type malware) specifically collect browser extension wallet vault files and brute-force weak passwords offline.
- **Source**: OWASP Password Storage Cheat Sheet; OWASP Browser Extension Vulnerabilities Cheat Sheet; Chrome for Developers: chrome.storage API

### HWAL-04 Keep mnemonics and private keys out of logs, crash reports, analytics, and remote config · default Must
- **Tags**: `wallet-extension`, `wallet-mobile`, `wallet-embedded`
- **Do**: Configure beforeSend scrubbing in SDKs such as Sentry/Crashlytics/Bugsnag with a denylist for mnemonic/seed/privateKey fields. Forbid console.log/JSON.stringify on objects that contain keys, and enforce it with a lint rule in CI. Turn off automatic input capture and session replay in analytics SDKs.
- **Breaks**: Stops the attack chain where user seeds leak in bulk through third-party or self-hosted logging platforms.
- **Applies when**: All wallet products (extension, mobile, embedded)
- **AWS**: Set a CloudWatch Logs Data Protection Policy to detect and mask private key / mnemonic patterns
- **GCP**: Scan logs with Cloud Logging plus Sensitive Data Protection (DLP)
- **Alibaba Cloud**: Configure sensitive data masking in Log Service (SLS)
- **Self-hosted**: Sentry beforeSend + data scrubbing rules; gitleaks/trufflehog rules to scan log samples for 12/24-word sequences.
- **Verify**: grep -rnE '(console\.(log|debug)|logger\.|Sentry\.capture).*(mnemonic|seed|privateKey|secret)'; grep -rn 'beforeSend|sendDefaultPii|replaysSessionSampleRate'; create a wallet in the test environment, then search the logging platform to confirm no BIP39 word sequences.
- **Incident**: Slope wallet 2022: mnemonics were sent in plaintext inside TLS to a self-hosted Sentry, where the server could read them, leading to large-scale theft.
- **Source**: OWASP MASVS v2: MASVS-STORAGE (log leakage); Slope wallet incident 2022 (Sentry blog and OtterSec analysis)

### HWAL-05 Protect mnemonic display and export against screenshots and clipboard, and require re-confirmation · default Must
- **Tags**: `wallet-mobile`, `wallet-extension`
- **Do**: On mnemonic/private key screens, set FLAG_SECURE on Android, and on iOS listen for screenshot/recording notifications and cover the content. Do not offer a copy button by default; if you do, use ClipDescription.EXTRA_IS_SENSITIVE on Android 13+ and UIPasteboard localOnly+expirationDate on iOS, and clear it after a short time. Require password or biometric re-entry before export, and show an anti-scam warning (the official team never asks for the mnemonic).
- **Breaks**: Reduces the risk of screenshots syncing to cloud photo albums, other apps or malware reading the clipboard, and support scams that trick users into exporting.
- **Applies when**: Mnemonic backup and export in mobile and extension wallets
- **Verify**: grep -rnE 'FLAG_SECURE|userDidTakeScreenshotNotification|capturedDidChange|EXTRA_IS_SENSITIVE|localOnly|expirationDate'; manually confirm a screenshot of the mnemonic screen is black; check that the export entry requires re-authentication.
- **Source**: OWASP MASVS v2: MASVS-PLATFORM / MASVS-STORAGE; Android Developers: Copy and paste (sensitive content); Apple Developer: UIPasteboard

### HWAL-06 Keep server-side shares of embedded/MPC wallets in a TEE with remote attestation · default Must
- **Tags**: `wallet-embedded`, `custody`
- **Do**: Unseal server-side key shares and use them for signing only inside a TEE such as AWS Nitro Enclaves or GCP Confidential Space. Bind the KMS decrypt policy to the enclave image measurement (PCR/image digest) so neither operators nor the host can read shares. Clients verify the attestation before interacting.
- **Breaks**: Stops the attack chain where a server compromise or malicious insider obtains every user's server-side share at once.
- **Applies when**: Embedded, social-login, and MPC wallets (when running your own server-side shares)
- **AWS**: AWS Nitro Enclaves + KMS key policy condition kms:RecipientAttestation:ImageSha384 / PCR0
- **GCP**: Confidential Space + Workload Identity Pool attribute conditions bound to the image digest
- **Alibaba Cloud**: Alibaba Cloud confidential computing instances (Intel SGX/TDX encrypted computing) + KMS
- **Self-hosted**: Intel TDX/AMD SEV-SNP confidential VMs + a remote attestation service
- **Verify**: Check that the KMS key policy contains a kms:RecipientAttestation condition (aws kms get-key-policy); confirm share decryption code exists only in the enclave image; review the attestation verification code.
- **Source**: SEAL Frameworks: Wallet Security - TEE-based Encumbered Wallets; AWS Nitro Enclaves User Guide: cryptographic attestation; Google Cloud: Confidential Space overview

### HWAL-07 Add defenses against OAuth account takeover in social-login wallets · default Must
- **Tags**: `wallet-embedded`
- **Do**: For high-risk actions such as private key export, adding a device, or changing recovery methods, require a device share or a second factor (passkey/WebAuthn) in addition to OAuth login. Apply a cooldown to first-time recovery on a new device and notify old devices and email. Validate id_token aud/iss/nonce, and never merge accounts based only on matching email.
- **Breaks**: Stops the attack chain where a phished Google/Apple/X account or a SIM swap directly recovers the full private key.
- **Applies when**: Embedded, social-login, and MPC wallets
- **AWS**: Cognito adaptive authentication / Lambda risk scoring for custom builds
- **GCP**: Identity Platform MFA + blocking functions
- **Alibaba Cloud**: IDaaS multi-factor authentication
- **Self-hosted**: WebAuthn passkey as the second factor; new-device cooldown and notifications.
- **Verify**: grep -rnE 'verifyIdToken|aud|nonce' to check id_token validation; review recovery and export flows for any path with OAuth as the only factor; test whether the same email from different IdPs merges automatically.
- **Source**: OWASP Authentication Cheat Sheet; OWASP Multifactor Authentication Cheat Sheet; OpenID Connect Core 1.0 (ID Token Validation)

### HWAL-08 Rate-limit and log recovery, delay it, and let the original owner cancel · default Should
- **Tags**: `wallet-embedded`, `wallet-mobile`
- **Do**: Apply rate limits and risk controls to share recovery/reset endpoints. Put recovery requests into a delay window (such as 24-72 hours), push them to every registered device and email, and let the original owner cancel with one click. Support staff must not bypass recovery manually; every manual action needs two-person approval and an audit log.
- **Breaks**: Reduces the risk that an attacker completes recovery quickly through social engineering of support or a taken-over email, then moves the assets.
- **Applies when**: Social recovery in embedded wallets, MPC wallets, and AA smart accounts
- **AWS**: API Gateway/WAF rate rules; CloudTrail + audit table for manual actions
- **GCP**: Cloud Armor rate limiting; Cloud Audit Logs
- **Alibaba Cloud**: WAF rate control; ActionTrail
- **Verify**: Check the rate-limit config on the recovery API; check for a recovery delay field and a cancel endpoint; check whether the support back office has any feature that resets shares directly.
- **Source**: OWASP Forgot Password Cheat Sheet; SEAL Frameworks: Wallet Security - Account Abstraction Wallets

### HWAL-09 Simulate transactions before signing, show asset changes, and warn on high-risk actions · default Must
- **Tags**: `wallet-extension`, `wallet-mobile`, `wallet-embedded`
- **Do**: Call a simulation service (a self-run fork node or a third party such as Blockaid) for every transaction and show balance changes. Show red warnings for approve/setApprovalForAll/increaseAllowance, unlimited allowances, EIP-7702 authorizations, and contract ownership transfers. When simulation fails or its result does not match the calldata, block by default instead of silently allowing.
- **Breaks**: Reduces the risk that users blind-sign approvals or transfers on phishing sites and get drained.
- **Applies when**: All wallet products
- **Self-hosted**: Self-run simulation with anvil/hardhat fork; third-party Blockaid, Tenderly Simulation API.
- **Verify**: grep -rnE 'simulat|eth_call|debug_traceCall|setApprovalForAll|0x095ea7b3'; trigger an unlimited approve from a test site and check for a red warning; disconnect the simulation service and check that it fails closed.
- **Incident**: Drainer kits such as Inferno/Angel Drainer have long stolen assets by tricking users into signing approve/permit (the Balancer 2023 DNS hijack deployed Angel Drainer).
- **Source**: SEAL Frameworks: Wallet Security - Signing & Verification; SEAL Frameworks: Wallet Security - Smart Contract Interaction Security; OWASP Smart Contract Top 10 (background on user-side approval risk)

### HWAL-10 Show EIP-712 and permit/Permit2 signatures in readable form; disable blind eth_sign · default Must
- **Tags**: `evm`, `wallet-extension`, `wallet-mobile`, `wallet-embedded`
- **Do**: Parse and display EIP-712 messages by domain (chainId, verifyingContract) and fields, and recognize and highlight spender/amount/deadline for EIP-2612 permit and Uniswap Permit2. Disable eth_sign raw-hash signing by default, and render or warn on hex content in personal_sign. Check that domain.chainId matches the current chain.
- **Breaks**: Stops off-chain permit signature phishing, where tokens can be moved without an on-chain approve.
- **Applies when**: All EVM wallets
- **Self-hosted**: Use ERC-7730 Clear Signing descriptor files for readable display.
- **Verify**: grep -rnE 'eth_sign\b|signTypedData|Permit2|PermitSingle|PermitBatch'; an eth_sign request from a test site must be rejected; trigger a permit signature and check that spender and amount are shown.
- **Source**: EIP-712; EIP-2612; ERC-7730 (Clear Signing); SEAL Frameworks: Wallet Security - Signing & Verification

### HWAL-11 Integrate and keep updating phishing domain and malicious contract blocklists · default Should
- **Tags**: `wallet-extension`, `wallet-mobile`, `wallet-embedded`
- **Do**: Check the origin of connection and signing requests against MetaMask eth-phishing-detect, SEAL/ScamSniffer, and your own lists. Check target addresses and contracts against a malicious address database. Distribute list updates through a signature-verified channel, and when a client fails to fetch, keep the previous version instead of clearing it.
- **Breaks**: Lowers the chance that users visit known phishing sites or interact with flagged drainer contracts.
- **Applies when**: All wallet products
- **AWS**: Distribute lists from S3 + CloudFront with object signature verification
- **GCP**: Distribute and sign via Cloud Storage + Cloud CDN
- **Alibaba Cloud**: Distribute and sign via OSS + CDN
- **Self-hosted**: MetaMask eth-phishing-detect (open source on GitHub); ScamSniffer open-source lists.
- **Verify**: grep -rnE 'phishing|blocklist|denylist|eth-phishing-detect'; visit a test domain from the list and confirm the block page appears; check that list updates verify signatures.
- **Source**: MetaMask eth-phishing-detect (GitHub); SEAL Frameworks: Wallet Security - Tools & Resources

### HWAL-12 Defend against address poisoning: filter zero-value/spoofed transfers and compare addresses on confirm · default Should
- **Tags**: `wallet-extension`, `wallet-mobile`, `wallet-embedded`
- **Do**: Hide zero-value transfers, forged Transfer events, and dust tokens in transaction history. On send, compare the first and last characters against the address book and history, and show a strong warning when an address is similar but not identical. Encourage the address book and ENS reverse resolution, and do not offer one-click copy from history by default.
- **Breaks**: Reduces the risk that users copy an attacker's look-alike address from history and send large amounts to it.
- **Applies when**: All wallet products
- **Verify**: grep -rnE 'poison|similar|levenshtein|zeroValue|spam'; send a zero-value spoofed transfer to a test wallet on testnet and check that history hides it and that sending shows a warning.
- **Incident**: May 2024: a user sent 1,155 WBTC (about $68M) to a poisoned address; most of it was returned after negotiation.
- **Source**: SEAL Frameworks: Wallet Security - Verifying Standard Transactions (EOA); Address poisoning WBTC incident 2024

### HWAL-13 Trust RPC endpoints carefully: cross-check key reads and warn on custom RPCs · default Should
- **Tags**: `wallet-extension`, `wallet-mobile`, `wallet-embedded`, `rpc-node`
- **Do**: Use your own proxy or several providers as the default RPC, and compare key data (balance, nonce, chain ID, contract code hash) across at least two independent sources. When a user adds a custom network, check that eth_chainId matches the declared value and show a risk warning. Use HTTPS for all RPC traffic, and on mobile pin certificates or at least forbid cleartext.
- **Breaks**: Reduces the risk of a malicious or hijacked RPC returning fake balances or chain IDs to trick users into wrong signatures.
- **Applies when**: All wallet products
- **Self-hosted**: Compare multiple providers (Alchemy/Infura/QuickNode/self-run nodes); Android Network Security Config forbidding cleartext.
- **Verify**: grep -rnE 'rpcUrl|JsonRpcProvider|http://' to find cleartext and single sources; on Android check network_security_config.xml has cleartextTrafficPermitted=false; on iOS check ATS has no NSAllowsArbitraryLoads.
- **Source**: OWASP MASVS v2: MASVS-NETWORK; EIP-3085 (wallet_addEthereumChain)

### HWAL-14 Minimize extension manifest permissions; tighten externally_connectable and web_accessible_resources · default Must
- **Tags**: `wallet-extension`
- **Do**: Request only the permissions/host_permissions you need, and avoid unnecessary <all_urls>, tabs, scripting, and debugger. List only required domains in externally_connectable and restrict matches in web_accessible_resources. When content scripts talk to the page via window.postMessage, strictly check event.source and origin, and have the background verify the message sender.
- **Breaks**: Reduces the risk that a web page or compromised content script uses extension privileges to read cross-site data or trigger signing.
- **Applies when**: Browser extension wallets
- **Verify**: cat manifest.json and check permissions, host_permissions, externally_connectable, web_accessible_resources; grep -rnE 'addEventListener\(.message|onMessageExternal|sender\.(origin|url|id)' to check sender validation.
- **Source**: OWASP Browser Extension Vulnerabilities Cheat Sheet; Chrome for Developers: Stay secure (extensions); Chrome for Developers: Declare permissions

### HWAL-15 Forbid remote code in extensions and tighten the extension_pages CSP · default Must
- **Tags**: `wallet-extension`
- **Do**: Bundle all logic into the extension and never load JS/WASM from remote sources (MV3 and Chrome Web Store policy forbid it). Set content_security_policy.extension_pages to script-src 'self' (add 'wasm-unsafe-eval' only if needed) and forbid 'unsafe-eval' and remote sources. Run untrusted content only in sandbox pages.
- **Breaks**: Stops the attack chain where tampering with a remote CDN or config pushes malicious code to every installed extension.
- **Applies when**: Browser extension wallets
- **Verify**: Check manifest.json for manifest_version=3 and content_security_policy; grep -rnE 'eval\(|new Function|importScripts\(.http|<script src=.http' in build output; grep build output for external URLs.
- **Source**: Chrome for Developers: Improving security in Manifest V3; Chrome Web Store Program Policies (remotely hosted code); MDN: content_security_policy (WebExtensions)

### HWAL-16 Protect store publisher accounts (Chrome Web Store/Apple/Google Play) with hardware-key 2FA and restrict publish API credentials · default Must
- **Tags**: `wallet-extension`, `wallet-mobile`, `ci`
- **Do**: Use dedicated Google/Apple publisher accounts with hardware security keys or passkeys, not shared with personal email. Keep the Chrome Web Store API OAuth client/refresh token and the App Store Connect API key only in protected CI environments (approval-gated environments), and rotate them regularly. Give team members least privilege and remove leavers immediately.
- **Breaks**: Stops the attack chain where a phished publisher account or leaked CI key pushes a malicious update to all users.
- **Applies when**: Browser extension wallets, mobile wallets
- **AWS**: Store publish credentials in Secrets Manager, readable only by the release pipeline role
- **GCP**: Store publish credentials in Secret Manager, readable only by the release service account
- **Alibaba Cloud**: Store publish credentials in KMS Secrets Manager
- **Self-hosted**: GitHub Environments + required reviewers; Google Advanced Protection Program.
- **Verify**: Check 2-Step Verification and security keys on the Chrome Web Store developer account; list Developer Dashboard group members; grep CI config for where CHROME_REFRESH_TOKEN/CLIENT_SECRET are used and whether the environment is protected.
- **Incident**: Trust Wallet extension, December 2025: a suspected GitHub secrets leak let a Chrome Web Store API key be used to publish a malicious v2.68, with about $7M in losses. Cyberhaven, December 2024: an employee was phished and a malicious version was published to the store.
- **Source**: Chrome Web Store Program Policies: Two-Step Verification; Cyberhaven extension incident 2024; Trust Wallet browser extension v2.68 incident 2025

### HWAL-17 Publish through an approval-gated pipeline and independently compare store versions · default Must
- **Tags**: `wallet-extension`, `wallet-mobile`, `ci`
- **Do**: Allow store uploads only from the CI release job, with approval from a second person. After release, automatically download the CRX/IPA/AAB from the store and compare its hash with the CI artifact; on mismatch, alert and unpublish immediately. Watch store console notifications for unexpected version submissions.
- **Breaks**: Detects unauthorized versions published outside the normal process within hours and shortens the exposure window for malicious updates.
- **Applies when**: Browser extension wallets, mobile wallets
- **Self-hosted**: GitHub Actions environment protection rules; a scheduled job that downloads the CRX from the Chrome Web Store, unpacks it, and compares hashes.
- **Verify**: Check that the release workflow has environment approval; check that a scheduled store-version comparison job and an alert channel exist.
- **Incident**: Trust Wallet 2025: the malicious v2.68 was submitted to the Chrome Web Store outside the normal release process.
- **Source**: SLSA v1.0 (Build track); Trust Wallet browser extension v2.68 incident 2025

### HWAL-18 Use platform-managed app signing on mobile and protect the upload key · default Should
- **Tags**: `wallet-mobile`
- **Do**: On Android, enable Play App Signing, keep the upload key separate from the app signing key, and back it up offline. On iOS, have CI pull certificates and provisioning profiles from controlled storage. Never commit keystore/.p12 files to the repository; if one leaks, use Play's upload key reset process.
- **Breaks**: Reduces the risk that a leaked signing key lets attackers distribute malicious updates or sideloaded packages with the same signature.
- **Applies when**: Mobile wallets
- **AWS**: Store the keystore in Secrets Manager and restrict which roles can read it
- **GCP**: Store the keystore in Secret Manager
- **Alibaba Cloud**: Store the keystore in KMS Secrets Manager
- **Self-hosted**: fastlane match (certificates stored in an encrypted repository)
- **Verify**: git ls-files | grep -E '\.(jks|keystore|p12|mobileprovision)$' must return nothing; run a gitleaks scan; confirm App Signing is enabled in Play Console.
- **Source**: Android Developers: Play App Signing; OWASP MASVS v2: MASVS-CODE

### HWAL-19 Lock dependencies, isolate install scripts, and add runtime supply chain protection · default Must
- **Tags**: `wallet-extension`, `wallet-mobile`, `wallet-embedded`, `ci`
- **Do**: Commit the lockfile and use npm ci/pnpm --frozen-lockfile. Disable dependency install scripts by default (pnpm onlyBuiltDependencies / npm --ignore-scripts with an allowlist) and set a cooldown for new versions (such as pnpm minimumReleaseAge). Extensions can use MetaMask LavaMoat to isolate dependency permissions at runtime.
- **Breaks**: Reduces the risk that a poisoned npm package steals secrets on the build machine or tampers with transactions or exfiltrates keys inside the wallet at runtime.
- **Applies when**: All wallet products (especially JS/TS stacks)
- **AWS**: CodeArtifact as an internal proxy repository with upstream approval
- **GCP**: Artifact Registry remote repository proxy
- **Alibaba Cloud**: Alibaba Cloud DevOps (Yunxiao) Packages artifact repository proxy
- **Self-hosted**: LavaMoat, Socket, npm audit signatures, Verdaccio internal proxy.
- **Verify**: Check that the repository has a lockfile and CI uses npm ci/--frozen-lockfile; grep 'ignore-scripts|onlyBuiltDependencies|minimumReleaseAge|lavamoat'; run npm audit signatures.
- **Incident**: September 2025: packages such as chalk/debug were poisoned with a payload that replaced wallet addresses in the browser. November 2025: the Sha1-Hulud worm stole GitHub secrets, and Trust Wallet considered it the starting point of its extension incident.
- **Source**: SEAL Frameworks: Supply Chain; OWASP Software Component Verification Standard (SCVS); npm chalk/debug compromise 2025; Shai-Hulud npm worm 2025

### HWAL-20 Make builds reproducible and publish build provenance for third-party verification · default Should
- **Tags**: `wallet-extension`, `wallet-mobile`, `external-audit`, `ci`
- **Do**: Pin the build environment (container image digest, Node/Gradle versions) so a source tag reproduces the same artifact as the store. Generate SLSA provenance (GitHub Artifact Attestations / Sigstore) and publish it. For open-source wallets, aim to pass reproducibility verification on platforms such as WalletScrutiny.
- **Breaks**: Lets outsiders detect code injected on the build machine or during release, reducing the risk of hidden tampering by insiders or a compromised build environment.
- **Applies when**: Open-source wallets or wallets that need external audit
- **AWS**: CodeBuild with pinned image digests and signed artifacts (AWS Signer)
- **GCP**: Cloud Build generating SLSA provenance
- **Alibaba Cloud**: Alibaba Cloud DevOps (Yunxiao) pipelines with pinned images
- **Self-hosted**: Sigstore cosign, GitHub actions/attest-build-provenance, WalletScrutiny.
- **Verify**: Build the same tag on two clean machines and compare sha256sum; check that releases include an attestation (gh attestation verify).
- **Source**: SLSA v1.0; Reproducible Builds project (reproducible-builds.org); WalletScrutiny

### HWAL-21 Isolate and budget AA bundler/paymaster services · default Should
- **Tags**: `evm`, `signer`, `relayer`
- **Do**: Keep the paymaster signing key in KMS. Before signing, check the UserOperation sender allowlist, call targets, gas cap, and per-user/per-day budget. Have the bundler accept only verified EntryPoint versions and enforce ERC-7562 rules to prevent DoS. Cap the paymaster deposit and alert on it.
- **Breaks**: Reduces the risk that the paymaster is abused to drain the gas budget or tricked into sponsoring malicious operations.
- **Applies when**: AA smart account wallets (ERC-4337) with a self-run bundler/paymaster
- **AWS**: Sign paymaster operations with KMS ECC_SECG_P256K1; CloudWatch alert on the EntryPoint deposit balance
- **GCP**: Cloud KMS secp256k1 signing; Cloud Monitoring alerts
- **Alibaba Cloud**: KMS asymmetric keys; CloudMonitor alerts
- **Verify**: Review policy-check code in the paymaster signing service (grep 'validatePaymasterUserOp|sponsor|policy'); check the alert config for the EntryPoint deposit balance.
- **Source**: ERC-4337; ERC-7562 (Account Abstraction Validation Scope Rules); SEAL Frameworks: Wallet Security - Account Abstraction Wallets

### HWAL-22 Give session keys least privilege, short lifetimes, and instant revocation · default Should
- **Tags**: `evm`, `wallet-extension`, `wallet-mobile`, `wallet-embedded`
- **Do**: Restrict session keys to target contracts, function selectors, per-transaction and cumulative limits, chain ID, and expiry, and enforce these in the on-chain validation module. Keep session private keys in secure device storage and never upload them to the server. List all active sessions in the wallet UI with one-click revocation.
- **Breaks**: Limits the damage if a dApp or session key leaks and is used to move all assets.
- **Applies when**: AA smart account wallets; session keys in gaming/trading scenarios
- **Self-hosted**: Session/permission modules for ERC-7579 modular accounts; ERC-7715 permission requests.
- **Verify**: grep -rnE 'validUntil|validAfter|expir|sessionKey|permission' to check expiry and scope fields; test that over-limit or expired calls are rejected; check that the UI has a revoke option.
- **Source**: ERC-7715 (Grant Permissions from Wallets); ERC-7579 (Minimal Modular Smart Accounts)

### HWAL-23 Use verified App Links/Universal Links for deep links; never sign via a deep link · default Should
- **Tags**: `wallet-mobile`
- **Do**: Use Android App Links (assetlinks.json + autoVerify) and iOS Universal Links for callbacks such as WalletConnect, instead of only custom URL schemes that others can claim. Use deep link parameters only for navigation; signing requests must go through the full confirmation screen. Validate the intent source, and set exported=false on exported Activities.
- **Breaks**: Reduces the risk of a malicious app claiming the scheme to intercept pairing or callbacks, or using deep links to trigger one-tap signing.
- **Applies when**: Mobile wallets
- **Verify**: Check autoVerify and exported on intent-filters in AndroidManifest.xml; check that https://<domain>/.well-known/assetlinks.json and apple-app-site-association are correct; grep 'CFBundleURLSchemes'.
- **Source**: OWASP MASVS v2: MASVS-PLATFORM; Android Developers: Verify Android App Links; Apple Developer: Supporting universal links

### HWAL-24 Keep sensitive content out of push notifications and limit push credentials · default Nice
- **Tags**: `wallet-mobile`
- **Do**: Push content must not include mnemonics, full address balances, or clickable external signing requests. Keep FCM service accounts and APNs keys only in server-side secret management and restrict which services can send. Require approval for pushes from the operations console to prevent mass phishing after a compromise.
- **Breaks**: Limits the impact of a compromised push console sending phishing links to all users.
- **Applies when**: Mobile wallets
- **AWS**: APNs/FCM credentials in Secrets Manager; least privilege for SNS platform applications
- **GCP**: Least-privilege role for the FCM service account + Secret Manager
- **Alibaba Cloud**: Least-privilege RAM sub-accounts for EMAS Mobile Push
- **Verify**: Check where push credentials are stored and which roles can access them; spot-check push templates for external links; check that console pushes go through an approval flow.
- **Source**: OWASP MASVS v2: MASVS-PRIVACY

### HWAL-25 Integrate hardware wallets via official SDKs and show verifiable plaintext on the device · default Should
- **Tags**: `wallet-extension`, `wallet-mobile`, `dapp-frontend`
- **Do**: Use the official transport libraries for Ledger/Trezor with pinned versions, and do not load connection components dynamically from a CDN. Make sure the device screen shows the recipient address and amount (clear signing); when clear signing is not possible, tell the user to verify the hash on the device. Require on-device confirmation of receive addresses.
- **Breaks**: Reduces the risk that tampered software makes the hardware wallet sign a transaction that differs from what the UI shows.
- **Applies when**: Wallet products that support hardware wallets
- **Verify**: grep -rnE '@ledgerhq|trezor|connect-kit' to check version pinning and CDN loading; manually test that the receive address is shown for confirmation on the device.
- **Incident**: Ledger Connect Kit, December 2023: a former employee's npm account was phished and versions 1.1.5-1.1.7 were injected with a drainer. Because it loaded dynamically from a CDN, many dApps were affected, with about $600K in losses.
- **Source**: Ledger Connect Kit incident 2023; SEAL Frameworks: Wallet Security - Signing & Verification; ERC-7730 (Clear Signing)

### HWAL-26 Add mobile runtime protection and environment detection · default Nice
- **Tags**: `wallet-mobile`
- **Do**: Detect root/jailbreak, debuggers, Frida/hook frameworks, and emulators, and verify on the server with Play Integrity API / App Attest. In high-risk environments, block mnemonic export and warn the user. Obfuscate critical logic.
- **Breaks**: Raises the cost for malware or attackers to hook the signing flow or extract the seed from memory on a controlled device.
- **Applies when**: Mobile wallets
- **GCP**: Server-side Play Integrity API verification
- **Self-hosted**: Apple App Attest; R8/ProGuard obfuscation.
- **Verify**: grep -rnE 'PlayIntegrity|DCAppAttestService|isJailbroken|RootBeer'; on a rooted device, test that the export flow is restricted.
- **Source**: OWASP MASVS v2: MASVS-RESILIENCE; Android Developers: Play Integrity API; Apple Developer: DeviceCheck App Attest

### HWAL-27 Govern the wallet company's own key and operations processes against standards such as CCSS · default Nice
- **Tags**: `custody`, `wallet-embedded`, `external-audit`, `team`
- **Do**: For custodial, semi-custodial, or embedded wallet services, map key generation, storage, use, compromise handling, audit logs, and personnel management against the CryptoCurrency Security Standard (CCSS). Run a gap analysis before the external audit.
- **Breaks**: Closes process-level gaps and lowers the chance of being rated high-risk in an audit for missing processes.
- **Applies when**: Wallet companies with embedded wallets, MPC wallets, or server-side shares/custody
- **Verify**: Produce and archive a gap list against each CCSS aspect.
- **Source**: CryptoCurrency Security Standard (CCSS), CryptoCurrency Certification Consortium (C4)
