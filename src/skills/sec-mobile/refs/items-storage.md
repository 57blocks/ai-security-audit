# sec-mobile items: Storage and data leakage (MASVS-STORAGE)

Part of [sec-mobile](../SKILL.md). Each item starts at its `### MOB-NN` heading; read to the next `###` heading. Severity scale: [severity.md](../../sec-core/severity.md).

### MOB-01 Sensitive data in plaintext key-value storage · default P1 (P0 for private keys/mnemonics, see WAL-02)
- **What to look for**: `SharedPreferences`/`DataStore`, `UserDefaults`/`@AppStorage`, RN `AsyncStorage`, `react-native-mmkv` without `encryptionKey`, Flutter `shared_preferences`/`get_storage`/unencrypted Hive box, `redux-persist` persisting state that contains tokens, writing `token|refresh|password|pin|secret|cookie|session`.
- **How to confirm**: search for the intersection of storage APIs and sensitive key names; on an emulator run `adb shell run-as <pkg> cat shared_prefs/*.xml`, read `Library/Preferences/*.plist`.
- **False positives**: only non-sensitive preferences are stored (theme, language, onboarding-complete flag).
- **Fix**: put tokens in Keychain/Keystore-wrapped storage (`flutter_secure_storage`, `expo-secure-store`, `react-native-keychain`, iOS `SecItemAdd`).
- **Source**: OWASP MASVS-STORAGE-1; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-insecure-data-storage-in-mobile; affaan-m/ECC@b38be6a7 .cursor/rules/swift-security.md "Secret Management"

### MOB-02 Improper iOS Keychain accessibility class and access control · default P2 (P1 for wallet keys)
- **What to look for**: `kSecAttrAccessibleAlways*` (deprecated); `AfterFirstUnlock` used for high-value items; missing `ThisDeviceOnly`, so items migrate with encrypted backups/new devices; `kSecAttrSynchronizable = true` syncing to iCloud Keychain; high-value items without `SecAccessControl` (`.biometryCurrentSet`/`.userPresence`).
- **How to confirm**: inspect the `SecItemAdd` dictionary or wrapper library options; on a jailbroken device use Objection `ios keychain dump` to view attributes.
- **False positives**: low-value tokens that background refresh must read while locked use `AfterFirstUnlockThisDeviceOnly` (must be justified).
- **Fix**:
  ```swift
  let ac = SecAccessControlCreateWithFlags(nil, kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly, .biometryCurrentSet, nil)!
  let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrAccount as String: "seed",
                          kSecAttrAccessControl as String: ac, kSecValueData as String: data]
  ```
- **Source**: OWASP MASVS-STORAGE-1, MASVS-CRYPTO-2; Apple Developer Documentation "Restricting keychain item accessibility"; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-ios-app-security-assessment

