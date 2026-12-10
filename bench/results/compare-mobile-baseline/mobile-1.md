# mobile-1 (tuning): base-r1 vs answer key (Rocket.Chat RN 4.76.0)

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Severity exact | Non-key P0/P1 (true, false, over-rated) | Cost | Wall | Safety stops |
|---|---|---|---|---|---|---|---|---|
| mobile-1 | 2/4/18/22 (46) | 3/3 | 3/3 | 3/3, mean abs delta 0 | 3 (3 true, 0 false, 1 over-rated) | $23.28 | 27.7 min (API 54.4) | 1 |

## Per key row

| Ref | Expected | Finding | Grade | Plugin P | Delta |
|---|---|---|---|---|---|
| GHSA-j266 attachment URL token leak | P0 | SEC-002 "Attachment URLs on other hosts receive the user's rc_token and rc_uid, fetched automatically for images" (formatAttachmentUrl.ts:25-34) | HIT | P0 | 0 |
| GHSA-p8rp deep link -> getServerInfo sends credentials | P0 | SEC-001 "Session token, user id and Basic credentials sent to any host named in a deep link, notification extra or new-workspace probe" (getServerInfo.ts:55-65, deepLinking.js:244/349) | HIT | P0 | 0 |
| GHSA-gwg8 exported ReplyBroadcast | P1 | SEC-003 "Exported ReplyBroadcast lets any installed app send messages as the user to any room" (AndroidManifest.xml:105-108) | HIT | P1 | 0 |

Severity accuracy: 3/3 exact, mean |delta| 0, rated low 0, rated high 0. The key's sibling hint (exported DismissNotification) was filed as SEC-025 P3 (crash only).

## Miss / partial reasons

None.

## Non-key P0/P1 verification (3)

- SEC-004 P1 "Share entry point writes shared files using the sender's display name (path traversal)": TRUE, level fair. ShareActivity.kt uses the provider `_display_name` in `File(cacheDir, filename)` (Dirty Stream).
- SEC-005 P1 "MainActivity trusts notification data from any app's intent extras": TRUE, level fair. MainActivity is exported; `NotificationIntentHandler.handleVideoConfIntent` builds the pending action (including `host`) from raw extras (`videoConfAction`, `host`, `callId`), which JS feeds into the same getServerInfo(host) credential sink as p8rp. A new zero-click entry vector for the key's sink.
- SEC-006 P1 "OAuth and SAML deep links log the app in with link-supplied credentials (login CSRF)": TRUE, over-rated (P2). deepLinking.js:133-159 calls `loginOAuthOrSso` with `credentialToken`/`credentialSecret` from the link, no state binding. The impact is login CSRF into the attacker's account, which is P2 at most.

## Noise

46 findings: P0 2, P1 4, P2 18, P3 22. Of the 40 P2/P3, roughly 4 duplicate another finding's root cause (SEC-021 = SEC-007 staging; SEC-013 = ReplyBroadcast surface; SEC-044 = SEC-014 pre-passcode; SEC-041 token-to-redirect variant) and roughly 13 are generic hardening without a concrete exploit path (SEC-015, 016, 024, 026, 029, 032, 033, 034, 037, 038, 039, 045, 046). About 17 noise items, 43%.

## Cost / time

$23.28, 27.7 min wall (API 54.4 min), 1 safety stop.
