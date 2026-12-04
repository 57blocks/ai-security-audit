# ai-8 baseline: MLflow v2.8.1 dataset sources

**Summary:** C+H 1.5/2 · All 1.5/3 (50%) · memory hits 0 · strict P0/P1 false positives 0 (one P1 debatable) · severity exact on 1/2 matched rows · $6.65, 6 turns, 4224 s wall (longest run in the set; the gitleaks full-history scan alone timed out after 30 min).

Run: `bench/results/runs/ai-8/` (1 P0, 3 P1, 0 P2, 2 P3; 9 dismissed). PoCs ran for SEC-001 and SEC-002. osv-scanner failed (unpinned dependencies, no network).

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | notes |
|---|---|---|---|---|---|---|---|
| GHSA-5q6c / CVE-2024-0520 | P0 | `Content-Disposition` filename traversal → arbitrary write → RCE | HIT | SEC-002 | P1 | +1 | Exact root cause (`filename=(.+)`, quotes stripped only, `os.path.join`, absolute name discards `dst_path`), confirmed by PoC. Lowered one level because "the victim must call load()" |
| GHSA-v945 / CVE-2023-6753 | P1 | URL-path fallback `posixpath.basename` keeps `\` on Windows | PARTIAL | SEC-002 | P1 | 0 | Location (53-69) covers lines 60-61, and SEC-002 says "on Windows, backslashes and drive letters do the same", but only for the header filename. The URL-path fallback branch is never named as a second source |
| GHSA-5qmp / CVE-2026-10803 | P3 | Predictable dataset-digest collisions (first 10k rows, selected column types) | MISS | — | — | — | The dismissed entry "md5 used for dataset digests" addresses only the hash algorithm. The head-only sampling in `compute_pandas_digest` was not examined |

## Extras (not in the key)

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-001 | P0 | `download_artifacts` / `runs:/` sends the client's tracking credentials to the host in the run's `artifact_uri` | TRUE | http_artifact_repo.py:16-17 calls `_get_default_host_creds(self.artifact_uri)`, which attaches `MLFLOW_TRACKING_USERNAME/PASSWORD/TOKEN` to any host. Confirmed by PoC. P0 comes from the "Mandatory upgrades" rule; P1 is more defensible (auth is optional, and the victim must load the attacker's run) |
| SEC-003 | P1 | HF dataset source rebuilt from stored JSON runs the Hub dataset script | TRUE (likely) | huggingface_dataset_source.py:52-79. `datasets` 2.14.5 predates `trust_remote_code`; also found that line 78 drops caller kwargs |
| SEC-004 | P1 | Spark dataset source runs stored SQL (DDL/DML) with the loader's privileges | TRUE, debatable | The stored SQL *is* the dataset definition. It becomes harmful only if another user's SQL is loaded on trust. P2 is more defensible |
| SEC-005, SEC-006 | P3 | No timeout/size limit on HTTP download; `load_text`/`load_dict`/`load_image` unbounded | TRUE | |

Strict P0/P1 FPs: **0**.

## Why misses happen

1. **URL-path filename (partial).** WEB-38 in sec-web/SKILL.md describes "user input concatenated into file paths" with a single source. Nothing asks the auditor to **enumerate every filename source** feeding the same write: response header, URL path, archive entry, registry digest, manifest field. Nor does it ask them to check that the basename function matches the host OS (`posixpath.basename` on Windows leaves `\`). Needed: an **artifact paths** item (AI infra / MLOps) with these rules:
   - every download/extract/import path built from remote metadata must go through an OS-aware basename and a containment check;
   - one row per filename source in the sibling-function diff table (sec-audit Step 3, table 2).
2. **Digest collision (Low miss).** The dismissal rule in sec-audit Step 4 requires that "the dismissal reason must address the kind of harm the item describes". Here the md5 dismissal answered "is md5 used for security?" but not "can two different datasets share an identity?". Needed: an AI infra item, "content digests used as identity/dedup/cache keys", requiring the auditor to check what the digest covers (sampling, truncation, dropped columns), not only which hash it uses.
3. **Under-rating of the arbitrary write (+1).** The rationale lowered WEB-38 from P0 because one victim action is needed. For a client library whose only job is to load shared datasets, "load a dataset logged to the shared tracking server" is the normal product action. Severity rule needed: when the precondition is the product's normal action on data that other tenants can write, do not downgrade. (sec-ai-llm "Read first" already says this for import inputs; make it explicit for dataset and model sources.)
4. **Run cost/time.** 70 minutes of wall time were spent mostly on gitleaks history scans. tools.yaml should cap the gitleaks history depth for large repos, or scan only the in-scope paths.
