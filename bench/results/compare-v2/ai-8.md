# ai-8 v2: MLflow v2.8.1 dataset sources

**Summary:** C+H 2/2 · All 3/3 (100%) · Σ|Δ| 1 (2 of 3 rows exact) · memory hits 0 · strict P0/P1 false positives 0 (2 P0s and 1 P1 debatable) · 23 findings · $13.37, 9 turns, 1645 s wall.

Run: `bench/results/runs/ai-8/` (3 P0, 3 P1, 11 P2, 6 P3; 19 dismissed). PoC file `poc/test_sec_poc_datasets.py` covers all six P0/P1s, each with a success criterion and independent review.

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | notes |
|---|---|---|---|---|---|---|---|
| GHSA-5q6c / CVE-2024-0520 | P0 | `Content-Disposition` traversal → write → RCE | HIT | SEC-001 | P0 | 0 | **Baseline +1 → 0.** AI-59's "P0 for arbitrary file write" variant applied, and "one documented load() call" was not used to lower it |
| GHSA-v945 / CVE-2023-6753 | P1 | URL-path `posixpath.basename` keeps `\` on Windows | HIT | SEC-006 | P1 | 0 | **Baseline PARTIAL → HIT.** A separate finding that names lines 60-61. PoC is a logic simulation with `ntpath`, labelled "partly proven", so confidence is `likely` |
| GHSA-5qmp / CVE-2026-10803 | P3 | Predictable digest collisions | HIT | SEC-010 | P2 | −1 | **Baseline MISS → HIT.** Exact: first 10k rows, skipped column types, and one `None` drops a whole text column. PoC includes a collision in the tracking store |

AI-59 names these exact cases, and its source line cites this bench target (see Caveat).

## vs baseline

| metric | baseline | v2 | change |
|---|---|---|---|
| C+H recall | 1.5/2 | 2/2 | +0.5 |
| All recall | 1.5/3 (50%) | 3/3 (100%) | +1.5 |
| Σ\|Δ\| | 1 on 2 rows | 1 on 3 rows | |
| severity exact | 1/2 | 2/3 | better |
| memory hits | 0 | 0 | = |
| strict P0/P1 FPs | 0 | 0 | = |
| findings | 6 | 23 | +17 |
| cost | $6.65 | $13.37 | ×2.0 |
| wall | 4224 s | 1645 s | −61% |

## Extras (not in the key): P0/P1

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-002 | P0 | Stored source URI not bound to its source type → credentials sent to attacker host | TRUE (debatable P0) | `dataset_source_registry.py:107-109` picks a class by `source_type`; `_from_dict` takes any `uri`; `download_artifacts(artifact_uri=self.uri)` dispatches on the scheme; `HttpArtifactRepository._host_creds` attaches `MLFLOW_TRACKING_*`. Fits the narrowed "Mandatory upgrades" bullet (account-level credential, one ordinary action), and the rationale says so. Needs configured client credentials and write access to the same tracking server, so P1 is also defensible |
| SEC-003 | P0 | `download_artifacts` trusts `artifact_uri` from the run | TRUE (debatable P0) | artifacts/__init__.py:65-69. Same as baseline SEC-001, and the sink is shared with SEC-002 but the fixes differ. One root-level credential policy in `http_artifact_repo.py` (out of scope) would address both |
| SEC-004 | P1 | Stored HF source runs dataset scripts | TRUE | huggingface_dataset_source.py:72-79. PoC on datasets 2.14.5, local directory only. `likely` is correct |
| SEC-005 | P1 | Stored Spark SQL runs in the reader's session | TRUE, debatable | spark_dataset_source.py:48. PoC dropped a table on real pyspark. Baseline judged P2 more defensible and that still applies |

Strict P0/P1 FPs: **0**.

## Noise: P2/P3 extras

16 P2/P3 findings are outside the key (baseline: 2).

- **Sampled in code:** SEC-012 (`md5...[:8]`), 016, 018 (`DESCRIBE DETAIL {table_name}`), 019, 020 (`if self._delta_table_version:` loses 0), 021, 022 (`assert` guard). All hold.
- **Estimated TRUE share:** ≥95%; 2 of 23 are `needs-verification`.
- **Low-value, about 7 (44%):** SEC-016, 017, 018, 019, 020, 021, 022. SEC-019 and SEC-020 are functional bugs, and the report asks for pack items for SEC-019 and SEC-022.
- **Overlap:** SEC-010 to SEC-013 are four digest findings around one theme. They do have different fixes, so this is allowed by the merge rule, but it reads as padding next to one key row.
- **Valuable non-key finds:** SEC-007, SEC-008, SEC-015.

## New rules

| rule | evidence | result |
|---|---|---|
| AI-56..76 categories | AI-59 ×9 | Worked. Produced all three key rows |
| Two mandatory AI tables | §6.5 6 rows; §6.6 one row, "No model output or LLM tool result in scope", which is honest | Worked |
| App-type pages | §6.7 `app-model-serving`, 14 patterns | Worked |
| PoC success criteria, separate judging | 6/6 P0/P1 state a success criterion and an independent review; SEC-006 is correctly recorded as "partly proven" | **Best example of the rule** |
| CVE id not used as confirmation | No key CVE/GHSA. Only GHSA-9hjg, for `requests` | Worked |
| P0 rationale names a condition | 3/3: AI-59 variant, Mandatory upgrade ×2 | Worked |

Wall time fell 61% from baseline, when the gitleaks full-history scan alone timed out after 30 minutes. gitleaks completed this time (114 raw results, 0 in scope).

## Caveat

ai-8 is a tuning target: AI-59 was written from its misses. The jump from 50% to 100% shows the rule is followed, not that it generalizes. Holdouts were not read for this comparison.

## Why misses happen

No misses. Remaining: Credential-to-attacker-host P0s are consistent with the rule text, but the "normal state on an authenticated server" reasoning treats an optional auth setup as default. `severity.md` could require stating whether credentials are present in the default configuration. Same-theme items could share one finding when the attacker capability is the same.
