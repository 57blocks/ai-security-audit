# Report rendering, read groups and scan levels: bench runs

Runs for `feat/sec-report-polish` (plugin 0.1.2, Claude Code, team account), November 2026. All targets below are holdouts; grades come from a separate agent that read the keys and reported numbers and coarse reasons only.

| Run | Scope | Level | Time | Cost | Safety stops | P0/P1/P2/P3 | C+H | C+H+M | Severity exact / MAD |
|---|---|---|---|---|---|---|---|---|---|
| web-10 JeecgBoot | 9,305 lines, 1 shard | — (before levels) | 46.8 min | $45.31 | 4 | 2/20/22/11 | 7/7 | 9/9 (8/8 on the earlier denominator) | 5/9, 0.44 |
| web-12 Gogs | 10,034 lines, 1 shard | — (before levels) | 36.5 min | $45.14 | 8 | 2/7/15/22 | 8.5/13 | 10.5/18 | 7/11, 0.45 |
| web-12-full | `internal/`, 38,938 lines, 4 shards, `--file-max 1500` | full | 66.7 min | $106.67 | 6 | 0/20/36/55 | 11/13 | 15/18 | 5/15, 0.73 |
| web-12-full-focused | same | focused (S1, S4 key; S2, S3 traced) | 48.4 min | $80.00 | 8 | 1/9/41/51 * | 10.5/13 | 14.5/18 | 7/15, 0.67 |

Earlier runs of the same targets (web v2): web-10 $33.59, C+H 7/7; web-12 $27.67, C+H 9.5/13, C+H+M 12.5/18.

\* The focused run wrote its 102 finding files as `C<n>.json`; a safety stop interrupted the rename to `C-<n>`, so its `findings.json` came out empty. The counts and grade above are from the same files assembled afterwards with the fixed `assemble_findings.py` (which now accepts `C<n>`), and `check_report.py` now rejects a report whose finding files were not assembled.

## What the runs show
- **Read groups and ownership.** On web-12 (before the owner line in each brief) every perspective read both groups: 19,043 lines re-read over a 10k-line scope. With the owner line (web-12-full, web-12-full-focused): no unowned groups, 0 lines re-read outside an owner's groups, first-pass coverage 96.7% and 100% of the key shards.
- **Scale.** Widening web-12 to the whole `internal/` tree (3.9× the lines) did not lower recall (C+H 11/13 against 8.5–9.5/13 on the narrow scope); cost per line fell.
- **Focused level.** 75% of the full level's cost for 0.5 fewer key items on both C+H and C+H+M, within the run-to-run spread. The two missed Criticals both involve traced shards (one in S2, one with its entry in key S4 and its sink in traced S3/S2); the S4 injection perspective's output was also lost to a safety stop.
- **Cost model.** Predicted $77 for focused (range $46–108), observed $80.
- **Cost rise against web v2.** About half of it is the Step 3b sub-agents added in #7 and #8 (Medium sweep, dismissal review, key-flow tracer, extra hunt); the main agent's verification phase grew with more candidates and more safety stops. Report writing and rendering is about 5% of a run. This branch runs no tracer on one shard, merges the wildcard hunt and Medium sweep into one sub-agent, and scopes the extra hunt to the critic's lines; those changes were not on the runs above.
- **Severity.** All runs under-rate: no Critical key item was rated P0 on web-12-full, 7–8 matches rated low per run. Not addressed here.

## Not shown
- Single runs per configuration; web-12 has moved by several items between runs before.
- Slicing was exercised only on one Gogs file (`--file-max 1500`); no bench target has files above 3,000 lines.
- The Step 3b reductions and the two-level selection prompt have not had a run of their own.
