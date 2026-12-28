# sec-mobile

Mobile security knowledge pack covering Flutter, React Native / Expo, native iOS (Swift) and Android (Kotlin). The AI loads it when writing or reviewing mobile code, manifests and build configuration, to avoid high-frequency issues while writing code and to check by OWASP MASVS v2 category and four perspectives during audits. Wallet and financial apps make up a large share of company projects, so severities and examples are weighted accordingly.

**Coverage**
- Storage MASVS-STORAGE: plaintext KV storage, Keychain accessibility, Keystore and EncryptedSharedPreferences deprecation, reinstall/logout residue, database and file protection, backup and device migration, logs, screenshots and snapshots, clipboard, keyboard cache, notifications/widgets, cache residue (MOB-01–12)
- Cryptography MASVS-CRYPTO: secrets in the package, weak algorithms, random numbers, key derivation (MOB-13–16)
- Authentication MASVS-AUTH: biometrics bound to keys, biometric policy, client-only authentication, session tokens, mobile OAuth, app lock (MOB-17–22)
- Network MASVS-NETWORK: ATS, cleartext and network_security_config, trust-everything validation, certificate pinning, leftover debug proxies, "only my app calls the API" (MOB-23–28)
- Platform MASVS-PLATFORM: exported components, Intent redirection, PendingIntent, Provider/FileProvider, broadcasts, deep links, App Links/Universal Links, WebView bridge/navigation/file access/debugging, iOS extension boundaries, overlays and task hijacking, external files (MOB-29–42)
- Code MASVS-CODE: debuggable builds, third-party SDKs, dependencies, OTA signing, dynamic loading (MOB-43–47)
- Anti-reversing MASVS-RESILIENCE (defense in depth): root/jailbreak, obfuscation, anti-tampering, Play Integrity / App Attest (MOB-48–51)
- Privacy MASVS-PRIVACY: permissions, tracking and privacy manifests, device identifiers and PII (MOB-52–54)
- Local services, nearby peers and hybrid UI: unauthenticated loopback/LAN servers and proxies, P2P discovery and peer TLS, untrusted content rendered as HTML in WebView-based app UI (MOB-55–57)
- v2 additions (MOB-58–88), all item bodies now in `refs/items-*.md` with an index in SKILL.md:
  - Storage, crypto, auth: log sinks via interpolation and API side effects (`canOpenURL`), data scope across profiles and Direct Boot, unauthenticated/fail-open encryption framing, social-login token verification and account linking, account recovery and re-enrollment, logout/deletion revocation (MOB-58–63)
  - Push payloads and forged notification extras (MOB-64)
  - Android/iOS platform: IPC deserialization, class/route injection, URI grant leaks, account and credential providers, accessibility and secondary displays, App Intents/Spotlight/Handoff, iOS unarchiver/predicate/format sinks, links handed to system URL handlers, deep links bypassing the app lock, credentials attached by loose origin matching (MOB-65–74)
  - WebView permission/popup callbacks, Capacitor/Cordova/Ionic configuration, framework bridge methods (MOB-75–77)
  - Release artifact and signing defects (with an optional artifact check), SDKs collecting before consent or reading photos/clipboard, review/demo bypasses (MOB-78–80)
  - In-app purchase and entitlement verification, client-authoritative business logic, BaaS rules and keys, scanned/nearby input (MOB-81–84)
  - Native parsers of remote content, proxy/anonymity routing leaks, E2E key distribution and sender identity, displayed link or origin spoofing (MOB-85–88)
- Framework specifics: `refs/flutter.md` (15 items), `refs/react-native-expo.md` (16 items), `refs/ios-swift.md` (15 items), `refs/android-kotlin.md` (19 items)

