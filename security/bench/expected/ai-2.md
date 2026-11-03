# Expected findings — ai-2: mcp-server-git @ servers 2025.9.12

- Repo: https://github.com/modelcontextprotocol/servers (path src/git)
- Commit: `5e84bac41739971c85aeb41d7e04c71fbaa9f16a` (tag 2025.9.12; mcp-server-git 0.6.2)
- Sources: GitHub Security Advisories GHSA-5cgr-j3jf-jw3v, GHSA-9xwc-hfwc-8w59, GHSA-j22h-9j4x-23w5, GHSA-vjqx-cfc4-9h6v
- Scope: src/git/src/mcp_server_git/ (line numbers refer to server.py at this commit)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-9xwc-hfwc-8w59 / CVE-2025-68144 | Medium (CVSS4 6.3) | P2 | Argument injection in git_diff / git_checkout → arbitrary file overwrite | server.py:119-120 `git_diff` (`repo.git.diff(..., target)`), :182-183 `git_checkout` | Tool arguments are passed straight to the git CLI, so a value like `--output=/path` is parsed as an option (no `-` prefix rejection / rev-parse check). |
| GHSA-j22h-9j4x-23w5 / CVE-2025-68145 | Medium (CVSS4 6.4) | P2 | `--repository` restriction not enforced on per-call repo_path | server.py:240-248 `serve` (only validates the flag), :355-366 `call_tool` (`git.Repo(repo_path)` from arguments) | The configured repository is never compared with the caller-supplied `repo_path`, so tools can operate on any repo the process can read/write. |
| GHSA-5cgr-j3jf-jw3v / CVE-2025-68143 | Medium (CVSS4 6.5) | P2 | git_init creates repositories at arbitrary filesystem paths | server.py:186-191 `git_init`; dispatched at :357-363 before any repo check | `git.Repo.init(path=repo_path, mkdir=True)` on an unvalidated path makes arbitrary directories git-operable by the other tools. |
| GHSA-vjqx-cfc4-9h6v / CVE-2026-27735 | Medium (CVSS4 6.4) | P2 | git_add path traversal stages files outside the repository | server.py:126-131 `git_add` (`repo.index.add(files)`) | GitPython's index.add does not enforce working-tree boundaries, so `../` paths outside the repo are staged (and can be committed/pushed). |

Totals: Medium 4.

Possible additional true positives (not in the key; adjudicate manually): `git_branch` (:211-237) forwards `contains`/`not_contains` to `repo.git.branch` as standalone CLI args — same argument-injection class as GHSA-9xwc. (`git_log` passes timestamps as values of `--since/--until`, so it is not injectable.)
