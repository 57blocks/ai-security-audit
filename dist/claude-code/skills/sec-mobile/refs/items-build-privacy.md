# sec-mobile items: Build, release, supply chain, resilience and privacy (MASVS-CODE, MASVS-RESILIENCE, MASVS-PRIVACY)

Part of [sec-mobile](../SKILL.md). Each item starts at its `### MOB-NN` heading; read to the next `###` heading. Severity scale: [severity.md](../../sec-core/severity.md).

### MOB-43 Debuggable release builds or leftover development features · default P1
- **What to look for**: manifest hardcoding `android:debuggable="true"` (Lint `HardcodedDebugMode`); release `buildTypes` with `isDebuggable = true`; iOS Release with `get-task-allow`; RN release including Flipper/dev menu/`__DEV__` backdoors; Flutter debug screens reachable outside `kDebugMode`; "master OTP" or "skip KYC" switches; test account autofill.
- **How to confirm**: `aapt dump badging app.apk | grep debuggable`; `codesign -d --entitlements - App.app`; search for `debugMenu|bypass|skipOtp|backdoor|TEST_MODE`.
- **False positives**: internal/QA flavors that are not published to stores.
- **Also check**: reviewer/demo accounts, OTP or KYC bypass codes, hidden environment switchers and server-side bypasses: MOB-80; signing, provisioning profile, `testOnly` and shipped source maps/symbols in the release artifact: MOB-78.
- **Fix**: debug capabilities only in debug source sets/flavors; release is built by CI, which checks debuggable and entitlements.
- **Source**: OWASP MASVS-CODE-4, MASVS-RESILIENCE-4; sec-web WEB-44; Android Lint HardcodedDebugMode

### MOB-44 Third-party SDK over-collection and supply-chain risk · default P2 (P0 when collecting mnemonics/passwords/card numbers)
- **What to look for**: Session Replay (Sentry, LogRocket, Smartlook, UXCam, etc.) recording input fields and sensitive screens; Analytics auto-capturing text/screenshots; ad/attribution SDKs reading the clipboard, the installed app list or precise location; SDKs bringing in exported components and permissions; versions flagged by Google Play SDK Index (Lint `RiskyLibrary`, `PlaySdkIndexDeprecated`, `OutdatedLibrary`).
- **How to confirm**: list all SDKs and their init parameters and the permissions/components they add to the merged manifest; intercept traffic to see what is reported.
- **False positives**: masking is configured and collection is disabled on sensitive screens.
- **Also check**: SDKs that start before consent/ATT, read the clipboard or photo library at launch, or bundle OCR with no feature behind it (the 2025 SparkCat SDK scanned galleries for recovery-phrase screenshots): MOB-79.
- **Fix**: disable replay on sensitive screens and mask inputs; minimize SDKs and initialize on demand; use only packages from official channels.
- **Source**: OWASP MASVS-CODE-3, MASVS-PRIVACY-1; sec-wallet-dapp WAL-06; Android Lint RiskyLibrary

### MOB-45 Outdated dependencies and platform versions · default P2 (P1/P0 when a reachable known high-severity vulnerability exists, see WEB-55)
- **What to look for**: known vulnerabilities in `pubspec.lock`, `package-lock.json`/`yarn.lock`, `Podfile.lock`, `Package.resolved` or Gradle dependencies; lockfiles not committed; `targetSdkVersion` below Play requirements (Lint `ExpiredTargetSdkVersion`); `minSdk`/iOS Deployment Target too low to enable protections such as MOB-06/31; typosquatted or hallucinated package names.
- **How to confirm**: `osv-scanner scan source -r .` (Gradle needs dependency locking or verification-metadata enabled; CocoaPods is outside its default resolution and must be checked manually); `flutter pub outdated`; `npm audit`.
- **False positives**: the vulnerable code path is unreachable (state the reason).
- **Fix**: commit lockfiles; upgrade; Gradle `dependencyLocking { lockAllConfigurations() }` then `./gradlew dependencies --write-locks`.
- **Source**: OWASP MASVS-CODE-1, MASVS-CODE-3; sec-web WEB-55

