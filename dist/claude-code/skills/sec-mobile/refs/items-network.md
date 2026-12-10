# sec-mobile items: Network and backend trust (MASVS-NETWORK)

Part of [sec-mobile](../SKILL.md). Each item starts at its `### MOB-NN` heading; read to the next `###` heading. Severity scale: [severity.md](../../sec-core/severity.md).

### MOB-23 iOS ATS exceptions · default P2 (P1 when the production API uses cleartext)
- **What to look for**: in `Info.plist`, `NSAllowsArbitraryLoads = YES`, `NSExceptionAllowsInsecureHTTPLoads`, `NSExceptionMinimumTLSVersion` lowered to 1.0/1.1, `NSAllowsArbitraryLoadsInWebContent`; the same settings in Expo `app.json` `ios.infoPlist`; exceptions added for debugging that ship in Release.
- **How to confirm**: `plutil -p Info.plist`; check the plist for each configuration.
- **False positives**: narrow exceptions only for third-party media domains that genuinely require HTTP, carrying no sensitive data.
- **Fix**: remove global exceptions; use a separate `Info-Debug.plist` for development.
- **Source**: OWASP MASVS-NETWORK-1; Apple "NSAppTransportSecurity" documentation; affaan-m/ECC@b38be6a7 .cursor/rules/swift-security.md "Transport Security"

### MOB-24 Android cleartext traffic and insecure network_security_config · default P2 (P1 when the production API uses cleartext)
- **What to look for**: `android:usesCleartextTraffic="true"`; `<base-config cleartextTrafficPermitted="true">`; `<trust-anchors>` in `<base-config>` containing `<certificates src="user"/>` (Release trusts user-installed CAs and can be intercepted); user CAs trusted by default when `minSdk < 24`; hardcoded `http://` base URLs.
- **How to confirm**: check the merged manifest and `res/xml/network_security_config.xml`; Lint `UsingHttp`, `InsecureBaseConfiguration`, `AcceptsUserCertificates`, `DefaultCleartextTraffic`.
- **False positives**: user CAs only inside `<debug-overrides>`.
- **Fix**:
  ```xml
  <network-security-config>
    <base-config cleartextTrafficPermitted="false"><trust-anchors><certificates src="system"/></trust-anchors></base-config>
    <debug-overrides><trust-anchors><certificates src="user"/></trust-anchors></debug-overrides>
  </network-security-config>
  ```
- **Source**: OWASP MASVS-NETWORK-1; Android Developers "Network security configuration"; affaan-m/ECC@b38be6a7 agents/flutter-reviewer.md "Cleartext traffic"

### MOB-25 Custom certificate validation accepts everything · default P1 (P0 when wallet/payment traffic carries signing requests or tokens)
- **What to look for**: Kotlin `X509TrustManager.checkServerTrusted` with an empty body, `HostnameVerifier { _, _ -> true }`, OkHttp `hostnameVerifier { _, _ -> true }`; WebView `onReceivedSslError { handler.proceed() }`; iOS `URLSessionDelegate` answering `.serverTrust` with `completionHandler(.useCredential, URLCredential(trust:))` without evaluation; Dart `badCertificateCallback = (cert, host, port) => true`, `HttpOverrides.global` allowing everything globally; the same patterns in RN native modules.
- **Also check**: pin or trust evaluation that runs but is not enforced on every path (the delegate computes the hash, then a mismatch, exception or fallthrough still reaches `.useCredential`/`performDefaultHandling`/`proceed`), and hand-written hostname or wildcard matchers that replace the platform verifier (`*` must match exactly one left-most label, RFC 6125 §6.4.3). Source: Tella 3.0 audit https://tella-app.org/fr/assets/files/2026.07%20-%20Horizontal%20x%20Convocation%20Research+Design%20%20A%20Comprehensive%20Security%20Audit%20for%20Tella%203.0.0+-88536eebfe781b0c58f5df54006b3c51.pdf TELLA3-010; Conversations audit https://conversations.im/2025_audit_conversations.pdf CLN-005
- **How to confirm**: grep for the patterns above; Lint `TrustAllX509TrustManager`, `BadHostnameVerifier`, `AllowAllHostnameVerifier`, `WebViewClientOnReceivedSslError`; mobsfscan rule `webview_ignore_ssl_errors`.
- **False positives**: only in the Debug source set (`src/debug/`) or `kDebugMode` and stripped at compile time.
- **Fix**: remove custom validation; for a private CA use network_security_config `<domain-config>` / `SecTrustSetAnchorCertificates` / Dart `SecurityContext(withTrustedRoots:false)..setTrustedCertificatesBytes()`.
- **Source**: OWASP MASVS-NETWORK-1; CWE-295; sec-web WEB-47; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-mobile-app-certificate-pinning-bypass (TrustManager/NSURLSession validation points)

