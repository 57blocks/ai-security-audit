---
paths:
  - "**/*.{swift,m,mm}"
  - "**/*.{kt,java}"
  - "**/*.dart"
  - "**/*.{ts,tsx,js,jsx}"
  - "**/AndroidManifest.xml"
  - "**/Info.plist"
  - "**/app.json"
  - "**/app.config.*"
---
# 57blocks trigger table: mobile apps
When what you are building matches a signal, do the must-do.

| Signal | Must-do | Ref |
|---|---|---|
| The app calls a third-party API that needs a secret key (OpenAI, Stripe secret, AWS) | Call it through a backend proxy with the user session; nothing in `EXPO_PUBLIC_*`, `app.json` extra, BuildConfig or source | MOB-13, RN-05 |
| The app downloads and runs code or bundles outside the store (OTA, hot update, plugins) | Verify a signature with a public key pinned in the app (HTTPS or a manifest hash is not enough) and block rollback | MOB-46, RN-09, MOB-47 |
| iOS code checks or opens a link taken from message or user text (`canOpenURL`, `open`) | Extract URLs with `NSDataDetector` or allow only expected schemes first; never pass raw message text to `canOpenURL`, which logs its argument | MOB-58, MOB-72 |
| A backend accepts a Google/Apple sign-in token from the app and may link it to an existing account | Verify signature, `iss` and `aud` server-side; key accounts by `(provider, sub)`; link by email only when the provider is authoritative for that address (Gmail or a matching Google `hd` domain) or the user proves control of the existing account | MOB-61 |
| A notification tap opens an activity that acts on extras (server URL, room, action) | Target a non-exported activity with an explicit immutable `PendingIntent`, and check the server/host against the user's signed-in servers before sending credentials; the launcher activity is reachable by any app | MOB-64, MOB-29, MOB-31 |

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Only when you cannot do a line without help, read the one card section (`sec-code`) or pack item it cites, not the whole file.
