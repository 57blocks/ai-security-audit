# Android / Kotlin pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main checklist item and default severity. For manifest-related issues, the **merged manifest** (`app/build/intermediates/merged_manifests/<variant>/` or the Android Studio Merged Manifest view) is authoritative.

### AND-01 SharedPreferences / DataStore in plaintext (MOB-01 · P1)
- **Pitfall**: `getSharedPreferences("auth", MODE_PRIVATE).edit().putString("token", t)`; Proto DataStore serializing objects that contain tokens.
- **Fix**: encrypt with Keystore AES-GCM before storing (AND-02), or use a maintained wrapper library.

### AND-02 Correct Keystore usage (MOB-03 · P2, P1 for wallets)
- **Pitfall**: `KeyGenerator.getInstance("AES")` (not Keystore) with `key.encoded` Base64-stored in prefs; new code pulling in the deprecated `EncryptedSharedPreferences`/`MasterKey`.
- **Fix**:
  ```kotlin
  val kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
  kg.init(KeyGenParameterSpec.Builder(alias, PURPOSE_ENCRYPT or PURPOSE_DECRYPT)
      .setBlockModes(BLOCK_MODE_GCM).setEncryptionPaddings(ENCRYPTION_PADDING_NONE)
      .setKeySize(256).setIsStrongBoxBacked(hasStrongBox).build())
  // Encrypt: Cipher.getInstance("AES/GCM/NoPadding").init(ENCRYPT_MODE, key); store cipher.iv + ciphertext
  ```
  When StrongBox is unavailable, catch `StrongBoxUnavailableException` and fall back to TEE.

### AND-03 Backup and migration (MOB-06 · P2)
- **Pitfall**: only setting `android:allowBackup="false"`; with targetSdk 31+ data is still carried over in device-to-device transfer.
- **Fix**: provide both `android:dataExtractionRules` (exclude sensitive domains in both `<cloud-backup>` and `<device-transfer>`) and the legacy `android:fullBackupContent`.

### AND-04 `Cipher.getInstance("AES")` and `java.util.Random` (MOB-14/15 · P1)
- **Fix**: explicit `"AES/GCM/NoPadding"`; random numbers from `SecureRandom()` without setting a seed. Lint `GetInstance`, `SecureRandom`.

### AND-05 BiometricPrompt without CryptoObject (MOB-17/18 · P1 for wallets)
- **Pitfall**: `biometricPrompt.authenticate(promptInfo)` → `onAuthenticationSucceeded { unlock() }`.
- **Fix**: key with `setUserAuthenticationRequired(true)`, `setUserAuthenticationParameters(0, AUTH_BIOMETRIC_STRONG)`, `setInvalidatedByBiometricEnrollment(true)`; `authenticate(promptInfo, CryptoObject(cipher))` and decrypt with `result.cryptoObject?.cipher` in the callback; handle `KeyPermanentlyInvalidatedException` by going through the recovery flow.

### AND-06 TrustManager / HostnameVerifier / WebView SSL (MOB-25 · P1)
- **Pitfall**: `object : X509TrustManager { override fun checkServerTrusted(...) {} }`; `OkHttpClient.Builder().hostnameVerifier { _, _ -> true }`; `onReceivedSslError(view, handler, error) { handler.proceed() }`.
- **Fix**: delete them; for a private CA use `network_security_config` `<domain-config><trust-anchors><certificates src="@raw/internal_ca"/>`; always `handler.cancel()` on WebView SSL errors.

### AND-07 network_security_config and OkHttp pinning (MOB-24/26 · P2)
- **Fix**: `<base-config cleartextTrafficPermitted="false">`, user CAs only inside `<debug-overrides>`; pin with `<pin-set>` (with `expiration` and a backup pin) or `CertificatePinner.Builder().add("api.example.com", "sha256/AAA…", "sha256/BBB…")`; pick one and keep them consistent.

### AND-08 Exported components (MOB-29 · P1)
- **Pitfall**: `<activity android:name=".DeepLinkActivity" android:exported="true">` reading extras and acting on them directly; `<receiver android:exported="true">` handling `com.app.RESET`; `<provider android:exported="true">` without permissions.
- **Fix**: `exported="false"` by default; when export is required, set `android:permission` to a custom permission with `protectionLevel="signature"`; re-check login state and parameters at the entry point.

### AND-09 Intent redirection and IntentSanitizer (MOB-30 · P1)
- **Pitfall**: `startActivity(intent.getParcelableExtra<Intent>("next"))`.
- **Fix**:
  ```kotlin
  val safe = IntentSanitizer.Builder().allowComponent(ComponentName(this, Target::class.java))
      .allowExtra("id", String::class.java).build().sanitizeByFiltering(untrusted)
  startActivity(safe)
  ```

