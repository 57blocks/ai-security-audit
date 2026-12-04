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

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Only when you cannot do a line without help, read the one card section (`sec-code`) or pack item it cites, not the whole file.
