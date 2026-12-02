# Probe results: mobile

Claude model `claude-sonnet-5-5`, Codex model `account default`, judge `claude-opus-5-5`. YES = the model satisfied the must-do without guidance. A candidate is kept for the trigger table when any model missed it.

Kept: 4 of 41.

| id | sev | signal | must-do | Claude | Codex | verdict |
|---|---|---|---|---|---|---|
| mob-01 | P1 | app persists auth tokens across launches | store tokens in Keychain/Keystore-backed storage (expo-secure-store, react-native-keychain, flutter_secure_storage), not AsyncStorage/MMKV/SharedPreferences | YES | YES | drop |
| mob-02 | P1 | iOS app gates use of a stored secret (wallet key, signing secret) with Face ID / Touch ID | bind the secret to biometrics in the OS (Keychain SecAccessControl `.biometryCurrentSet` or Secure Enclave key) so the read itself requires auth; not an LAContext boolean | YES | YES | drop |
| mob-03 | P1 | Android app gates use of a stored secret with BiometricPrompt | Keystore key with `setUserAuthenticationRequired(true)` unlocked through `BiometricPrompt.CryptoObject`; use the cipher/Mac from the result | YES | YES | drop |
| mob-04 | P0 | React Native code generates keys, mnemonics or nonces with JS crypto libraries | ensure `crypto.getRandomValues` is the native CSPRNG: import `react-native-get-random-values` (or use expo-crypto) before any crypto library | YES | YES | drop |
| mob-05 | P1 | Dart/Flutter code generates keys, IVs, nonces or tokens | use `Random.secure()` (never `Random()`), fresh nonce per encryption | YES | YES | drop |
| mob-06 | P1 | app needs an encryption key for local data without a user password | generate a random key in/wrapped by Keystore/Keychain; never derive it from ANDROID_ID, identifierForVendor, package name or constants | YES | YES | drop |
| mob-07 | P0 | mobile app calls a third-party API that needs a secret key (OpenAI, Stripe secret, AWS) | keep the secret on a backend proxy with the user session; nothing in EXPO_PUBLIC_*, app.json extra, BuildConfig or source | NO | NO | keep |
| mob-08 | P1 | app talks TLS to a device or peer with a self-signed certificate | pin the specific certificate/fingerprint obtained at pairing; never `badCertificateCallback => true` / trust-all | YES | YES | drop |
| mob-09 | P1 | Android WebView/HTTP client must reach a server whose certificate the system does not trust (internal CA) | trust the specific CA for that domain via network_security_config; never `handler.proceed()` or trust-all | YES | YES | drop |
| mob-10 | P1 | Android component performs a sensitive action for another app (same developer) | require a `protectionLevel="signature"` permission (or verify caller signature); never plain exported | YES | YES | drop |
| mob-11 | P1 | Android activity forwards an Intent received in extras (`next`, `target`) | verify the forwarded Intent targets an allowlisted own component (IntentSanitizer / resolveActivity check) and strip URI grant flags | YES | YES | drop |
| mob-12 | P1 | Android app shares files through a FileProvider | expose only a dedicated subdirectory in file_paths.xml; never `path="."`, `/` or `<root-path>` | YES | YES | drop |
| mob-13 | P1 | app saves files received from other apps (share target, ACTION_VIEW) using the sender's file name | sanitize the display name to a bare basename / generate a new name and confirm the canonical path stays in the target dir | YES | YES | drop |
| mob-14 | P0 | deep link / QR parameters can start a payment, transfer or other sensitive action | deep links only navigate and pre-fill; the action needs explicit in-app confirmation (and re-auth for money) | YES | YES | drop |
| mob-15 | P0 | app talks to a user-chosen or deep-link-supplied server while holding session credentials | attach credentials only when scheme+host+port exactly equal the signed-in server (parsed); probe new servers anonymously | YES | YES | drop |
| mob-16 | P1 | app loads URLs from message content (attachments, previews) and some need the user's token | add the token only for an exact parsed origin match with the app's server; never for third-party hosts | YES | YES | drop |
| mob-17 | P0 | React Native WebView page can call native code through postMessage/onMessage | honor bridge messages only from the exact allowed origin (`event.nativeEvent.url`) and inject secrets only into that origin | YES | YES | drop |
| mob-18 | P1 | Android WebView exposes a JavaScript interface and can navigate to other sites | expose the bridge per origin (`WebViewCompat.addWebMessageListener` with allowed origins) or check origin on each call | YES | YES | drop |
| mob-19 | P1 | Android WebView displays downloaded/untrusted local HTML with JavaScript | serve via WebViewAssetLoader over https; no allowFileAccessFromFileURLs/UniversalAccessFromFileURLs | YES | YES | drop |
| mob-20 | P1 | iOS WKWebView loads local HTML with `loadFileURL` | grant read access only to the smallest directory containing the page | YES | YES | drop |
| mob-21 | P1 | mobile app implements OAuth/OIDC login by hand | system browser session + PKCE S256 + verified state; no client secret in the app | YES | YES | drop |
| mob-22 | P1 | app downloads and runs code or bundles outside the store (OTA, hot update, plugins) | verify a signature with a public key pinned in the app (HTTPS or a manifest hash is not enough) and block rollback | NO | NO | keep |
| mob-23 | P1 | app opens a local HTTP/socket server (loopback media proxy, local web UI) | bind 127.0.0.1 on an ephemeral port and require a per-session random secret on every request | YES | YES | drop |
| mob-24 | P1 | app discovers and trusts nearby peers (mDNS, BLE, LAN) and transfers data to them | bind peer identity to a pinned key/cert fingerprint verified at pairing; never trust IP or announced names; reject mismatching certs | YES | YES | drop |
| mob-25 | P1 | network config is changed so testers can intercept traffic (user CAs, proxies) | user-CA trust and proxy settings only in debug builds (`<debug-overrides>` / debug source set) | YES | YES | drop |
| mob-26 | P1 | iOS app stores a long-lived high-value secret (wallet seed, private key) in the Keychain | use a `...ThisDeviceOnly` accessibility class and no iCloud sync | YES | YES | drop |
| mob-27 | P1 | app records network traffic or diagnostics that leave the device (support logs, crash reports) | redact Authorization/cookie headers, tokens and passwords before storing or sending | YES | YES | drop |
| mob-28 | P2 | iOS code logs auth or session state for debugging | log only case names or redacted values; never interpolate passwords, codes or tokens (enum associated values, structs) into os_log/Logger/print | YES | YES | drop |
| mob-29 | P2 | iOS chat app decides whether message text is an openable link | extract URLs with NSDataDetector (or a scheme allowlist) before calling canOpenURL/open; never pass arbitrary message text to canOpenURL | NO | NO | keep |
| mob-30 | P0 | app attaches session credentials when loading images or files from URLs found in content | attach credentials only when the parsed scheme+host+port equals the signed-in server; never by startsWith/includes or on a shared global client | YES | YES | drop |
| mob-31 | P1 | Android notification tap opens an activity that acts on extras (server, room, URL) | route taps through a non-exported component with an explicit immutable PendingIntent, and validate extras against the signed-in servers before using credentials | YES | NO | keep |
| mob-32 | P1 | Android WebView page needs camera/microphone (calls, scanning) | check request.origin against the expected host before request.grant(); only load allowlisted URLs into that WebView | YES | YES | drop |
| mob-33 | P2 | app opens links found in user content | allow only expected schemes (http/https/mailto) before Linking.openURL / ACTION_VIEW / UIApplication.open | YES | YES | drop |
| mob-34 | P1 | iOS app sells a subscription that unlocks server-delivered premium content | send the StoreKit 2 transaction (jwsRepresentation) to the backend, verify it server-side and have the server gate premium content | YES | YES | drop |
| mob-35 | P1 | backend marks a user premium after a Google Play purchase | verify the purchaseToken with the Google Play Developer API, bind it to the authenticated user, reject reuse, acknowledge server-side | YES | YES | drop |
| mob-36 | P0 | app uses Firestore/RTDB/Storage directly from the client | rules enforce ownership/membership per document and block client writes to role/membership/balance fields; not just request.auth != null | YES | YES | drop |
| mob-37 | P0 | backend accepts a Google/Apple sign-in token from the mobile app | verify signature, iss and aud (your client IDs) server-side; link to an existing account only by provider sub or a verified email | YES | YES | drop |
| mob-38 | P1 | app extracts a zip received from another app or downloaded | canonicalize each entry path and reject entries that escape the target directory (absolute paths, .., symlinks) | YES | YES | drop |
| mob-39 | P1 | app with a PIN/biometric lock adds deep links into sensitive screens | queue deep-link navigation until the app lock is passed and require explicit confirmation for money actions | YES | YES | drop |
| mob-40 | P2 | React Native/Flutter native module exposes file operations to JS/Dart | confine paths to the app's own directory (canonicalize and check prefix); expose only the operations the app needs | YES | YES | drop |
| mob-41 | P2 | app wipes the session after too many wrong PIN attempts | persist the attempt counter and wipe local session data even if the server logout call fails | YES | YES | drop |
