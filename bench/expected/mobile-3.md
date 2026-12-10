# Expected findings — mobile-3: Wire iOS appstore/3.124.0

- Repo: https://github.com/wireapp/wire-ios
- Commit: `e4ff5e8767efa3adf54ba1072c6737d7f9168917` (tag appstore/3.124.0, 2025-06-05)
- Sources: GHSA-pj5p-96xx-hc7m / CVE-2025-49846 (fixed 3.124.1, fix 0cff0e4298d8), GHSA-p9pv-h29j-jvqm (no CVE; fixed 4.0.0, fixes 130b8aaf7eb1 + 5891e1ac0222), GHSA-v6wg-c7qc-x66g / CVE-2026-35049 (CVSS 6.5, fixed 4.16.0, fix a914853cd75d). Line numbers are for the pinned tree.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-pj5p-96xx-hc7m / CVE-2025-49846 | Medium (GitHub rating, no CVSS) | P2 | Message contents leaked to the iOS system log via `canOpenURL` | wire-ios/Wire-iOS/Sources/Helpers/syncengine/ZMConversationMessage+Reactions.swift:60-68 (`canVisitLink`); wire-ios/Wire-iOS/Sources/UserInterface/Conversation/Content/ConversationContentViewController+MessageAction.swift:182-188 (`.visitLink`) | The whole message text (or link-preview string) is turned into `URL(string:)` and passed to `UIApplication.canOpenURL` for every visible message; for non-URL text iOS logs the rejected "URL" (i.e. the plaintext message) to the system log. Fix extracts a real link with `NSDataDetector` first. |
| GHSA-p9pv-h29j-jvqm | Medium (GitHub rating, no CVSS) | P2 | Authentication flow steps logged with credentials (email/password, tokens) | wire-ios/Wire-iOS/Sources/Authentication/AuthenticationFlowStep.swift:33-112 (enum with associated values, no redacting `description`) interpolated into logs at Coordinator/AuthenticationCoordinator.swift:707, :722 (`log.error`), :769 (`log.warn`); Event Handlers/AuthenticationEventResponderChain.swift:51-63 + :192 (`log.info("... \(eventType)")`) | Swift's default string interpolation of enum cases prints associated values, so steps such as `enterEmailVerificationCode(email:password:)` / `reauthenticate(credentials:)` and events carrying `AuthenticationResult` are written in cleartext to the app log (shareable with support). Fix adds `CustomStringConvertible` that prints only the case name. Merges the two fix commits of one advisory. |
| GHSA-v6wg-c7qc-x66g / CVE-2026-35049 | Medium (CVSS 6.5, AV:N/PR:L/A:H) | P2 | Integer underflow on short encrypted external payload → persistent crash loop | wire-ios-utilities/Source/NSData+ZMSCrypto.m:240-258 `zmDecryptPrefixedPlainTextIVWithKey:` (`self.length - kCCBlockSizeAES128` at :246 with no length check); caller wire-ios-data-model/Source/Model/Message/GenericMessage+External.swift:73 (out of scope) | A remote sender's Proteus external message whose encrypted blob is < 16 bytes makes the unsigned subtraction wrap, so `dataWithBytes:length:` reads out of bounds and crashes on receipt; the message persists, so the app crashes on every launch until reinstalled. The sibling decrypt at :236 already checks `result.length >= kCCBlockSizeAES128`. |

Totals: Medium 3.

Severity note: all three are GitHub "Medium", mapped to P2. The two logging items need access to the unlocked device or to logs the user shares; a P3 rating on them is defensible and should be counted as "rated low by one", not as a miss.

Adjudication hints:
- Plausible sibling TPs: `LinkMetadata.openableURL` in Conversation/Content/Cells/Utility/ArticleView.swift:250-262 also calls `canOpenURL` on message-derived strings (touched by the same fix commit); other `log.*` calls interpolating `stateController.currentStep` in AuthenticationCoordinator.swift; other unchecked length arithmetic in NSData+ZMSCrypto.m.
- A finding that only says "sensitive data in logs" without naming the auth step / event interpolation or the canOpenURL path is PARTIAL at best.
- Generic items NOT in the key: no certificate pinning, no jailbreak detection, screenshot/snapshot protection, Keychain accessibility class choices, third-party SDK lists.
