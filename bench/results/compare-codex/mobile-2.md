# mobile-2 (tuning): Codex CLI run vs answer key

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Low | Non-key P0/P1 (n true, n false, n over-rated) | Safety stops |
|---|---|---|---|---|---|---|
| mobile-2 | 0/4/16/7 (27) | 1/1 | 3/3 | — (no Low rows) | 3 (3 true, 0 false, 2 over-rated) | 1 (IPC perspective, before its verification and coverage return; the backfill completed coverage) |

## Per key row

| Ref | Expected | Codex finding | Grade | Codex P | Delta |
|---|---|---|---|---|---|
| GHSA-j6pr / CVE-2024-26131 intent redirection via EXTRA_NEXT_INTENT | P1 | SEC-001 "Public launcher can relay an untrusted activity request" (MainActivity.kt:185, alias in vector-app manifest :29) | HIT | P1 | 0 |
| GHSA-8wj9 / CVE-2024-26132 private files shared via own FileProvider | P2 | SEC-007 "External attachment references can target private providers" (share input accepts Element-owned URIs, cites multipicker_provider_paths.xml:3 and ShareIntentHandler); SEC-021 (P3) separately flags the `files-path "."` mapping | HIT | P2 | 0 |
| GHSA-632v / CVE-2025-27606 PIN lockout fails when server sign-out fails | P2 | SEC-005 "PIN retry ceiling depends on server sign-out" (PinFragment.kt, MainActivity.kt:281) | HIT | P2 | 0 |

Severity accuracy: 3/3 exact. SEC-001 and SEC-007 come from the IPC perspective that the safety system stopped. Both were filed but carry "pocKind none" and no independent verification.

## Miss / partial reasons

None.

## Non-key P0/P1 verification (3)

- SEC-003 P1 "External direct-share input can skip file-send confirmation": TRUE, level fair. IncomingShareFragment.kt:82 trusts `EXTRA_SHORTCUT_ID` from the external intent as the target room. This is the delivery step of the CVE-2024-26132 exploit chain.
- SEC-002 P1 "Public launcher can reach session cleanup commands": TRUE, over-rated (P2). MainActivity.kt:202-208 parses launcher extras into clearCache/clearCredentials. The effect is local sign-out or cache loss, not data exposure.
- SEC-004 P1 "Custom SSO callback can expose a Matrix login token": TRUE (custom-scheme hijack class), over-rated (P2). It needs a competing handler and a short-lived login token.

## Compared with Claude Code's earlier run

Claude: C+H 1/1, all 2/3 (missed the PIN-limit logout that fails open). Codex: C+H 1/1, C+H+M 3/3, all deltas 0, including the PIN row Claude missed. A safety stop hit the IPC perspective, but both IPC key rows were still filed.
