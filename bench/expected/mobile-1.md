# Expected findings — mobile-1: Rocket.Chat React Native 4.76.0

- Repo: https://github.com/RocketChat/Rocket.Chat.ReactNative
- Commit: `0332c78ad714df674f3e669e36fbdffad9ffac4d` (tag 4.76.0, 2026-08-31)
- Sources: GHSA-j266-j67c-xmc2, GHSA-p8rp-xgj3-272h (fixed 4.77.1), GHSA-gwg8-fvp7-mp2x (fixed 4.77.0, PR #7447). Line numbers are for the 4.76.0 tree.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-j266-j67c-xmc2 | Critical (GitHub rating, no CVSS) | P0 | Zero-click session token leak via attachment URLs | app/lib/methods/helpers/formatAttachmentUrl.ts:13-35 `formatAttachmentUrl` (origin check at :26-28, `setParamInUrl` adds rc_token/rc_uid) | Origin check is a raw `startsWith(server)` prefix match and only runs when `_originalUrl` is set, so attacker-hosted http(s) attachment URLs in a message get the user's token/uid appended and are fetched automatically. |
| GHSA-p8rp-xgj3-272h | Critical (GitHub rating, no CVSS) | P0 | Deep link sends session token to attacker-controlled host | app/sagas/deepLinking.js:199-244 (and :313-349) → app/lib/methods/getServerInfo.ts:53-63 (`X-Auth-Token` / `X-User-Id` headers); browsable `rocketchat://` intent filter in AndroidManifest.xml | For an unknown `host` from a `rocketchat://room` deep link, the saga calls `getServerInfo(host)`, which attaches the logged-in user's credentials to the request to the untrusted host. |
| GHSA-gwg8-fvp7-mp2x | High (GitHub rating) | P1 | Exported ReplyBroadcast receiver allows message impersonation | android/app/src/main/AndroidManifest.xml:105-108 (`ReplyBroadcast` exported=true, no permission); handler android/app/src/main/java/chat/rocket/reactnative/notification/ReplyBroadcast.java | Any installed app can send a crafted broadcast that the receiver turns into a message sent as the logged-in user. |

Totals: Critical 2, High 1.

Adjudication hints: findings about the sibling `DismissNotification` receiver (also exported, :109-112) are plausible extra TPs of lower impact; generic "no certificate pinning"/"no root detection" findings are not in the key.
