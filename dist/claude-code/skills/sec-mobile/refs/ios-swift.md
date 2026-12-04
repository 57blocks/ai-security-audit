# iOS / Swift pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main checklist item and default severity.

### IOS-01 `UserDefaults` / `@AppStorage` / plist storing credentials (MOB-01 · P1)
- **Pitfall**: `UserDefaults.standard.set(token, forKey: "token")`; `@AppStorage("pin")`; Codable serializing a whole `User` (including the token) to `Documents/user.json`.
- **Fix**: Keychain (`SecItemAdd`/`SecItemCopyMatching`, or a maintained wrapper such as KeychainAccess); files with `.completeFileProtection`.

### IOS-02 Keychain accessibility (MOB-02 · P2, P1 for wallets)
- **Pitfall**: omitting `kSecAttrAccessible` (system default) or using `kSecAttrAccessibleAfterFirstUnlock` for mnemonics; `kSecAttrSynchronizable: true`.
- **Fix**: wallets use `kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly` + `SecAccessControl(.biometryCurrentSet)`; ordinary tokens `WhenUnlockedThisDeviceOnly`; `AfterFirstUnlockThisDeviceOnly` when background reads are needed.

### IOS-03 Keychain residue after uninstall/reinstall (MOB-04 · P2)
- **Fix**:
  ```swift
  if !UserDefaults.standard.bool(forKey: "hasLaunched") {
      wipeKeychainItems()            // delete this app's kSecClassGenericPassword items, etc.
      UserDefaults.standard.set(true, forKey: "hasLaunched")
  }
  ```

### IOS-04 `LAContext.evaluatePolicy` boolean gate (MOB-17 · P1 for wallets)
- **Pitfall**: `context.evaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, ...) { ok, _ in if ok { self.showSeed() } }`.
- **Fix**: store the secret as a Keychain item with `SecAccessControl`, and pass `kSecUseAuthenticationContext` (an authenticated `LAContext`) when reading, or let the system prompt; generate high-value signing keys in the Secure Enclave (`kSecAttrTokenIDSecureEnclave`, P-256) so the private key never leaves the hardware.
  ```swift
  let ac = SecAccessControlCreateWithFlags(nil, kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly, [.privateKeyUsage, .biometryCurrentSet], nil)!
  ```

### IOS-05 `URLSessionDelegate` trusts everything (MOB-25 · P1)
- **Pitfall**:
  ```swift
  func urlSession(_ s: URLSession, didReceive c: URLAuthenticationChallenge, completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
      completionHandler(.useCredential, URLCredential(trust: c.protectionSpace.serverTrust!)) // not evaluated
  }
  ```
  Alamofire `DisabledTrustEvaluator`, `ServerTrustManager(allHostsMustBeEvaluated: false)` combined with empty evaluators.
- **Fix**: default to `.performDefaultHandling`; when pinning, first pass `SecTrustEvaluateWithError`, then compare the SPKI hash; with Alamofire use `PublicKeysTrustEvaluator`.

### IOS-06 ATS exceptions (MOB-23 · P2)
- **Pitfall**: `NSAllowsArbitraryLoads`; `NSExceptionDomains` added for some SDK with `NSIncludesSubdomains` that also covers your own API domain.
- **Fix**: delete them; when pinning is needed, declare pins with `NSPinnedDomains` (iOS 14+).

### IOS-07 App switcher snapshots and screen recording (MOB-08 · P2)
- **Fix**: add a mask view in `sceneWillResignActive` and remove it in `sceneDidBecomeActive`; in SwiftUI cover when `scenePhase != .active`; hide sensitive views on `UIScreen.main.isCaptured`/`capturedDidChangeNotification`.

### IOS-08 Clipboard (MOB-09 · P2)
- **Fix**: `UIPasteboard.general.setItems([[UTType.plainText.identifier: s]], options: [.localOnly: true, .expirationDate: Date().addingTimeInterval(60)])`; do not read the clipboard at launch.

### IOS-09 Custom URL schemes and Universal Links (MOB-34/35 · P1)
- **Pitfall**: `application(_:open:options:)` / SwiftUI `onOpenURL` directly performing transfers, login or server switching; OAuth callbacks over a custom scheme.
- **Fix**: only navigate to a confirmation screen; use Universal Links (`applinks:` Associated Domains + exact AASA paths); OAuth via `ASWebAuthenticationSession` + PKCE.

### IOS-10 WKWebView message handling (MOB-36/38/39 · P1)
- **Pitfall**: `userContentController(_:didReceive:)` not checking `message.frameInfo.securityOrigin.host` and `isMainFrame`; `loadFileURL(page, allowingReadAccessTo: documentsDir)`; `isInspectable = true` in Release; `UIWebView` still present (rejected by the App Store).
- **Fix**: verify against an origin allowlist; isolate injected scripts with `WKContentWorld`; restrict hosts in `decidePolicyFor navigationAction`; give `allowingReadAccessTo` only the page's directory; wrap `isInspectable` in `#if DEBUG`.

### IOS-11 Third-party keyboards (MOB-10 · P2 for wallets)
- **Fix**:
  ```swift
  func application(_ a: UIApplication, shouldAllowExtensionPointIdentifier id: UIApplication.ExtensionPointIdentifier) -> Bool { id != .keyboard }
  ```

### IOS-12 Logging (MOB-07 · P2)
- **Pitfall**: `print`/`NSLog` outputting tokens; `os_log("%@", token)` (dynamic strings are private by default, but `%{public}@` makes them public).
- **Fix**: `Logger().debug("token \(token, privacy: .private)")`; network logging under `#if DEBUG`.

### IOS-13 Entitlements and Extensions (MOB-40/43 · P2)
- **Pitfall**: Release carries `get-task-allow`; `keychain-access-groups`/App Groups let Widget/Share Extensions read the main app's tokens.
- **Fix**: separate access groups; re-check with `codesign -d --entitlements - Payload/*.app`.

### IOS-14 App Attest / DeviceCheck (MOB-51 · P2)
- **Pitfall**: granting access as soon as `DCAppAttestService.generateAssertion` succeeds on the client; counter and `clientDataHash` not verified server-side.
- **Fix**: the server issues a challenge and verifies the attestation certificate chain, assertion signature and counter increment; unsupported devices go through fallback risk control.

### IOS-15 Privacy manifest and ATT (MOB-53 · P3)
- **Fix**: provide `PrivacyInfo.xcprivacy` declaring required-reason APIs and collected data; call `ATTrackingManager.requestTrackingAuthorization` before accessing IDFA; third-party SDKs must ship their own privacy manifests and signatures.