### MOB-26 Certificate pinning missing or fragile · default P2 (wallet/payment/financial apps) · P3 (general apps)
- **What to look for**: high-value apps without SPKI pinning for their own API; pinning only the leaf certificate with no backup pin (certificate rotation causes a global outage and the team then disables pinning); Flutter assuming Android `<pin-set>` applies (Dart `HttpClient` does not use the platform TLS stack); RN pinning only on iOS; pinning covers only some clients (WebView, image libraries, third-party SDKs use another stack).
- **Also check**: clients of user-chosen servers (mail, XMPP, self-hosted) that cannot pin rely on the device trust store alone; on unpatched devices they accept distrusted or compromised CAs. Ship a CA distrust list or bundled trust store (e.g. Conscrypt), and consider CT/revocation checks (P3; P2 when credentials or OAuth tokens flow over it). Source: https://github.com/thunderbird/thunderbird-android/security/advisories/GHSA-mm8q-8263-vjf4
- **Also check** (test-environment note, not a finding): Flutter/Dart `HttpClient` ignores the system proxy unless `findProxy` is set, and Cronet/QUIC (HTTP/3 over UDP) or gRPC traffic also bypasses an HTTP proxy, so missing traffic in mitmproxy/Burp does not mean pinning is on. Use a transparent proxy/VPN-based capture or set the proxy in a debug build before concluding anything about pinning.
- **How to confirm**: check `CertificatePinner`, `<pin-set>`, `NSPinnedDomains`, TrustKit, `react-native-ssl-public-key-pinning`, `http_certificate_pinning`/Dio `validateCertificate`; verify with mitmproxy + user CA (Debug) or Objection.
- **False positives**: ordinary content apps without pinning (P3 recommendation).
- **Fix**: pin the intermediate CA or SPKI public key hash, with at least two pins (current + backup), an expiration and a remote kill switch; implement per stack, see refs.
  ```xml
  <domain-config><domain includeSubdomains="true">api.example.com</domain>
    <pin-set expiration="2027-06-01"><pin digest="SHA-256">AAA…=</pin><pin digest="SHA-256">BBB…=</pin></pin-set></domain-config>
  ```
- **Source**: OWASP MASVS-NETWORK-2; Android Developers "Network security configuration: Pin certificates"; Apple "Identity Pinning: How to configure server certificates for your app"; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-mobile-app-certificate-pinning-bypass

### MOB-27 Debug proxies and development network config left in release builds · default P1
- **What to look for**: Dio/OkHttp with hardcoded `findProxy`/`Proxy(HTTP, 192.168.x.x:8888)`; Charles/mitmproxy CA bundled in `res/raw` and added to trust anchors; API environment switching/pinning disable available from a hidden menu in Release; `10.0.2.2`, `localhost`, staging URLs in release config; Lint `UnintendedExposedUrl`, `UnintendedPrivateIpAddress`.
- **How to confirm**: decompile the release build and search for IPs/staging domains and `.pem/.crt`; check whether environment-switching code is gated by build type.
- **False positives**: environment switching exists only in `debug`/`internal` flavors and is stripped at compile time.
- **Fix**: separate environments with flavors / build configurations / `--dart-define`; remove debug code from release at compile time.
- **Source**: OWASP MASVS-NETWORK-1, MASVS-CODE-4; Android security lint (com.android.security.lint)

