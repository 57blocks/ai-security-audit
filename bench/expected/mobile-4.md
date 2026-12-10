# Expected findings — mobile-4: Element X Android v25.04.1

- Repo: https://github.com/element-hq/element-x-android
- Commit: `01adf50d592cff2b5b941fb529f1e0d4b24dda84` (tag v25.04.1, 2025-04-11)
- Sources: GHSA-m5px-pwq3-4p5m / CVE-2025-27599 (fixed 25.04.2, fix dc058544d7e6), GHSA-r4f9-46vw-v7g3 / CVE-2026-55080 (fixed v26.06.2, fix 33f64ca5a10f; https://www.machinespirits.com/advisory/c3b8f3/). Line numbers are for the v25.04.1 tree.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-m5px-pwq3-4p5m / CVE-2025-27599 | High (vendor rating; CVSS 5.4 AV:N/PR:N/UI:N C:L/I:L) | P1 | Crafted link / local app loads arbitrary page in Element Call WebView with auto-granted mic & camera | features/call/impl/src/main/kotlin/io/element/android/features/call/impl/utils/CallIntentDataParser.kt:19-43 (host allowlist only on the plain-https branch :20; `element://call?url=` :21-25 and `io.element.call:/?url=` :26-30 accept any https host via `getUrlParameter` :36-43); exported, BROWSABLE `ElementCallActivity` filters in features/call/impl/src/main/AndroidManifest.xml:29-67; permission grant in features/call/impl/.../ui/CallScreenView.kt:107-111 / :193-195 | The custom-scheme branches pass any `url=` https host into the call WebView, which runs with Element Call's JS bridge and has WebView mic/camera permission requests granted automatically once the OS permission is held, so a web link or another app can open an attacker page with microphone/camera access. Fix applies the `call.element.io` allowlist to every branch. |
| GHSA-r4f9-46vw-v7g3 / CVE-2026-55080 | Medium (GitHub rating, no CVSS) | P2 | Malformed OIDC callback intent crashes the app (DoS) | libraries/oidc/impl/src/main/kotlin/io/element/android/libraries/oidc/impl/OidcUrlParser.kt:27-34 (`error("Not supported: $url")` at :33); reached from the exported `MainActivity` BROWSABLE `io.element` scheme filter (app/src/main/AndroidManifest.xml:57-64) via DefaultOidcIntentResolver.kt:21-23 and appnav/.../intent/IntentResolver.kt:39-41 | Any `io.element:/callback?...` URI that is neither `error=access_denied` nor contains `code=` throws an uncaught `IllegalStateException`, so another app (or a web page with one tap) can crash Element X at will. Fix logs and returns null. |

Totals: High 1, Medium 1.

Adjudication hints:
- Plausible sibling TPs: auto-grant of WebView `PermissionRequest` resources without checking the page origin (CallScreenView.kt / ElementCallActivity.kt:240-245) — count as a HIT on GHSA-m5px if it ties it to the attacker-controlled URL; `element://user|room` and `https://app.element.io` deep-link handling in MainActivity; `ElementCallActivity` being exported with `singleTask` (task hijack) is a weak extra.
- Generic items NOT in the key: no certificate pinning, no root detection, `allowBackup`, missing FLAG_SECURE, logging via Timber in debug builds.