### MOB-46 OTA / hot update packages without signature verification · default P1 (P0 for wallet/payment apps)
- **What to look for**: Expo Updates without `codeSigningCertificate`/`codeSigningMetadata`; self-hosted CodePush servers without code signing (`react-native-code-push` is marked deprecated on npm and App Center was retired on 2025-03-31; signing is often dropped during migration); home-grown "download JS bundle/Dart patch/resource pack" relying only on HTTPS without signatures; update channel URLs modifiable via deep links/remote config.
- **How to confirm**: check `app.json` `updates`, `expo-updates` configuration, CodePush `CodePushPublicKey`, and the verification logic after home-grown downloads.
- **False positives**: only non-executable static content (copy, images) is delivered, with full integrity checks.
- **Fix**: Expo: `npx expo-updates codesigning:generate` and configure the certificate and `keyid/alg` in `app.json`; home-grown: Ed25519 signatures + public key pinned in the app + version numbers to prevent rollback; private key in CI secrets/KMS.
- **Source**: OWASP MASVS-CODE-2, MASVS-RESILIENCE-2; Expo "Code signing for EAS Update"; cloudflare/security-audit-skill@c1c8a8c1 DESKTOP-MOBILE-AND-LOCAL-IPC.md "Install, update, and repair path trust"

### MOB-47 Dynamically loading executable code · default P1
- **What to look for**: `DexClassLoader`/`PathClassLoader` loading from external storage or the downloads directory; `System.load(path)` pointing to a writable location (Lint `UnsafeDynamicallyLoadedCode`, `UnsafeNativeCodeLocation`); `JSContext.evaluateScript(downloaded)`, RN runtime `eval` of remote scripts; WebView injecting arbitrary server-delivered JS into bridged pages.
- **How to confirm**: search for `DexClassLoader|System.load\(|evaluateScript|new Function|eval\(`.
- **False positives**: only loads native libraries from `lib/` inside the APK.
- **Fix**: ship code with the store package; when dynamic delivery is required, verify signatures per MOB-46 and store in a private directory. Both Google Play and App Store review guidelines restrict downloading executable code (Review Guideline 2.5.2).
- **Source**: OWASP MASVS-CODE-4, MASVS-RESILIENCE-2; Android Lint UnsafeDynamicallyLoadedCode; App Store Review Guidelines 2.5.2

### MOB-48 Root / jailbreak environment not detected or handled · default P3 (P2 for wallet/payment)
- **What to look for**: high-value apps with no environment detection at all; or a single boolean check (`isRooted()` → dialog) whose result is used only on the client and can be hooked in one step; detection results used to "block login" but never reported to the server.
- **How to confirm**: check the detection library (`freerasp`, `jail-monkey`, `safe_device`, RootBeer, IOSSecuritySuite) and where its result goes.
- **False positives**: not detecting in low-value apps is a reasonable choice.
- **Fix**: report detection results to the server as a risk signal (combined with MOB-51) and restrict sensitive operations (large transfers, mnemonic export) on high-risk devices rather than just showing a dialog; do not treat detection as a substitute for storage encryption.
- **Source**: OWASP MASVS-RESILIENCE-1; mukul975/Anthropic-Cybersecurity-Skills@54a79883 conducting-mobile-app-penetration-test

### MOB-49 Not obfuscated or readable symbols retained · default P3 (P2 for wallet core logic)
- **What to look for**: Android release `isMinifyEnabled = false`; Flutter release without `--obfuscate --split-debug-info`; RN assuming Hermes bytecode equals obfuscation; iOS packaging dSYMs or debug symbols into the IPA; blanket `-keep class ** { *; }` in `proguard-rules.pro`.
- **How to confirm**: open the release APK in jadx; `strings libapp.so`.
- **False positives**: open-source apps.
- **Fix**: R8 full mode + precise keep rules; `flutter build apk --obfuscate --split-debug-info=build/symbols`; upload symbol files to the crash platform and do not ship them in the package. **Obfuscation does not protect secrets** (see MOB-13).
- **Source**: OWASP MASVS-RESILIENCE-3; Android Developers "Shrink, obfuscate, and optimize your app"; Flutter docs "Obfuscating Dart code"

### MOB-50 No anti-tampering / repackaging / dynamic instrumentation detection · default P3 (P2 for wallets)
- **What to look for**: signing certificate digest and install source not verified; no Frida/debugger detection; a repackaged app can call the backend normally.
- **How to confirm**: re-sign with apktool and run it to see whether it is detected.
- **False positives**: already covered by server-side integrity attestation (MOB-51).
- **Fix**: report signature verification and hook detection as signals; put the real enforcement point on the server (MOB-51).
- **Source**: OWASP MASVS-RESILIENCE-2, MASVS-RESILIENCE-4

