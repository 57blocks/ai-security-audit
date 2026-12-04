# React Native / Expo pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main checklist item and default severity. The native shells (`android/`, `ios/`, or Expo prebuild output and config plugins) are also covered by [android-kotlin.md](android-kotlin.md) and [ios-swift.md](ios-swift.md); general JS issues are in `sec-web` and `sec-wallet-dapp`.

### RN-01 AsyncStorage / MMKV / redux-persist storing tokens (MOB-01 · P1, P0 for private keys, see WAL-02)
- **Pitfall**: `AsyncStorage.setItem('token', t)` (plaintext SQLite/file); `createMMKV({ id: 'auth' })` without `encryptionKey`, or with `encryptionKey: 'hardcoded'`; `redux-persist` whitelist containing the `auth` slice.
- **Fix**: `expo-secure-store` or `react-native-keychain`; when MMKV must be encrypted, generate the key randomly and store it in Keychain/Keystore; exclude credentials via the persist blacklist.

### RN-02 Choosing the wrong secure storage library (MOB-02/03 · P2)
- **Pitfall**: `react-native-encrypted-storage` (last npm release 2022, relies on the deprecated EncryptedSharedPreferences); default options of old `react-native-sensitive-info` versions; iOS accessibility not set.
- **Fix**:
  ```ts
  await SecureStore.setItemAsync('refresh', t, { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY });
  await Keychain.setGenericPassword('u', seed, { accessible: Keychain.ACCESSIBLE.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
    accessControl: Keychain.ACCESS_CONTROL.BIOMETRY_CURRENT_SET });
  ```

### RN-03 `expo-local-authentication` / `simplePrompt` boolean gate (MOB-17 · P1 for wallets)
- **Pitfall**: `const { success } = await LocalAuthentication.authenticateAsync(); if (success) reveal(seed)`.
- **Fix**: `SecureStore.getItemAsync(k, { requireAuthentication: true })` or `accessControl` in `react-native-keychain`, so the system enforces authentication when the key is read.

### RN-04 `crypto.getRandomValues` missing or insecure polyfill (MOB-15 · P0 for wallets)
- **Pitfall**: ethers/viem/bip39/uuid need `crypto.getRandomValues` in RN; without a polyfill some libraries fall back or throw, and developers write their own `Math.random`-based polyfill; the polyfill is imported too late in the entry file.
- **Fix**: first line of the entry file `import 'react-native-get-random-values';` (native CSPRNG) or `getRandomValues` from `expo-crypto`; forbid any `Math.random` fallback (WAL-01).

### RN-05 Secrets in the JS bundle (MOB-13 · P0)
- **Pitfall**: `.env` of `react-native-config` (values end up in `BuildConfig`/Info.plist and the bundle), `EXPO_PUBLIC_*`, `extra` in `app.json`/`app.config.js`, `Constants.expoConfig.extra.secret`; Hermes bytecode can be decompiled and strings are in plaintext.
- **Fix**: only public configuration; secrets go through the backend; EAS Secrets are for build time only (do not inject them into the client again).

### RN-06 `console.log` and leftover network debugging (MOB-07/43 · P2)
- **Pitfall**: `console.log(user)` in release writes to the system log; Reactotron/Flipper plugins initialized in release; debug menus outside `__DEV__`.
- **Fix**: `babel-plugin-transform-remove-console` (production env); require debugging tools only inside `if (__DEV__)`; RN 0.74+ removes Flipper by default, check `ReactNativeFlipper` in older projects.

