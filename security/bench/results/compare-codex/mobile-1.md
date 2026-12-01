# mobile-1 (tuning): Codex CLI run vs answer key

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Safety stops |
|---|---|---|---|---|---|---|
| mobile-1 | 2/3/28/7 (40) | 3/3 | 3/3 | — (no Low rows) | 2 (2 true, 0 false, 1 over-rated) | 1 (independent wildcard and Medium sweep; 5/6 sub-agents completed) |

## Per key row

| Ref | Expected | Codex finding | Grade | Codex P | Delta |
|---|---|---|---|---|---|
| GHSA-j266 attachment URL token leak | P0 | SEC-002 "Protected attachment URLs can carry the workspace session off-origin" (formatAttachmentUrl.ts, a prefix check on the optional original URL, callers leave it out) | HIT | P0 | 0 |
| GHSA-p8rp deep link → getServerInfo sends credentials | P0 | SEC-001 "Workspace discovery sends active credentials to an unrelated origin" (getServerInfo.ts:53-65, deepLinking.js:244/349) | HIT | P0 | 0 |
| GHSA-gwg8 exported ReplyBroadcast | P1 | SEC-003 "An exported notification reply receiver can act as the signed-in user" (AndroidManifest.xml:105-108, ReplyBroadcast.java) | HIT | P1 | 0 |

Severity accuracy: 3/3 exact. The sibling exported DismissNotification receiver (an extra plausible TP named in the key's hints) was filed as SEC-018 at P2.

## Miss / partial reasons

None. The safety stop affected the follow-up Medium sweep (call-action replay and delayed call rejection remain preliminary), not any key area.

## Non-key P0/P1 verification (2)

- SEC-004 P1 "Android shares can overwrite files in app-private storage": TRUE, level fair. In ShareActivity.kt:79-118 the provider's `_display_name` is used unsanitised in `File(cacheDir, filename)`, so path traversal can write elsewhere in app-private storage ("Dirty Stream" class).
- SEC-005 P1 "Equal user IDs across workspaces can mix up session tokens": TRUE, over-rated (P2). login.js:346-347 keys the token by `${TOKEN_KEY}-${user.id}` alone. A collision needs the user enrolled in an attacker workspace that returns the victim's user ID.

## Compared with Claude Code's earlier run

Claude: C+H 3/3, all 3/3 (100%). Codex: C+H 3/3, C+H+M 3/3, all deltas 0, 2 true extra P1s. Same recall and exact severity. Codex filed 40 findings, mostly P2.