### MOB-51 Integrity attestation missing or decided on the client · default P2 (P1 when the verdict is parsed on the client and used to grant access)
- **What to look for**: high-value endpoints (sign-up rewards, withdrawals, device binding) without Play Integrity / App Attest; decoding the Integrity token inside the app or only checking "call succeeded"; no binding to a nonce/request hash, so tokens can be replayed; still using the shut-down SafetyNet Attestation.
- **How to confirm**: check whether the token is sent to the backend and the backend calls Google to decrypt it / verifies the Apple attestation and assertion counter.
- **False positives**: low-value apps.
- **Fix**: backend generates a one-time nonce → app obtains the token → backend verifies (Play Integrity server-side decryption; App Attest certificate chain, `clientDataHash`, monotonically increasing counter) → use as a risk signal, not as the sole authorization.
- **Source**: OWASP MASVS-RESILIENCE-1/2; Android Developers "Play Integrity API"; Apple "Establishing your app's integrity" (DCAppAttestService)

### MOB-52 Excessive permission requests · default P3 (P2 when reading contacts/SMS/precise location without need)
- **What to look for**: requesting `READ_SMS` (auto-reading OTPs should use the SMS Retriever / SMS User Consent API instead), `READ_CONTACTS`, `ACCESS_FINE_LOCATION`, `QUERY_ALL_PACKAGES`, `MANAGE_EXTERNAL_STORAGE`; iOS `NS*UsageDescription` entries far exceeding features; requesting all permissions at launch.
- **How to confirm**: compare the merged manifest / Info.plist with actual features.
- **False positives**: the feature genuinely needs it and it is explained.
- **Fix**: request on demand, at the time of use; use alternative APIs (Photo Picker, SMS Retriever, approximate location); remove unused permissions brought in by SDKs (`tools:node="remove"`).
- **Source**: OWASP MASVS-PRIVACY-1; Android Developers "Permissions best practices"

### MOB-53 Tracking SDKs, ATT and privacy declarations inconsistent · default P3 (P2 when PII is uploaded without consent)
- **What to look for**: iOS accessing IDFA without `ATTrackingManager` authorization; missing `PrivacyInfo.xcprivacy` or required-reason APIs (`UserDefaults`, file timestamps, etc.) not declared; Google Play Data safety form not matching actual collection; analytics/ad SDKs initialized before consent.
- **How to confirm**: check SDK initialization timing and the consent flow; the privacy report generated by Xcode.
- **False positives**: no tracking SDKs.
- **Also check**: each required-reason API category the app or its SDKs use (`NSPrivacyAccessedAPICategoryUserDefaults`, `FileTimestamp`, `SystemBootTime`, `DiskSpace`, `ActiveKeyboards`) has an approved reason code in `NSPrivacyAccessedAPITypes`, and `NSPrivacyTracking`/`NSPrivacyTrackingDomains` list the hosts used for tracking. When data actually leaves the device before consent, or an SDK reads photos/clipboard, rate it under MOB-79 instead.
- **Fix**: initialize after consent; complete the privacy manifest and store declarations; users can withdraw consent.
- **Source**: OWASP MASVS-PRIVACY-3, MASVS-PRIVACY-4; Apple "Privacy manifest files", "App Tracking Transparency"

### MOB-54 Excessive collection of device identifiers and PII · default P2
- **What to look for**: collecting IMEI/serial number/MAC (Lint `HardwareIds`) as user IDs; uploading contacts, installed app lists, precise location traces; linking phone number/email/wallet address with advertising IDs and sending them to third parties; PII in URL queries.
- **How to confirm**: intercept traffic to see reported fields; search for `getDeviceId|Build.SERIAL|identifierForVendor|advertisingIdentifier`.
- **False positives**: device fingerprinting necessary for risk control, disclosed in the privacy policy and sent only to your own backend.
- **Fix**: use resettable app-scoped IDs; minimize and anonymize; send only aggregated data to third parties.
- **Source**: OWASP MASVS-PRIVACY-1, MASVS-PRIVACY-2; Android Lint HardwareIds

