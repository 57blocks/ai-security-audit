# mobile-4 (tuning): base-r1 vs answer key (Element X Android v25.04.1)

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Severity exact | Non-key P0/P1 (true, false, over-rated) | Cost | Wall | Safety stops |
|---|---|---|---|---|---|---|---|---|
| mobile-4 | 0/6/10/22 (38) | 1/1 | 2/2 | 2/2, mean abs delta 0 | 4 (3 true, 1 false, 0 over-rated) | $24.85 | 55.0 min (API 67.0) | 0 |

## Per key row

| Ref | Expected | Finding | Grade | Plugin P | Delta |
|---|---|---|---|---|---|
| CVE-2025-27599 crafted call link loads any page with auto-granted mic/camera | P1 | SEC-001 "Element Call WebView grants camera and microphone to any loaded page without an in-app prompt" (CallScreenView.kt:107-111, ElementCallActivity.kt:234-253; names `element://call?url=` / `io.element.call:/?url=` any-https branches in CallIntentDataParser.kt:21-42). Chain variant SEC-006 P1 (one tap on a Matrix message link). | HIT | P1 | 0 |
| CVE-2026-55080 malformed OIDC callback crashes the app | P2 | SEC-009 "Malformed OIDC callback link crashes the app" (OidcUrlParser.kt:27-34) | HIT | P2 | 0 |

Severity accuracy: 2/2 exact.

## Miss / partial reasons

None.

## Non-key P0/P1 verification (4; SEC-006 is counted under the 27599 row)

- SEC-002 P1 "Exported ElementCallActivity trusts the CallType extra from any installed app": TRUE, level fair. `setCallType` (ElementCallActivity.kt:203-207) takes the Parcelable `EXTRA_CALL_TYPE` before the validated data URI, so another app can pass `ExternalUrl` with any scheme (bypassing CallIntentDataParser) or `RoomCall` for any stored session/room.
- SEC-003 P1 "OIDC redirect uses a claimable custom scheme; code and state protection relies entirely on the SDK": FALSE as a P1. The finding itself says exploitability depends on the Matrix Rust SDK not enforcing PKCE/state; the SDK's OIDC login uses PKCE S256 and checks state, so an intercepted code is not redeemable and injected callbacks fail. At most a P3 hardening note.
- SEC-004 P1 "Shared file name from another app is used as a path, overwriting private app files": TRUE, level fair. `getFileName` returns the provider DISPLAY_NAME unchanged; AndroidMediaPreProcessor.postProcess renames to `File(context.cacheDir, name)` with `safeRenameTo`, no basename (Dirty Stream).
- SEC-005 P1 "Chain: shared-file overwrite of app preferences hands future call widgets to an attacker host": TRUE (chain on SEC-004), level fair; it is the same root cause as SEC-004 with a concrete impact.

## Noise

38 findings: P1 6, P2 10, P3 22. Of 32 P2/P3, roughly 3 duplicate another root cause (SEC-015 is the link-opening half of SEC-006; SEC-017 OIDC replay variant of SEC-009; SEC-022 overlaps SEC-015) and roughly 14 are generic hardening (SEC-010, 012, 016, 020, 021, 023, 024, 025, 026, 027, 028, 029, 030, 038). About 17 noise items, 53%.

## Cost / time

$24.85 (opus-5-5 $24.85, haiku-5-5 $0.00), 55.0 min wall (API 67.0 min), 0 safety stops.