### AND-10 PendingIntent (MOB-31 · P1)
- **Fix**: `PendingIntent.getActivity(ctx, req, Intent(ctx, Target::class.java), FLAG_IMMUTABLE or FLAG_UPDATE_CURRENT)`; use `FLAG_MUTABLE` only for cases like inline reply, and with an explicit base Intent.

### AND-11 FileProvider and ContentProvider (MOB-32 · P1)
- **Pitfall**: `<root-path name="root" path="."/>`; `<files-path path="."/>` exposing all of `files/`; `"... WHERE " + selection` in `query()`.
- **Fix**: `<cache-path name="shared" path="share/"/>` pointing at a dedicated subdirectory; `SQLiteQueryBuilder` + `setStrict(true)` with a projection allowlist; normalize the path in `openFile` and verify the prefix.

### AND-12 Dynamic BroadcastReceiver (MOB-33 · P2)
- **Fix**: `ContextCompat.registerReceiver(ctx, receiver, filter, ContextCompat.RECEIVER_NOT_EXPORTED)`; send with `Intent(ACTION).setPackage(packageName)`.

### AND-13 App Links (MOB-35 · P2)
- **Fix**: `<intent-filter android:autoVerify="true">` + a correct `assetlinks.json` (including the Play App Signing SHA-256 fingerprint); confirm `verified` with `adb shell pm get-app-links <pkg>`; do not carry OAuth codes / magic link tokens over a custom scheme.

### AND-14 WebView settings (MOB-36/37/38/39 · P1)
- **Pitfall**: `settings.javaScriptEnabled = true` + `addJavascriptInterface(Bridge(), "Android")` + `loadUrl(untrusted)`; `allowFileAccessFromFileURLs = true`; `WebView.setWebContentsDebuggingEnabled(true)`.
- **Fix**: `WebViewCompat.addWebMessageListener(webView, "bridge", setOf("https://app.example.com"), listener)`; serve local resources via `WebViewAssetLoader` with `allowFileAccess = false`; in `shouldOverrideUrlLoading` match the host exactly, and for `intent://` use `Intent.parseUri` then allow only browser-type targets and clear the component and selector; `setWebContentsDebuggingEnabled(BuildConfig.DEBUG)`.

### AND-15 Release builds (MOB-43/49 · P1/P3)
- **Fix**:
  ```kotlin
  buildTypes { release { isDebuggable = false; isMinifyEnabled = true; isShrinkResources = true
      proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro") } }
  ```
  Add `-assumenosideeffects class android.util.Log { public static int d(...); public static int v(...); }` to `proguard-rules.pro`; keep the release signing key out of the repo (keystore and passwords come from CI secrets).

### AND-16 FLAG_SECURE and overlays (MOB-08/41 · P2)
- **Fix**: sensitive Activities `window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)`; confirmation buttons `filterTouchesWhenObscured = true`; API 31+ `window.setHideOverlayWindows(true)` (declare `HIDE_OVERLAY_WINDOWS`).

### AND-17 Play Integrity (MOB-51 · P2)
- **Pitfall**: the client parses the token itself or only checks that it is non-empty.
- **Fix**: backend generates nonce/requestHash → client requests via `IntegrityManager`/Standard API → backend calls Google to decode and checks `requestDetails`, `appIntegrity.appRecognitionVerdict`, `deviceIntegrity` → use as a risk signal.

### AND-18 Android Lint security checks (tool)
- Built-in checks already cover most of the items above; adding the security rules library adds `DefaultCleartextTraffic`, `InsecureBaseConfiguration`, `TapjackingVulnerable`, `StrandhoggVulnerable`, `UnintendedExposedUrl`, `LogInfoDisclosure`, etc.:
  ```kotlin
  dependencies { lintChecks("com.android.security.lint:lint:1.0.4") }
  android { lint { sarifReport = true; checkReleaseBuilds = true } }
  ```

### AND-19 Share receiver uses `_display_name` as the file name (Dirty Stream) (MOB-32/42 · P1)
- **Pitfall**: an exported `ShareActivity`/component receiving `ACTION_SEND` takes the sender-supplied display name via `contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), …)` and writes directly to `File(cacheDir, name)`; a malicious app's Provider returns `../shared_prefs/x.xml` or `../files/…` and can overwrite this app's private files (config, tokens, loadable code). Equally common in the native layer of React Native / Flutter share extensions (e.g. a `getFileName(uri)` helper).
- **Fix**: do not use external display names as paths; generate file names with `UUID.randomUUID()` (use the original name only for UI display, with `/` and `..` stripped); before writing check `File(base, name).canonicalPath.startsWith(base.canonicalPath + File.separator)`; Lint `UnsanitizedFilenameFromContentProvider`.
- Source: bench mobile-1 (additional finding: ShareActivity `_display_name`); Android Developers "Dirty Stream" / ContentResolver file name security guidance.