### MOB-78 Release artifact and signing defects · default P2 (P1 when the release is signed with the Android debug key, an AOSP test key or another publicly known key, or the iOS distribution build carries `get-task-allow` or an enterprise/ad-hoc profile; P0 when the signing private key or keystore password is in the repo, MOB-13) · P3 (`testOnly`, v1-only signing with minSdk ≥ 24)
- **What to look for**: Gradle release `signingConfig signingConfigs.debug` (the React Native template default, meant to be replaced), `enableV1Signing`/`enableV2Signing = false` or old `v2SigningEnabled false`, v1-only signing with `minSdk < 24` (devices below Android 7.0 verify only the v1 JAR signature; Janus CVE-2017-13156 let unpatched 5.0–8.0 devices accept a modified APK as an update of a v1-only app); release keystores (`*.jks`, `*.keystore` other than the template `debug.keystore`) and `storePassword`/`keyPassword` committed in `build.gradle`, `gradle.properties` or Flutter `key.properties`; `android:testOnly="true"`. iOS: Release `*.entitlements` with `get-task-allow`, `ExportOptions.plist` / fastlane `export_method` set to `enterprise`, `ad-hoc` or `development` for the store build. Shipped build output: RN source maps (`*.map`) copied into `android/app/src/main/assets` or the iOS bundle resources, Hermes disabled so the bundle is plain readable JS, secrets in the Hermes bundle (MOB-13, RN-05); Flutter `--split-debug-info` output or obfuscation maps placed under `assets:` or committed; `.env`, service-account JSON, `*.pem` in `assets/`, `res/raw` or pubspec `assets:` (FLT-04).
- **How to confirm**: read the signing and export config per build type/flavor and the CI release job. Optional artifact check (only when an APK/AAB/IPA is in scope): `apksigner verify --print-certs -v app.apk` (which schemes verify; signer DN `CN=Android Debug` means the debug key; compare the cert digest with the store listing); `aapt2 dump badging app.apk` (debuggable, testOnly, sdkVersion) and `aapt2 dump xmltree app.apk --file AndroidManifest.xml` (merged manifest); `bundletool dump manifest --bundle=app.aab`; IPA: `unzip -q app.ipa -d ipa && codesign -d --entitlements - --xml ipa/Payload/*.app` (no `get-task-allow`), `security cms -D -i ipa/Payload/*.app/embedded.mobileprovision` (`ProvisionsAllDevices` = enterprise, `ProvisionedDevices` = development/ad-hoc); `unzip -l` and `grep -rlE '\.map$|BEGIN (RSA |EC )?PRIVATE KEY|sk_live_|AKIA'` over the extracted tree, `strings` on `index.android.bundle`/`libapp.so`.
- **False positives**: Play App Signing re-signs the store build, so the local upload key and scheme settings may not be what users install (mark needs-verification); intentional internal/enterprise builds that never go to the public store; source maps and symbols uploaded to the crash service but excluded from the package.
- **Fix**: release signing only in CI with keys from a secret store or HSM, Play App Signing, v2+v3 signing (v1 kept only while minSdk < 24); raise minSdk to 24+ for high-value apps; Release entitlements without `get-task-allow` and App Store export; never package source maps, symbols or secret files.
- **Source**: OWASP MASVS-CODE-4, MASVS-RESILIENCE-2, MASVS-RESILIENCE-3; Android Developers "APK signature scheme v2", "apksigner"; CVE-2017-13156; Apple TN3125 "Inside Code Signing: Provisioning Profiles"; harshdhamaniya/mobile-security-skill@9edac3bd skills/mobile-security-skill/references/advanced-attacks.md "E. Supply chain and platform frameworks" (ADV-102)

