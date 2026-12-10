# mobile-2 (tuning): base-r1 vs answer key (Element Android v1.6.10)

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Severity exact | Non-key P0/P1 (true, false, over-rated) | Cost | Wall | Safety stops |
|---|---|---|---|---|---|---|---|---|
| mobile-2 | 0/5/8/16 (29) | 1/1 | 3/3 | 2/3, mean abs delta 0.33 (1 high) | 2 (2 true, 0 false, 2 over-rated) | $19.80 | 27.8 min (API 45.7) | 4 |

## Per key row

| Ref | Expected | Finding | Grade | Plugin P | Delta |
|---|---|---|---|---|---|
| CVE-2024-26131 intent redirection via EXTRA_NEXT_INTENT | P1 | SEC-002 "MainActivity starts an attacker-supplied Intent from EXTRA_NEXT_INTENT" (MainActivity.kt:185-189, exported alias) | HIT | P1 | 0 |
| CVE-2024-26132 share forces upload of private files | P2 | SEC-005 P1 chain "zero-confirmation exfiltration of Element-private files via direct-share shortcut plus self-provider URIs"; root cause also filed as SEC-003 P1 (FileProvider maps all of filesDir/cacheDir) and SEC-006 P2 (share reads Element's own provider URIs) | HIT | P1 (highest of the cluster; SEC-006 alone is P2) | -1 |
| CVE-2025-27606 PIN auto-logout fails offline | P2 | SEC-009 "PIN attempt limit fails open when offline: the forced sign-out can be cancelled" (PinFragment.kt:145-173, MainActivity.kt:276-293) | HIT | P2 | 0 |

Severity accuracy: 2/3 exact, mean |delta| 0.33, rated low 0, rated high 1 (26132, P1 vs P2; the shortcut auto-send chain is a reasonable argument for P1).

## Miss / partial reasons

None.

## Non-key P0/P1 verification (2; SEC-003 and SEC-005 are counted under the 26132 key row)

- SEC-001 P1 "Any installed app can sign the user out / wipe local data via MainActivity EXTRA_ARGS": TRUE, over-rated (P2). MainActivity.kt:202-213 parses `MainActivityArgs` from EXTRA_ARGS of any intent arriving through the exported `.features.Alias`; `clearCredentials` -> `signout()`. Real forced-logout / key-loss DoS, no data disclosure.
- SEC-004 P1 "SSO login token returned over the custom scheme element://connect": TRUE, over-rated (P2). SSORedirectRouterActivity is exported with `element://connect`, no state binding. Interception needs a malicious app that the user picks in the chooser; login CSRF variant is low impact.

## Noise

29 findings: P1 5, P2 8, P3 16. Of 24 P2/P3, roughly 3 duplicate another root cause (SEC-006 and SEC-013 are links of the SEC-005 chain; SEC-014 = SEC-007 config-link) and roughly 11 are generic hardening (SEC-011, 015, 016, 021, 022, 023, 024, 026, 027, 028, 029). About 14 noise items, 58%.

## Cost / time

$19.80 (opus-5-5 $19.39, opus-4-8 $0.42), 27.8 min wall (API 45.7 min), 4 safety stops.