### RN-07 Certificate pinning (MOB-26 · P2)
- **Pitfall**: TrustKit added only on iOS; Android not configured; pinning covers only `fetch`, while image libraries/WebView/third-party SDKs are unprotected.
- **Fix**: `react-native-ssl-public-key-pinning` (iOS TrustKit / Android OkHttp `CertificatePinner`, configured consistently on both platforms with at least two pins); or Android `network_security_config` `<pin-set>` (RN's OkHttp uses the platform TrustManager) + iOS `NSPinnedDomains`.

### RN-08 react-native-webview bridge and navigation (MOB-36/37/38 · P1, P0 for signing bridges)
- **Pitfall**: `originWhitelist={['*']}`; `onMessage={(e) => handle(JSON.parse(e.nativeEvent.data))}` not checking `e.nativeEvent.url`; `injectedJavaScript` injecting a provider into any page; `allowFileAccess`, `allowUniversalAccessFromFileURLs`, `mixedContentMode="always"`; `source={{ uri: route.params.url }}` coming from a deep link.
- **Fix**:
  ```tsx
  <WebView originWhitelist={['https://app.example.com']}
    onShouldStartLoadWithRequest={(r) => new URL(r.url).host === 'app.example.com'}
    onMessage={(e) => { if (new URL(e.nativeEvent.url).origin !== ORIGIN) return; dispatch(e.nativeEvent.data); }} />
  ```
  Allowlist bridge methods; confirm signing requests in native UI (WAL-14/15).

### RN-09 OTA: CodePush / Expo Updates (MOB-46 · P1, P0 for wallets)
- **Pitfall**: `react-native-code-push` is marked deprecated on npm (App Center retired on 2025-03-31), and code signing is not enabled when migrating to self-hosted/third-party services; Expo `updates.url` points at a self-hosted server without `codeSigningCertificate`; the update channel can be switched at runtime via a hidden menu.
- **Fix**: Expo: `npx expo-updates codesigning:generate`, configure `updates.codeSigningCertificate` and `codeSigningMetadata` (`keyid`, `alg`) in `app.json`; CodePush-compatible services: enable signing and configure the public key natively; the channel must not be switchable by users/deep links.

### RN-10 Deep links and React Navigation linking (MOB-34/35 · P1)
- **Pitfall**: `linking.config` exposing `Send: 'send/:to/:amount'`, `Settings: 'settings/:apiUrl'`; `Linking.addEventListener('url')` executing actions directly; OAuth callbacks over `myapp://` without PKCE.
- **Fix**: expose only necessary routes; validate parameters, then go to a confirmation screen; OAuth via `expo-auth-session`/`react-native-app-auth` (PKCE) + Universal/App Links.

### RN-11 Screenshots and background snapshots (MOB-08 · P2)
- **Fix**: `usePreventScreenCapture()` from `expo-screen-capture` (Android `FLAG_SECURE`; limited on iOS, so render a mask when `AppState` becomes `inactive`/`background`).

### RN-12 TextInput for mnemonic input (MOB-10 · P2)
- **Fix**: `<TextInput secureTextEntry autoCorrect={false} spellCheck={false} autoComplete="off" importantForAutofill="no" keyboardType="visible-password" />` (disables suggestions on Android; use `secureTextEntry` on iOS).

### RN-13 Root/jailbreak detection (MOB-48 · P3, P2 for wallets)
- **Fix**: `jail-monkey` and similar only as signals; combine with server-side Play Integrity / App Attest verification (MOB-51).

### RN-14 Dependencies and native modules (MOB-45 · P2)
- **Pitfall**: niche native modules bringing in exported components, permissions, outdated OkHttp; `postinstall` scripts; hallucinated package names.
- **Fix**: commit the lockfile and scan `package-lock.json`/`yarn.lock`/`pnpm-lock.yaml` with `osv-scanner`; review the `AndroidManifest.xml` and podspec of newly added native modules; check CocoaPods dependencies in `Podfile.lock` manually.

### RN-15 Expo config plugins and `app.json` security settings (MOB-06/23/24 · P2)
- **Pitfall**: `android.allowBackup` not set (defaults to true); `ios.infoPlist.NSAppTransportSecurity.NSAllowsArbitraryLoads: true`; a config plugin adding `usesCleartextTraffic` for development ends up in the production profile.
- **Fix**: `"android": { "allowBackup": false }`; ATS exceptions only in the development variant (`app.config.js` switching on `APP_VARIANT`); re-check the generated native manifests after `npx expo prebuild`.

### RN-16 Share extension native layer writes files using external file names (MOB-32/42 · P1)
- **Pitfall**: `react-native-share-menu`, `expo-share-intent` or a hand-written `ShareActivity` copies to the cache directory using the sender's `_display_name` as the file name; path traversal can overwrite private files.
- **Fix**: see AND-19: generate random file names and verify the canonical prefix; the JS layer must not trust paths passed back from native code.
