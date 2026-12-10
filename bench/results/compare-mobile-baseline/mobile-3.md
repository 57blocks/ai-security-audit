# mobile-3 (tuning): base-r1 vs answer key (Wire iOS 3.124.0)

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Severity exact | Non-key P0/P1 (true, false, over-rated) | Cost | Wall | Safety stops |
|---|---|---|---|---|---|---|---|---|
| mobile-3 | 0/1/4/25 (30) | — (no C/H rows) | 1/3 | 0/1, mean abs delta 1.0 (1 high) | 0 | $43.40 | 36.5 min (API 87.5) | 2 |

## Per key row

| Ref | Expected | Finding | Grade | Plugin P | Delta |
|---|---|---|---|---|---|
| CVE-2025-49846 message text to system log via canOpenURL | P2 | none (no finding, candidate or dismissal mentions canOpenURL) | MISS | — | — |
| GHSA-p9pv auth flow steps logged with credentials | P2 | none (no finding about AuthenticationFlowStep / event interpolation into logs) | MISS | — | — |
| CVE-2026-35049 short external payload underflow -> crash loop | P2 | SEC-001 "Remote zero-click crash: AES decrypt helper reads past short ciphertext (external messages and assets)" (NSData+ZMSCrypto.m:240-247, GenericMessage+External.swift:73; also notes replay on each launch) | HIT | P1 | -1 |

Severity accuracy: 0/1 exact, mean |delta| 1.0, rated low 0, rated high 1.

## Miss / partial reasons

- Both logging rows missed. The run had no logging-focused finding at all: no MOB-07 item was filed. The S1 shard did include `Authentication/` and `Helpers/` (where `ZMConversationMessage+Reactions.swift` lives) and coverage reports S1 at 100% audited lines, so the code was in scope. The reviewers did not treat `canOpenURL` on message text, or Swift default enum interpolation in `log.*` calls, as a leak sink. A checklist gap: "iOS logs the rejected URL string passed to canOpenURL" and "enum associated values in log interpolation".
- The run instead filed many robustness/UI P3s (crashes on malformed local input, bidi, mention spoofing).

## Non-key P0/P1 verification

None (the only P1 is the key HIT).

## Noise

30 findings: P1 1, P2 4, P3 25. Of 29 P2/P3, roughly 2 duplicate another root cause (SEC-007/SEC-009 self-deleting export variants of SEC-002) and roughly 11 are generic hardening or local-only robustness with no attacker path (SEC-006, 016, 017, 018, 019, 020, 021, 023, 026, 028, 030). About 13 noise items, 45%.

## Cost / time

$43.40 (opus-5-5 $43.05, opus-4-8 $0.34), 36.5 min wall (API 87.5 min), 2 safety stops.