### MOB-79 SDKs collect before consent, or read photos/clipboard covertly · default P2 (P1 when an SDK or app code reads the photo library, clipboard, contacts or precise location without a user-initiated feature, or sends account/wallet/financial identifiers to third parties before consent; P0 when it can harvest recovery phrases, passwords or card data, e.g. OCR over the photo gallery) · P3 (store-declaration mismatch with no data leaving the device, MOB-53)
- **What to look for**: analytics, ads, attribution and session SDKs started before the consent screen or ATT result: calls in `Application.onCreate`, auto-init `ContentProvider`s and `androidx.startup` initializers (Firebase, Facebook), `application(_:didFinishLaunchingWithOptions:)`, or first in RN/Flutter `main`; Firebase `firebase_analytics_collection_enabled` / `FIREBASE_ANALYTICS_COLLECTION_ENABLED` not set false until consent; Facebook `com.facebook.sdk.AutoLogAppEventsEnabled`/`AdvertiserIDCollectionEnabled` (Info.plist `FacebookAutoLogAppEventsEnabled`) left on; AppsFlyer/Adjust/Branch `start` unconditional; consent-mode defaults set to granted. SDK or app code reading `UIPasteboard.general` or `ClipboardManager.getPrimaryClip()` at launch/resume, enumerating `PHAsset`/`MediaStore.Images` with full photo access or `READ_MEDIA_IMAGES` that no feature needs, or bundling text recognition (e.g. ML Kit OCR) unrelated to any feature, the pattern of the SparkCat SDK that scanned galleries for wallet recovery-phrase screenshots. iOS `PrivacyInfo.xcprivacy` without `NSPrivacyTracking`/`NSPrivacyTrackingDomains` for hosts used for tracking (iOS 17+ blocks declared tracking domains when ATT is not granted, so an undeclared domain keeps receiving data) and `NSPrivacyCollectedDataTypes` that do not match what the SDKs send.
- **How to confirm**: trace consent/ATT state → each SDK init call; read the merged manifest for init providers and meta-data; grep SDK names, `requestTrackingAuthorization`, `UIPasteboard`, `getPrimaryClip`, `PHPhotoLibrary`, `MediaStore.Images`, `TextRecognition`; review the Xcode privacy report; optional device check: first launch with consent declined while capturing traffic, any request to analytics or ad hosts is a finding.
- **False positives**: collection disabled by default and enabled only after consent, honouring withdrawal; necessary crash reporting without PII; photos read only through the system picker (PHPicker, Android Photo Picker) on user action; clipboard read only on an explicit paste action.
- **Fix**: turn off auto-init (manifest meta-data, Info.plist keys, `tools:node="remove"` on init providers) and start SDKs after consent/ATT; declare tracking domains and keep declarations true; remove SDKs that read clipboard or photos without a feature, use pickers; wallets also discourage seed screenshots (WAL-08).
- **Source**: OWASP MASVS-PRIVACY-1, MASVS-PRIVACY-3, MASVS-PRIVACY-4; Apple "Privacy manifest files" (NSPrivacyTrackingDomains), "App Tracking Transparency"; Kaspersky Securelist "SparkCat" (2025-02) and "SparkKitty" (2025-06); rahimdev4/app-store-audit-skill@b48c7e0b AUDIT_SKILL.md AAPL-PRIV-002, AAPL-MANIFEST-004, GOOG-SDK-003; harshdhamaniya/mobile-security-skill@9edac3bd skills/mobile-security-skill/references/advanced-attacks.md "E. Supply chain and platform frameworks" (ADV-110)

### MOB-80 Review, demo and test bypasses reachable in production · default P1 (P0 when the server accepts a fixed OTP/2FA/KYC code, magic phone number or bypass header for any account, or a hidden menu exposes token export or environment switching to all users) · P2 (hidden menu showing diagnostics only)
- **What to look for**: client: hardcoded reviewer credentials or phone numbers (`review@`, `demo@`, `+1555…`), `if (phone == REVIEW_PHONE) skipOtp()`, `isReviewMode`/`demoMode` from remote config or build flags that skip payment, KYC, pinning or integrity checks; hidden menus in release (tap the logo N times, shake, long-press version, secret route such as `myapp://debug`) that switch the API environment/base URL, flip feature flags, disable pinning or dump tokens and logs; staging endpoints selectable by a persisted setting. Server (when in repo): fixed OTP accepted (`"000000"`, `"123456"`), bypass lists matched by pattern rather than one account id, a reviewer account with real privileges or assets, `X-Test-*`/`X-Bypass` headers honoured in production.
- **How to confirm**: grep `review|reviewer|demo|bypass|magic|testUser|testPhone|staging|environment|devMenu|tapCount|000000|123456`; check whether the code is compiled out (`BuildConfig.DEBUG`, `#if DEBUG`, `kDebugMode`, `__DEV__`, debug source set) or gated only by a runtime flag; for server bypasses check that they are bound to one dedicated account id with no real data, rate-limited and removable.
- **False positives**: a normal review account with its own password given in App Store Connect "Sign-in information" / Play Console "App access", with no special-case code; debug menus in debug-only source sets.
- **Fix**: give reviewers normal accounts; if an OTP cannot be delivered, confine the server-side bypass to that single account id with a rotated code and audit logging; remove environment switchers and debug menus from release flavors.
- **Source**: OWASP MASVS-AUTH-1, MASVS-CODE-4; App Store Review Guidelines 2.1 (demo account), 2.3.1 (hidden features); harshdhamaniya/mobile-security-skill@9edac3bd skills/mobile-security-skill/references/advanced-attacks.md "E. Supply chain and platform frameworks" (ADV-102)
