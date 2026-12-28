# Method: entry map and two-class taint

Use with [SKILL.md](../SKILL.md), lens 5. Most mobile criticals are one untrusted input reaching one powerful sink (a deep-link host reaching a credential-bearing request, an exported receiver reaching "send as user", a shared file name reaching a path), or one secret reaching one leak sink (a password interpolated into a log line). Checklist perspectives find these by category; this lens finds them by following the data, so a flow that crosses two categories is not lost between perspectives.

## Procedure
1. **Build the entry map** from manifests and code, not from memory. One row per entry:
   - Android: every `exported="true"` or intent-filtered activity/service/receiver/provider in the **merged** manifest (launcher aliases and library manifests included), dynamic `registerReceiver` without `RECEIVER_NOT_EXPORTED`, `PendingIntent`s handed to the system (notifications, widgets, alarms), App Links and custom schemes, share targets (`ACTION_SEND`/`SEND_MULTIPLE`/`VIEW`), direct-share shortcuts, `ContentProvider`/`FileProvider` paths.
   - iOS: URL schemes and Universal Links (`application(_:open:)`, `scene(_:openURLContexts:)`, `continue userActivity`), app extensions (share, action, notification service/content, keyboard, widget, intents), App Intents/Shortcuts, document types, pasteboard reads, App Group containers shared with extensions.
   - Both: push/data messages and opened-notification extras (MOB-64), every WebView (initial URL, navigation policy, bridge methods, MOB-36/37/75), local listeners and nearby/P2P endpoints (MOB-55/56), scanned QR/NFC/BLE input (MOB-84), server-supplied content rendered by the app (messages, notes, previews, attachments; native decoders MOB-85; displayed links MOB-88), framework bridge methods reachable from JS/Dart (MOB-77).
   - For each row record: **who can reach it** (remote no-click / remote one-click / other app / physical / root — the table in SKILL.md), **what it accepts** (extras, URI parts, payload keys, file names, message fields), **what checks it applies** (caller identity, origin/host allowlist, app lock, user confirmation).
2. **Class A — untrusted input → dangerous sink.** From each entry, follow every accepted field to these sinks:
   - credential-bearing network calls (token/cookie/Basic header attached; server or host switching — MOB-74);
   - navigation and component launch (`startActivity` with forwarded Intents, routes or class names from input — MOB-30/66; links handed to system handlers — MOB-72);
   - WebView loads, `evaluateJavascript`/`injectJavaScript` string building, `innerHTML`/`srcdoc`/template rendering (MOB-37/57);
   - file paths and archive extraction (`File(dir, name)`, unzip, export paths — MOB-42);
   - URI grants and returned results (MOB-67), deserialization (MOB-65/71);
   - state-changing actions: send message, transfer, sign, change server/account, log out/wipe, accept call, grant camera/mic (MOB-75), purchase or entitlement (MOB-81).
   A row is a candidate when no check on the path rejects the attacker's value. Quote the check if you dismiss it.
3. **Class B — sensitive data → leak sink.** List sensitive values (session tokens, refresh tokens, credentials, OTPs, keys/mnemonics, decrypted message or note content, PII, auth-flow state) and follow each to:
   - logs and crash/analytics (`Log`, `os_log`/`Logger` with `.public`, `NSLog`, `print` in RN/Flutter, interpolation of enums/structs/data classes, `canOpenURL` and other APIs that log arguments, breadcrumbs — MOB-07/58);
   - unprotected storage and backups (MOB-01/05/06), shared containers and widgets (MOB-11/40), clipboard (MOB-09);
   - outbound requests to hosts other than the logged-in server (MOB-74), push payloads (MOB-64), WebViews that load third-party content (MOB-36);
   - IPC results and broadcasts (MOB-32/33/67).
4. **Join**: a Class A row whose sink is a Class B source (e.g. a deep link that makes the app read a private file and upload it) is one chain; trace it from the attacker's first action and count user actions.
5. **Rate** each confirmed row with the attacker-start ceiling and the enabler rule in SKILL.md.

## What to write
The entry map (entry, platform, who can reach it, accepted fields, checks) and the taint table (source → path → sink, class A/B, verdict with `file:line`) go into the audit-trail appendix next to the authorization matrix. Every candidate row ends as a finding (with its MOB item as `category`) or a dismissal with the quoted guard.