**Not covered**
- Backend APIs (IDOR, JWT, server-side OAuth, payment callbacks, etc.) → `sec-web`
- Mnemonic/private key generation, storage semantics, signing display, DApp interaction → `sec-wallet-dapp` (this pack covers platform mechanisms only and cross-references WAL items)
- Dynamic testing playbooks (Frida/Objection scripts, concrete steps to bypass pinning), malware analysis, MDM/MAM
- Pitfalls specific to Xamarin/.NET MAUI and Kotlin Multiplatform (the general items still apply); Capacitor/Cordova/Ionic configuration is MOB-76
- Pure store-policy compliance (pricing rules, metadata, age ratings); only rules with a security or privacy consequence are included (MOB-63, 79, 80)
- Compliance mapping (PCI MPoC, GDPR, national financial regulations)

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| [mukul975/Anthropic-Cybersecurity-Skills](https://github.com/mukul975/Anthropic-Cybersecurity-Skills) | `54a79883` | Apache-2.0 | Under `skills/`: exploiting-insecure-data-storage-in-mobile, testing-android-intents-for-vulnerabilities, performing-mobile-app-certificate-pinning-bypass, testing-mobile-api-authentication, performing-ios-app-security-assessment, conducting-mobile-app-penetration-test, performing-android-app-static-analysis-with-mobsf (storage locations, IPC enumeration, pinning implementation points and authentication testing ideas, rewritten as "How to confirm") |
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) | `c1c8a8c1` | MIT | `skills/security-audit/DESKTOP-MOBILE-AND-LOCAL-IPC.md`: deep link ambiguity, account callback confusion, WebView bridge and origin, file/universal access, exported components, credential store boundaries, logout and restore residue, pending-action confusion, update path trust; verification rules (attacker starting capabilities) used in the self-check workflow |
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | `b38be6a7` | MIT | `.cursor/rules/swift-security.md` (Keychain, ATS, extracting keys via decompilation), `.cursor/rules/kotlin-security.md` (key management), the "Security" section of `agents/flutter-reviewer.md` (plaintext storage, cleartext, logging, deep links, exported components) |
| [harshdhamaniya/mobile-security-skill](https://github.com/harshdhamaniya/mobile-security-skill) | `9edac3bd` | MIT | `skills/mobile-security-skill/references/*.md` and `agents/*.md`: source-review-relevant checklist IDs (MAN/PLS/STO/CRY/TNT/WEB/CLP/OAU/DLK/ADV) behind MOB-58–84 and several Also-check additions; the source→sink taint lists and attacker-start ordering. Binary/device workflow not used. Corrected: named pasteboards are not deprecated (only persistent ones were) |
| [rahimdev4/app-store-audit-skill](https://github.com/rahimdev4/app-store-audit-skill) | `b48c7e0b` | MIT | `AUDIT_SKILL.md`: account deletion (AAPL-DEL, GOOG-DEL), privacy manifest required-reason APIs, reviewer/demo bypass, SDK collection rules — only where there is a security consequence. Not adopted: outdated AAPL-AUTH-001 (Sign in with Apple no longer mandatory since 2024-01) and over-absolute promo-code/NFT/download rules |
| OWASP MASVS v2 | — | CC-BY-SA-4.0 (cited by name/ID only) | MASVS-STORAGE/CRYPTO/AUTH/NETWORK/PLATFORM/CODE/RESILIENCE/PRIVACY categories and control IDs |
| OWASP MASTG / MASWE | — | CC-BY-SA-4.0 | **Not adapted into this pack**; only linked under Further reading |
| Android Developers docs, Android Lint check list | — | Cited by name/link | Keystore, network security config, App Links, backup, Intent/PendingIntent security guidance; Lint check IDs; AndroidX Security release notes (security-crypto 1.1.0-alpha07 deprecates all APIs) |
| Apple Developer docs | — | Cited by name/link | Keychain accessibility, ATS/NSPinnedDomains, Associated Domains, App Attest, privacy manifests |
| RFC 8252 | — | IETF Trust (cited) | OAuth for native apps |
| Package registry metadata (pub.dev, npm, PyPI, Docker Hub, Google Maven) | queried 2026-11-02 | — | Package maintenance status and versions (flutter_secure_storage v11 removing EncryptedSharedPreferences, react-native-code-push deprecation, react-native-encrypted-storage last released 2022, etc.) |

Rewriting principle: all items were rewritten by the pack author in their own words, without pasting large passages of upstream text; Apache-2.0 sources are attributed here as that license requires. This pack contains no CC-BY-SA adapted content, so there is no `refs/*.ccbysa.md`.

## Required audit tools

`gitleaks` and `osv-scanner` are already in `all` in `sec-core/tools.yaml`; run them on mobile projects as well.

| Tool | Level | Purpose | License / maintenance | macOS (Apple Silicon) | Linux |
|---|---|---|---|---|---|
| semgrep | required tool | Kotlin/Java/Swift/JS rules + secrets | LGPL-2.1, active; PyPI ships a macOS arm64 wheel | `brew install semgrep` | `pipx install semgrep` |
| mobsfscan | required tool | MobSF static rules on source: Java, Kotlin, Android XML, Info.plist, Swift, ObjC (**does not scan Dart/JS**) | LGPL-3.0, active (1.1.0, 2026-10); pure Python, no Docker needed | `pipx install mobsfscan` (verified on arm64) | `pipx install mobsfscan` |
| Android Lint | required tool when there is an Android project (degrade when the SDK is missing) | Official security checks: exported components, PendingIntent, TrustManager, WebView, backup, debugging, etc. | Bundled with AGP; optionally add `com.android.security.lint:lint:1.0.4` | Android Studio / command-line tools + JDK 17 | Same |
| flutter analyze | recommended tool for Flutter projects | Dart static analysis (`avoid_print`, etc.), limited security signal | Bundled with the Flutter SDK | `brew install --cask flutter` | Official installer |
| MobSF | recommended tool (needs Docker) | Static analysis of APK/AAB/IPA artifacts: merged manifest, binary protections, certificates, hardcoded strings, permissions, third-party libraries | GPL-3.0, active (v4.6.4, 2026-10); multi-arch Docker image amd64+arm64 | `docker pull opensecurity/mobile-security-framework-mobsf:latest` | Same |

Common commands (run from the project root):

```bash
# semgrep: Android/iOS native layer; add JS/TS for RN projects
semgrep scan --config p/kotlin --config p/java --config p/swift --config p/mobsfscan --config p/secrets .
#   RN/Expo:  --config p/javascript --config p/typescript --config p/react
#   Note: in the registry p/swift has only 2 rules and p/kotlin 10; there is no Dart/Flutter/React Native rule pack (checked 2026-11)

# mobsfscan: source static scan (exits non-zero by default on findings; use --no-fail in the audit pipeline)
mobsfscan . --json -o security-audit/raw/mobsfscan.json --no-fail

# Android Lint (for Flutter/RN projects run inside android/, after flutter pub get / npm install)
./gradlew lint            # or :app:lintRelease; reports in app/build/reports/lint-results-*.{html,xml,sarif}

# Flutter
flutter analyze

# MobSF (needs Docker; analyzes build artifacts)
docker run -d --rm --name mobsf -p 8000:8000 -e MOBSF_API_KEY="$KEY" opensecurity/mobile-security-framework-mobsf:latest
H=$(curl -s -F "file=@app-release.apk" -H "Authorization: $KEY" http://127.0.0.1:8000/api/v1/upload | jq -r .hash)
curl -s -X POST -H "Authorization: $KEY" --data "hash=$H" http://127.0.0.1:8000/api/v1/scan >/dev/null
curl -s -X POST -H "Authorization: $KEY" --data "hash=$H" http://127.0.0.1:8000/api/v1/report_json > security-audit/raw/mobsf.json
docker stop mobsf
```

**Dependency scanning note**: osv-scanner reads `pubspec.lock`, `package-lock.json`/`yarn.lock`/`pnpm-lock.yaml`/`bun.lock`, Swift `Package.resolved`, Gradle `gradle.lockfile`/`gradle/verification-metadata.xml`; it **does not read `build.gradle(.kts)` itself, nor CocoaPods `Podfile.lock`**. When an Android project has no dependency locking, first run `./gradlew dependencies --write-locks` (with `dependencyLocking { lockAllConfigurations() }`) or check manually; check CocoaPods dependencies manually.

**Fallback when MobSF is unavailable**: cover source-level rules with mobsfscan + Android Lint; manually check artifacts with `aapt dump badging` (debuggable), `apkanalyzer manifest print` (merged manifest), `codesign -d --entitlements -`, and `strings` to search for secrets; state under "Limitations" in the report that MobSF was not run.

Tool results are only leads: every hit must be manually confirmed for reachability and exploitation path, then rated according to `severity.md`.

## Known limitations
- Reading source alone cannot confirm: the final merged manifest (library merging, flavors), the actual signing certificate, live `assetlinks.json`/AASA content, whether the backend verifies Play Integrity/App Attest, Firebase Rules; mark the related items "needs-verification".
- Static tool coverage of Dart and RN JS is weak (no official rule packs); the Flutter/RN business layer relies mainly on AI manual review using the refs.
- Dynamic testing steps (Frida/Objection) are not covered; audits are mainly source + artifact static analysis.
- Platform behavior changes across versions: Android 12/14 export and broadcast rules, iOS privacy manifest requirements, Flutter/RN plugin option names (e.g. the flutter_secure_storage v10→v11 changes); follow the official docs current at the time.
- Severity of defense-in-depth items (MOB-48–51) depends on asset value; audits must state why they were upgraded/downgraded.