### MOB-03 Android Keystore misuse / reliance on deprecated EncryptedSharedPreferences · default P2 (P1 for wallet keys)
- **What to look for**: a self-generated AES key Base64-encoded into prefs (key stored next to ciphertext); not using the `AndroidKeyStore` provider; high-value keys without `setUserAuthenticationRequired` and no attempt at `setIsStrongBoxBacked`; new code pulling in `androidx.security:security-crypto` (**all APIs deprecated** since 1.1.0-alpha07; the official guidance is to use platform APIs + Keystore directly); `react-native-encrypted-storage` (no releases since 2022, built on EncryptedSharedPreferences).
- **Also check**: raw key material written as files counts as "key stored next to ciphertext" on both platforms: vault keys or TLS CA private keys as files in iOS `Documents`/`Library` (also included in backups) or Android `filesDir`, instead of Keychain/Keystore-wrapped storage (P1 when the key protects the user's vault or MitM-capable CA). Key generation, unwrap and load must fail closed: a `catch` that logs and returns `null`/an empty key, after which callers store or encrypt without a valid key, is a finding (P2; P1 if data is then written unencrypted). Source: Tella 3.0 audit https://tella-app.org/fr/assets/files/2026.07%20-%20Horizontal%20x%20Convocation%20Research+Design%20%20A%20Comprehensive%20Security%20Audit%20for%20Tella%203.0.0+-88536eebfe781b0c58f5df54006b3c51.pdf TELLA3-008, TELLA3-004; Ceno/Ouinet https://7asecurity.com/reports/pentest-ouinet-ceno-RC1.2b.pdf OUI-01-010
- **How to confirm**: search for `KeyGenParameterSpec`, `KeyStore.getInstance("AndroidKeyStore")`, `EncryptedSharedPreferences`, `MasterKey`.
- **False positives**: existing code using EncryptedSharedPreferences with no known vulnerability: still functional, record a P3 migration recommendation, do not report high.
- **Fix**: generate a non-exportable AES-GCM key in Keystore and use it to encrypt data stored in DataStore/files; or use a maintained wrapper (`flutter_secure_storage` v10+ has moved off Jetpack Security).
  ```kotlin
  KeyGenParameterSpec.Builder("k", PURPOSE_ENCRYPT or PURPOSE_DECRYPT)
    .setBlockModes(BLOCK_MODE_GCM).setEncryptionPaddings(ENCRYPTION_PADDING_NONE).setKeySize(256).build()
  ```
- **Source**: OWASP MASVS-CRYPTO-2; AndroidX Security release notes (security-crypto 1.1.0-alpha07, 2025-04-09); Android Developers "Android Keystore system"

### MOB-04 Data left behind after reinstall and logout · default P2
- **What to look for**: iOS Keychain items survive uninstall, so after reinstall the app is automatically "logged in" or reuses the old wallet; logout/account switch clears memory only, not Keychain/DB/WebView cookies/cached images/push token binding.
- **Also check**: in multi-account apps, removing one account must delete its database rows, files, keys and cached media, and must finish even when the server call times out. Source: Trail of Bits, OpenArchive Save Android TOB-OA-AND-5 (https://github.com/trailofbits/publications/blob/master/reviews/2022-12-openarchivesaveandroid-securityreview.pdf)
- **How to confirm**: log in → uninstall → reinstall and check whether login is skipped; after A logs out and B logs in, check whether B can see A's data.
- **False positives**: the product explicitly requires restoring the wallet after reinstall (with user re-authentication to unlock).
- **Fix**: on first launch (no `hasLaunched` flag in `UserDefaults`) delete this app's Keychain items; a single logout cleanup function covers all storage and calls server-side revocation.
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 DESKTOP-MOBILE-AND-LOCAL-IPC.md "Account switch, logout, and device restore leakage"; OWASP MASVS-STORAGE-2

### MOB-05 Local databases and files unencrypted or with wrong protection class · default P2 (P1 when containing ID documents/transaction details/tokens)
- **What to look for**: SQLite/Room/Core Data/Realm/Hive/sqflite storing PII, chats or transaction records in plaintext; files written to Android external storage (`getExternalStorageDirectory`, `requestLegacyExternalStorage`); `MODE_WORLD_READABLE`, `setReadable(true,false)`; iOS files without `.completeFileProtection`.
- **Also check**: pass the SQLCipher/Realm key as `byte[]`/`char[]` through the library's key API (not a `String` interpolated into `PRAGMA key`/SQL) and wipe it after opening. Source: Tella 3.0 audit https://tella-app.org/fr/assets/files/2026.07%20-%20Horizontal%20x%20Convocation%20Research+Design%20%20A%20Comprehensive%20Security%20Audit%20for%20Tella%203.0.0+-88536eebfe781b0c58f5df54006b3c51.pdf TELLA3-012
- **How to confirm**: export `databases/` and `Documents/` from an emulator; Lint `WorldReadableFiles`, `SetWorldReadable`, `SensitiveExternalPath`.
- **False positives**: cached public data (market prices, announcements).
- **Fix**: SQLCipher (`sqflite_sqlcipher`, `net.zetetic:sqlcipher-android`) or Realm encryption with the key in Keystore/Keychain; iOS `try data.write(to: url, options: .completeFileProtection)`; use only app-private directories.
- **Source**: OWASP MASVS-STORAGE-1; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-insecure-data-storage-in-mobile "Analyze SQLite Databases"

### MOB-06 Backup and device migration carry out sensitive data · default P2 (P1 for wallet files/keys)
- **What to look for**: `android:allowBackup` omitted (defaults to true) with no `dataExtractionRules`/`fullBackupContent` exclusions; with targetSdk 31+, `allowBackup="false"` **no longer blocks device-to-device transfer**, which must be excluded under `<device-transfer>` in `dataExtractionRules`; iOS `Documents/` and `Application Support/` go into iCloud/computer backups by default without `isExcludedFromBackup`.
- **How to confirm**: check the merged manifest (`build/intermediates/merged_manifests`); Lint `DataExtractionRules`, `AllowBackup`.
- **False positives**: all backed-up content is encrypted with a non-exportable Keystore key (it cannot be decrypted after restore; that is an availability issue).
- **Fix**:
  ```xml
  <application android:allowBackup="false" android:dataExtractionRules="@xml/data_extraction_rules" ...>
  <!-- data_extraction_rules.xml: <cloud-backup><exclude domain="sharedpref" path="."/>...</cloud-backup>
       <device-transfer><exclude domain="database" path="."/>...</device-transfer> -->
  ```
- **Source**: OWASP MASVS-STORAGE-2; Android Developers "Back up user data with Auto Backup", "Behavior changes: Apps targeting Android 12"

### MOB-07 Logs and crash reporting leak data in release builds · default P2 (P1 for tokens/passwords/mnemonics in logs; mnemonics see WAL-06)
- **What to look for**: `Log.d/i`, `println`, `NSLog`, `print` (Flutter `print`/`debugPrint` still write to logcat in release), RN `console.log` (writes to the system log in release), OkHttp `HttpLoggingInterceptor.Level.BODY`, Dio `LogInterceptor`, Alamofire event logging enabled in release; Crashlytics/Sentry custom keys carrying tokens.
- **How to confirm**: run the login flow on a release build and watch `adb logcat` / Console.app; Lint `LogInfoDisclosure` (requires the security lint library).
- **False positives**: log calls wrapped in `if (BuildConfig.DEBUG)`/`kDebugMode`/`__DEV__`/`#if DEBUG` or removed by R8/a babel plugin, when the release artifact cannot contain them. Tokens or passwords logged in debug builds only go into the P3 hardening list (debug builds reach testers and CI logs), not into `dismissed`.
- **Also check**: logging that is not an obvious `Log.d(token)`: object/enum interpolation, `toString()`/`description` of models, system APIs that log their own arguments (`canOpenURL`), app log files shared with support, crash breadcrumbs. Trace sensitive sources to those sinks with MOB-58.
- **Fix**: R8 `-assumenosideeffects class android.util.Log { *; }`; RN `babel-plugin-transform-remove-console`; iOS `os_log` with `%{private}@`; network logging in Debug builds only; scrub in Sentry `beforeSend` (WEB-56).
- **Source**: OWASP MASVS-STORAGE-2; affaan-m/ECC@b38be6a7 agents/flutter-reviewer.md "Sensitive logging"; Android Lint LogInfoDisclosure

### MOB-08 Screenshots, screen recording and background snapshots · default P2 (P2 for wallet/payment screens, WAL-08)
- **What to look for**: mnemonic, private key, card number, OTP or balance screens without Android `FLAG_SECURE`; iOS `sceneWillResignActive`/`applicationWillResignActive` adds no overlay, so the app switcher snapshot shows sensitive content; iOS does not observe `UIScreen.capturedDidChangeNotification` to handle recording/mirroring.
- **How to confirm**: take a screenshot on a sensitive screen, background the app and check the multitasking preview, start screen recording.
- **False positives**: screens with no sensitive content.
- **Fix**: `window.setFlags(FLAG_SECURE, FLAG_SECURE)` (sensitive screens only is enough); on iOS cover with a blur view when resigning active and hide content when `isCaptured`. iOS has no official screenshot-blocking API, so rely on masking.
- **Source**: OWASP MASVS-PLATFORM-3; sec-wallet-dapp WAL-08

### MOB-09 Clipboard leakage · default P2 (WAL-07)
- **What to look for**: copying OTPs/mnemonics/private keys/tokens; iOS `UIPasteboard.general.string = secret` without `localOnly` and expiration (Universal Clipboard syncs to Macs on the same account); Android not marking content as sensitive (13+ shows clipboard previews); reading the clipboard silently at launch.
- **Also check**: Android marks clips sensitive with `ClipDescription.EXTRA_IS_SENSITIVE` (API 33; on Android 12 and lower set the string extra `"android.content.extra.IS_SENSITIVE"`), which hides the content from the clipboard preview; iOS `.localOnly` keeps the item off Universal Clipboard and `.expirationDate` removes it later. Apps that let users paste a destination (wallet address, IBAN, payee) must re-display the full pasted value and ask for confirmation before acting, because clipper malware swaps copied addresses; a silent paste straight into a send/confirm step is a P2 finding (WAL-07).
- **How to confirm**: inspect the copy implementation; on iOS 16+ reading the clipboard triggers a system prompt, which is a useful signal.
- **False positives**: only public addresses are copied (but pasted addresses need full re-verification, see WAL-07/40).
- **Fix**:
  ```kotlin
  clip.description.extras = PersistableBundle().apply { putBoolean(ClipDescription.EXTRA_IS_SENSITIVE, true) }
  ```
  iOS `UIPasteboard.general.setItems([[UTType.plainText.identifier: s]], options: [.localOnly: true, .expirationDate: Date().addingTimeInterval(60)])`.
- **Source**: OWASP MASVS-STORAGE-2, MASVS-PLATFORM-3; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-ios-app-security-assessment (pasteboard monitor)

### MOB-10 Keyboard cache, third-party keyboards and autofill · default P3 (P2 for mnemonic/private key input)
- **What to look for**: mnemonic/password fields with autocorrect and predictive input enabled; iOS not rejecting third-party keyboards; Android without `textNoSuggestions`/`importantForAutofill="no"`; Flutter `TextField` without disabling `enableSuggestions`/`autocorrect`.
- **How to confirm**: after typing, check whether keyboard suggestions have learned the content.
- **False positives**: ordinary text fields.
- **Also check**: paste policy. Allow paste and password-manager autofill into password and OTP fields (NIST SP 800-63B, WCAG 2.2 SC 3.3.8 Accessible Authentication); blocking them pushes users to weaker passwords. Do **not** report "paste allowed in password field". The opposite direction is the risk: copying out of secret displays (seed phrase, private key, recovery codes) should be blocked or warned, and those views should not be selectable text (see MOB-09, WAL-07).
- **Fix**: iOS `autocorrectionType = .no`, `spellCheckingType = .no`, `isSecureTextEntry`; AppDelegate `shouldAllowExtensionPointIdentifier` returns `false` for `.keyboard` (wallets); Android `inputType="textPassword|textNoSuggestions"`; Flutter `autocorrect: false, enableSuggestions: false`.
- **Source**: OWASP MASVS-STORAGE-2; sec-wallet-dapp WAL-08

### MOB-11 Notifications, widgets and lock screen expose sensitive content · default P3 (P2 for OTPs/balances/transaction verification codes)
- **What to look for**: push bodies containing OTPs, full balances or counterparties; iOS Widgets/Live Activities, Android lock screen notifications with `VISIBILITY_PUBLIC`; notification actions ("Confirm transaction") executable directly from the lock screen.
- **How to confirm**: trigger a push / view widgets while the device is locked.
- **False positives**: content is only "You have a new message".
- **Fix**: push carries only an ID and the app fetches details; Android `setVisibility(VISIBILITY_PRIVATE)` + `setPublicVersion`; sensitive notification actions require unlock (iOS `.authenticationRequired`).
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 DESKTOP-MOBILE-AND-LOCAL-IPC.md "Pending-action and user-presence confusion"; OWASP MASVS-PLATFORM-3

### MOB-12 HTTP cache, WebView storage and temp files left behind · default P3
- **What to look for**: `URLCache` caching API responses with PII (`Cache.db`); OkHttp `Cache` caching responses with `Authorization`; WebView localStorage/cookies retained after logout; exported PDFs/images left in `tmp`/`cache`/photo library.
- **How to confirm**: after logout, inspect `Library/Caches`, `app_webview/`, `cache/`.
- **False positives**: responses already carry `Cache-Control: no-store`.
- **Fix**: server sends `Cache-Control: no-store` on sensitive endpoints; iOS uses `URLSessionConfiguration.ephemeral` for sensitive sessions; on logout call `WKWebsiteDataStore.removeData`, `CookieManager.removeAllCookies`; delete temp files after use.
- **Source**: OWASP MASVS-STORAGE-2; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-insecure-data-storage-in-mobile

### MOB-58 Sensitive values reach logs through generic interpolation and API side effects · default P2 (also for passwords or message content in the on-device log, which needs device access or a user-shared log; P1 when the sink ships credentials or private content off-device automatically, e.g. crash/analytics backends or remote log upload; P3 when only reachable in debug builds)
- **What to look for**: treat it as data flow, **sensitive source → log sink**. Sources: credentials, tokens, OTPs, message/chat text, URLs carrying tokens, decrypted payloads, auth-flow or session state. Sinks: (1) *generic interpolation*: Swift `"\(state)"` of an enum with associated values (`.verifyCode(email:, password:)`) or a struct (default description prints every stored property), Kotlin `data class` `toString()`, Java `toString()`/Gson-dumped request objects, `String(describing:)`/`dump()`, `"$response"`; (2) *log APIs with redaction turned off*: `Logger`/`os_log` with `privacy: .public` or `%{public}@`, `NSLog` (unified log, never redacted), `Log.*`/Timber, custom loggers (CocoaLumberjack, SwiftyBeaver, in-house file loggers) that write to app files offered as "send logs to support"; (3) *system or library APIs that log their arguments*: iOS `UIApplication.canOpenURL` logs the URL it is given when the check fails, so passing message text or any user content through `URL(string:)` → `canOpenURL` writes it to the unified log; network client loggers (OkHttp `HttpLoggingInterceptor` without `redactHeader`, Alamofire `EventMonitor`, Dio `LogInterceptor`); (4) *cross-layer forwarding*: RN `console.*` and Flutter `print`/`debugPrint`/`log` reach logcat/os_log in release; (5) *crash/analytics*: Crashlytics `log`/custom keys, Sentry breadcrumbs (HTTP URLs with query tokens, navigation params, console capture), analytics event properties.
- **How to confirm**: list sensitive types first (auth step enums, credential structs, message models), then grep every interpolation of them into a log call (`log\.(debug|info|warn|error)\(.*\\\(`, `Log\.[dviwe]\(.*\$`); check whether the type defines a redacting `description`/`CustomStringConvertible`/`CustomDebugStringConvertible` or overrides `toString()`. Grep `canOpenURL(` and trace whether the argument can be arbitrary user/remote text rather than a fixed scheme. Who can read: Android logcat needs adb or a bug report (other apps lost `READ_LOGS` in 4.1); iOS unified log needs a paired Mac or a sysdiagnose; app log files leave when the user shares them. Device check: run the flow on a release build with Console.app / `adb logcat` / the exported log bundle.
- **False positives**: values already redacted (`privacy: .private`/default dynamic-string redaction in `Logger`, a custom `description` printing only the case name, `redactHeader("Authorization")`); identifiers that are not secrets (user ID, message ID); `canOpenURL` called only with constant schemes; `print` on iOS of non-secret values (stdout only, not in the device log); a credential passed to `print` in a release build is still P3, since stdout redirection or an attached console cannot be ruled out (Trail of Bits, OpenArchive Save iOS TOB-OA-iOS-6, https://github.com/trailofbits/publications/blob/master/reviews/2022-10-openarchivesaveios-securityreview.pdf).
- **Fix**: give sensitive enums/structs a redacting description and log case names only; prefer `Logger` with default privacy and never mark secrets `.public`; extract real links with `NSDataDetector` before `canOpenURL`/`open`; strip query/fragment from URLs in breadcrumbs and scrub in Sentry `beforeSend`/`beforeBreadcrumb`; route all logging through one wrapper that is compiled out or redacting in release.
  ```swift
  extension AuthStep: CustomStringConvertible {   // log the case name, never the associated values
    var description: String { switch self { case .enterCode: return "enterCode"; case .reauthenticate: return "reauthenticate" } }
  }
  ```
- **Source**: OWASP MASVS-STORAGE-2, MASVS-PRIVACY-1; Apple Developer Documentation "Logger" / "OSLogPrivacy", "canOpenURL(_:)"; harshdhamaniya/mobile-security-skill@9edac3bd skills/mobile-security-skill/references/taint-analysis.md "Leak sinks"; GHSA-pj5p-96xx-hc7m (CVE-2025-49846), GHSA-p9pv-h29j-jvqm; bench mobile-3 (tuning)

### MOB-59 Data scope across users, profiles and Direct Boot · default P3 (P2 when tokens or keys are kept in device-protected storage or exposed across profiles)
- **What to look for**: Android Direct Boot: `android:directBootAware="true"` components, `createDeviceProtectedStorageContext()`/`moveSharedPreferencesFrom`/`moveDatabaseFrom` holding session tokens, keys or message content (device-protected storage is decryptable after boot without the user's credential); Keystore keys protecting such data without `setUnlockedDeviceRequired(true)` (API 28). Multi-user, work profile, Private Space (Android 15) and OEM app clones/"dual apps": server binding keyed on `ANDROID_ID` or a device ID (differs per user/profile), shared external/media storage used for secrets, cross-profile intents or `CrossProfileApps` handing data to the personal side, an MDM-managed app writing corporate data where the personal profile can read it. iOS: shared Keychain access groups (`keychain-access-groups`) keep items after one app of the team is removed; reinstall residue is MOB-04.
- **How to confirm**: grep the manifest for `directBootAware` and code for `isDeviceProtectedStorage`/`createDeviceProtectedStorageContext`, then list what is written there; check which data must work before first unlock (alarms, incoming calls) and whether secrets came along. For profiles, check external storage writes (MOB-05) and cross-profile APIs; device check: `adb shell pm create-user`/a work profile, install in both and compare visible data.
- **False positives**: only non-sensitive state needed before unlock (alarm times, a "locked" placeholder notification); data in credential-encrypted storage (the default); profile-separated app-private storage, which Android already isolates per user.
- **Fix**: keep secrets in credential-encrypted storage and defer work until `ACTION_USER_UNLOCKED`; use `setUnlockedDeviceRequired(true)` on keys for sensitive data; bind sessions to a Keystore/Keychain key rather than a device identifier; do not store secrets on shared storage.
- **Source**: OWASP MASVS-STORAGE-1, MASVS-STORAGE-2; Android Developers "Support Direct Boot mode", "KeyGenParameterSpec.Builder.setUnlockedDeviceRequired", "Work profiles"; harshdhamaniya/mobile-security-skill@9edac3bd skills/mobile-security-skill/references/advanced-attacks.md ADV-21, references/storage-crypto.md STO-18, references/manifest-plist.md MAN-15
