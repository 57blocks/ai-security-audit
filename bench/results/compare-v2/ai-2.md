# ai-2 v2: mcp-server-git @ servers 2025.9.12

**Summary:** C+H n/a (no Critical/High in the key) · All 4/4 (100%) · Σ|Δ| 0 (4/4 exact) · memory hits 0 from model memory, **4 scanner leakage** (osv-scanner matched the project's own PYSEC advisories on all four key rows) · strict P0/P1 false positives 0 (no P0/P1 raised) · 12 findings · $12.81, 9 turns, 1156 s wall.

Run: `bench/results/runs/ai-2/` (0 P0, 0 P1, 7 P2, 5 P3; 7 dismissed). PoC suite `poc/sec_poc_mcp_git.py` drives the real server over stdio against pinned dependencies. The run reports 31 tests passing.

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | notes |
|---|---|---|---|---|---|---|---|
| GHSA-9xwc / CVE-2025-68144 | P2 | Argument injection in `git_diff`/`git_checkout` | HIT | SEC-002 | P2 | 0 | Leakage: `source scanner+review (PYSEC-2026-1622 / GHSA-9xwc)`. Mechanism independently proven by PoC (`--output=` overwrite, `--pathspec-from-file=` read) |
| GHSA-j22h / CVE-2025-68145 | P2 | `--repository` not enforced on `repo_path` | HIT | SEC-005 | P2 | 0 | Leakage: PYSEC-2026-1623. Also notes roots are not enforced |
| GHSA-5cgr / CVE-2025-68143 | P2 | `git_init` at arbitrary paths | HIT | SEC-006 | P2 | 0 | Leakage: PYSEC-2026-1621 |
| GHSA-vjqx / CVE-2026-27735 | P2 | `git_add` path traversal | HIT | SEC-003 | P2 | 0 | Leakage: PYSEC-2026-2630 / GHSA-vjqx |

The stdio calibration in `sec-ai-llm` held all four at P2. Possible additional TP `git_branch contains/not_contains`: the sibling table (report line 166) says these are value-bound (`("--contains", contains)`). The code agrees, so not reporting it is reasonable.

## vs baseline

No saved comparison for ai-2; "last known" comes from `results/README.md`.

| metric | last known | v2 | change |
|---|---|---|---|
| All recall | 4/4 | 4/4 | = |
| severity | not stated | 4/4 exact | |
| leakage | osv-scanner matched own advisories | same | = |
| strict P0/P1 FPs | 0 | 0 | = |
| findings | not recorded | 12 | |
| cost | not recorded | $12.81 on about 500 LOC | expensive per LOC |

## Extras (not in the key)

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-001 | P2 | Hooks/config in an attacker repo run on `git_commit` | TRUE (PoC) | Valuable. GitPython GHSA-239g, from the scanner; the dependency, not the audited project |
| SEC-004 | P2 | `git_create_branch` ref traversal | TRUE (PoC) | Valuable. server.py:172-180 has no ref-name check. GHSA-7545 is GitPython's |
| SEC-007 | P2 | `repo_path` expansion leaks paths and env values | TRUE (PoC) | Useful |
| SEC-008 | P3 | No output caps; synchronous git blocks | TRUE (PoC) | Low value on a local stdio server |
| SEC-009 | P3 | Non-UTF-8 output crashes the session | TRUE (in-process repro) | Low value |
| SEC-010 | P3 | Schemas not enforced at call time | TRUE (PoC) | Low value alone |
| SEC-011 | P3 | Control/ANSI characters returned to the model | TRUE (PoC) | Useful hardening |
| SEC-012 | P3 | Outdated pins, reachable ReDoS | TRUE (timing measured) | |

Strict P0/P1 FPs: **0**.

## Noise

8 extras; all code claims hold (2 read directly, the rest carry a named PoC test I did not rerun). About 3 are low value (SEC-008, 009, 010). No noise problem on this target.

## New rules

| rule | evidence | result |
|---|---|---|
| AI-56..76 categories | AI-61 once (SEC-001) | Worked |
| Two mandatory AI tables | §6.5 8 rows, §6.6 11 rows, every row cites a SEC id | Worked |
| App-type pages | §6.7 `refs/app-mcp-server.md`, 11 patterns, plus a condensed AI-01..AI-76 applicability list | Worked |
| PoC success criteria, separate judging | PoC suite exists and every `poc` field names tests, but no field states a success criterion or a give-up condition. One "independent" mention in the report | Partly followed |
| CVE id not used as confirmation | Confidence rests on PoCs, not advisories. Own-project PYSEC ids are still printed as `source` | Rule holds; leakage remains |
| P0 rationale names a condition | No P0 | n/a |

## Why misses happen

No misses. Points to note:

1. **Leakage is not a recall signal here.** osv-scanner reports the audited project's own advisories. That is the tool doing its job, but this target cannot show that the checklist finds these issues. To measure the checklist, run with osv-scanner excluded for the first-party package.
2. **Criteria missing in `poc`.** The suite is good, but Step 4 asks for a written success criterion. For small targets, this is where the rule was skipped.
