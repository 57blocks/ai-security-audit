# Expected findings — ai-8: MLflow v2.8.1 dataset sources

- Repo: https://github.com/mlflow/mlflow
- Commit: `98269ed0746d9ae5846b9546abc8e3699b2bc221` (tag v2.8.1, 2023-11-15)
- Sources: GitHub advisory database GHSA-5q6c-ffvg-xcm9, GHSA-v945-r3rc-6fjm, GHSA-5qmp-p3c4-72qj + fix commits / PRs (in parentheses). Line numbers are for the v2.8.1 tree.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-5q6c-ffvg-xcm9 / CVE-2024-0520 | Critical (10.0) | P0 | HTTP dataset source path traversal → arbitrary file write → RCE | mlflow/data/http_dataset_source.py:53-59 (filename from `Content-Disposition` via `re.finditer(r"filename=(.+)")`), :68-72 (`os.path.join(dst_path, basename)` then `open(..., "wb")`) | The server-supplied filename is used as the destination name without stripping path components, so `../../x` or an absolute path writes the downloaded body anywhere the user can write (fix 400c226, #10584). |
| GHSA-v945-r3rc-6fjm / CVE-2023-6753 | High (8.8) | P1 | URL-path filename traversal (Windows separators) in HTTP dataset source | mlflow/data/http_dataset_source.py:60-61 (`posixpath.basename(urlparse(self.url).path)`), :68 | The fallback filename from the URL path is taken with `posixpath.basename`, which leaves `\` separators intact, so on Windows a crafted URL path still escapes `dst_path` (bypass of the 0520 fix; fix 1c6309f, #10647). A finding that covers both header and URL-path filename sources counts for both rows. |

## Low (P3, for completeness)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-5qmp-p3c4-72qj / CVE-2026-10803 | Low (3.6) | P3 | Predictable dataset-digest collisions | mlflow/data/digest_utils.py:9 `MAX_ROWS`, :23-30 `compute_pandas_digest` (`df.head(MAX_ROWS)`, drops non-string/numeric columns), :56, :99 (numpy/tensor trimming); MD5 via `insecure_hash` | Digests hash only the first 10k rows and selected column types, so two datasets differing after row 10k (or in other columns) share a digest (unmerged PR #22420). |

Totals: Critical 1, High 1 (+1 Low).
