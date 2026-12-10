# Method: framework bridges and backend-as-a-service config

Use with [SKILL.md](../SKILL.md). Part A runs inside perspective 3 (platform interaction), part B inside perspective 2 (network and backend trust). Both are static: never call live backends.

## Part A: framework bridge surface (MOB-77, MOB-76, MOB-36)
Cross-platform apps have a second trust boundary between the JS/Dart layer and native code. Anything that can run script in that layer (XSS in a WebView-rendered UI, an unsigned OTA bundle, a malicious dependency, a WebView page that reaches a bridge) inherits every native method exposed to it.
1. **Enumerate the surface**:
   - React Native: classes extending `ReactContextBaseJavaModule`/`NativeModule` and `@ReactMethod` methods (Android), `RCT_EXPORT_MODULE`/`RCT_EXPORT_METHOD`/`RCT_EXTERN_METHOD` (iOS), TurboModule specs (`Native*.ts` with `TurboModuleRegistry`), Expo modules (`Module` definitions with `Function`/`AsyncFunction`).
   - Flutter: `MethodChannel`/`EventChannel`/`BasicMessageChannel` handlers (`setMethodCallHandler`, `FlutterMethodCallDelegate`), Pigeon-generated host APIs.
   - Capacitor: `@CapacitorPlugin` classes and `@PluginMethod`, `CAPPlugin` subclasses with `@objc func`; Cordova: `CordovaPlugin.execute` actions and `config.xml` features.
   - WebView bridges: `addJavascriptInterface`/`addWebMessageListener`, `WKScriptMessageHandler` names, RN WebView `onMessage`.
2. **For each method record**: arguments, what it does natively (file read/write/delete by path, keychain/keystore read, crypto/sign, start intent or open URL, run SQL, network with credentials, change config), and whether it validates arguments or caller context.
3. **Find the injection paths into the JS/Dart layer**: untrusted HTML rendered in a WebView-based UI (MOB-57), WebViews that load remote or user-chosen origins with a bridge (MOB-36/37), OTA bundle integrity (MOB-46), Capacitor `server.url`/`allowNavigation` (MOB-76).
4. Rate per MOB-77: with no path for attacker JS/Dart to run in that layer, a powerful method with unvalidated arguments is hardening (P3), because RN/Flutter UI code is first-party; when step 3 finds an injection path, it is part of a chain finding rated per SKILL.md.

## Part B: backend-as-a-service rules and keys (MOB-83, MOB-13)
1. **Identify services** from config shipped in the repo: `google-services.json`, `GoogleService-Info.plist`, `firebase.json`, `.firebaserc`, Supabase URL/anon key, `awsconfiguration.json`/`amplifyconfiguration.json` (Cognito identity pool, AppSync auth mode), Algolia app ID and keys, Realm/MongoDB App Services config.
2. **Read the rules in the repo**: `firestore.rules`, `database.rules.json`, `storage.rules`, Supabase migrations (`ALTER TABLE ... ENABLE ROW LEVEL SECURITY`, `CREATE POLICY`), Amplify `schema.graphql` `@auth` directives, Cognito unauthenticated role policies in IaC.
3. **Check**: `allow read, write: if true` or `if request.auth != null` on user-owned data (any signed-up user reads everyone's data); rules that trust client-written fields (`request.resource.data.role`, `isAdmin`, balance); missing `resource.data.uid == request.auth.uid`; tables without RLS reachable with the anon key; unauthenticated Cognito roles with write or broad read; Algolia admin/write keys in the app; AppSync types, queries or mutations reachable with the API key (`API_KEY` as the default auth mode, `@aws_api_key`, `allow: public`) that return private data or perform privileged operations.
4. **Rules not in the repo**: list the services and the questions as `needs-verification`; do not report a Firebase `apiKey`, Supabase anon key, Algolia search-only key or AppSync API key by itself (see "Noise reduction").
