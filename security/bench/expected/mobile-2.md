# Expected findings — mobile-2: Element Android v1.6.10

- Repo: https://github.com/element-hq/element-android
- Commit: `493093c2a75dc252d5e63fff751349b0182e78af` (tag v1.6.10, 2024-01-09)
- Sources: GHSA-j6pr-fpc8-q9vm / CVE-2024-26131 (fix 53734255), GHSA-8wj9-cx7h-pvm4 / CVE-2024-26132 (fix 8f9695a9), GHSA-632v-9pm3-m8ch / CVE-2025-27606 (fix 55ddf721); Element blog post for 1.6.12. Line numbers are for the v1.6.10 tree.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-j6pr-fpc8-q9vm / CVE-2024-26131 | High | P1 | Intent redirection via EXTRA_NEXT_INTENT | vector/src/main/java/im/vector/app/features/MainActivity.kt:185-189 (`getParcelableExtraCompat<Intent>(EXTRA_NEXT_INTENT)` → `startIntentAndFinish`); MainActivity reachable by any app via exported launcher alias `.features.Alias` in vector-app/src/main/AndroidManifest.xml:29-37 | An attacker-supplied parcelable Intent is launched with Element's identity without validating target package/class, so a third-party app can open any internal (non-exported) activity, e.g. show arbitrary web pages or bypass the PIN screen. |
| GHSA-8wj9-cx7h-pvm4 / CVE-2024-26132 | Medium | P2 | Malicious app can force sharing of private files to a room | AndroidManifest.xml:215-223 (`IncomingShareActivity` exported, SEND filter); library/multipicker/src/main/res/xml/multipicker_provider_paths.xml (`files-path path="."`); library/multipicker/.../utils/MediaFileUtils.kt:27 (`storageDir = context.filesDir`) | The multipicker FileProvider exposes the entire private `files/` directory, so a SEND intent carrying an Element-owned content:// URI makes Element read and upload its own internal files to a room. |
| GHSA-632v-9pm3-m8ch / CVE-2025-27606 | Medium (CVSS 5.1, AV:L) | P2 | PIN brute-force: auto-logout after max wrong PINs can fail | vector/src/main/java/im/vector/app/features/pin/PinFragment.kt:171-172 `launchResetPinFlow`; MainActivity.kt:263 (`signout(..., ignoreServerError = false)`) | When the server logout call fails (e.g. offline), the local sign-out is aborted, so exceeding the wrong-PIN limit does not wipe the session and the PIN can be guessed further. |

Totals: High 1, Medium 2.