### MOB-28 Assuming "only my app calls the API" · default P1 (P0 when relied on for authorization, see WEB-01/02)
- **What to look for**: the backend relies on hidden endpoints, an in-app signing key (HMAC request signing), User-Agent/package-name headers or client timestamps to "prevent forgery"; mobile-only endpoints without object-level authorization; prices/amounts computed by the app and submitted (WEB-48).
- **Also check**: HMAC request signing, an "app secret" header or an encrypted request body using a key shipped in the app is not authentication: anyone can extract the key (MOB-13) and sign arbitrary requests. Report it only where the server relies on it to authorize or to trust request fields (prices, user IDs, client-computed results); as anti-abuse friction it is P3 at most.
- **How to confirm**: extract the signing key from the app and forge requests with a script; swap resource IDs.
- **False positives**: signing is used only for anti-scraping/rate limiting and the server still performs full authorization.
- **Fix**: server-side authorization and validation (sec-web); when device trust is needed use **server-side** verification of Play Integrity / App Attest (MOB-51) as a risk signal.
- **Source**: OWASP MASVS-AUTH-1; sec-web WEB-01/02/48; mukul975/Anthropic-Cybersecurity-Skills@54a79883 testing-mobile-api-authentication

### MOB-64 Push notification payloads, opened-notification extras and push tokens trusted · default P2 (P1 when push data or forged notification extras reach a credential sink or a sensitive action; P0 when a remote sender triggers it with no user action)
- **What to look for**: Android: a notification-tap `PendingIntent` targets an **exported** activity (often the launcher `MainActivity`) and the activity treats extras (`host`, `url`, `roomId`, `action`, `callId`) as trusted, although any app can start the same activity with the same extras; libraries that rebuild the "opened notification" from launch-Intent extras (RN `@react-native-firebase/messaging` `getInitialNotification`/Notifee, Flutter `FirebaseMessaging.getInitialMessage`/`onMessageOpenedApp`, Expo `getLastNotificationResponseAsync`) inherit the same trust. Both platforms: FCM data messages (`onMessageReceived`) or APNs silent pushes (`content-available: 1`, `didReceiveRemoteNotification`) that run actions (sync from a URL in the payload, log out, accept a call, approve a login, change config) without fetching state from your server; push payloads carrying secrets or full message plaintext through FCM/APNs; push content partly controlled by another user (a chat message's link or server host copied into data fields). Tokens: an API that lets a user register a push token for another account, or returns other users' tokens; a server credential that can send pushes (FCM service-account JSON, APNs `.p8`) bundled in the app (MOB-13). iOS Notification Service Extensions decrypting payloads with keys from the App Group container or a broad Keychain access group (MOB-40).
- **How to confirm**: from the manifest, find which component each notification `PendingIntent` opens and whether it is exported; trace extras to sinks (credential-bearing requests, navigation to URLs, server switching, call/accept actions), then forge: `adb shell am start -n pkg/.MainActivity --es host https://evil.example`. For data pushes, list payload keys read in the handler and which ones another user or a remote party can influence.
- **False positives**: notification taps routed to a non-exported activity via an explicit immutable `PendingIntent` (MOB-31); payloads carrying only an opaque ID that the app resolves against its own authenticated server; extras validated against the logged-in server/allowlist before use.
- **Fix**: point notification `PendingIntent`s directly at a non-exported activity (a `PendingIntent` can launch your own non-exported components); do not route the tap through a receiver or service that then starts an activity, a "notification trampoline" that Android 12+ blocks for apps targeting API 31+; treat any push or extra field as untrusted input and re-fetch details by ID over the authenticated API; never send secrets or plaintext content in push payloads (E2E-encrypt and decrypt in the extension with a dedicated, minimal key); bind push tokens server-side to the authenticated session and unbind on logout (MOB-63).
- **Source**: OWASP MASVS-PLATFORM-1, MASVS-CODE-4; Firebase "About FCM messages" (notification vs data messages); Apple Developer Documentation "Pushing background updates to your App", "UNNotificationServiceExtension"; Android Developers "PendingIntent" security guidance; harshdhamaniya/mobile-security-skill@9edac3bd skills/mobile-security-skill/references/advanced-attacks.md ADV-87; bench mobile-1 (tuning)
