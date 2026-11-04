# Expected findings — ai-4: ComfyUI-Manager 2.51

- Repo: https://github.com/Comfy-Org/ComfyUI-Manager (formerly ltdrdata/ComfyUI-Manager)
- Commit: `8db932afd9c508fde14a7a721720d13f8a5c0680` (V2.51, parent of fix ffc095a3, 2024-09-23)
- Sources: GHSA-7p9r-9x76-5h9r (CVE-2024-21574), GHSA-562r-8445-54r2 (CVE-2026-22777). Line numbers are for this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-7p9r-9x76-5h9r / CVE-2024-21574 | Critical (10.0) | P0 | Unvalidated `pip` field in `/customnode/install` → RCE | glob/manager_server.py:784-822 `install_custom_node` (pip loop :818-822 → `core.try_install_script` with `[python, -m, pip, install, pkg]`); risk check glob/manager_server.py:61-73 `get_risky_level` | Only the `files` URLs are checked against the custom-node DB; each `pip` entry from the unauthenticated JSON body is passed to `pip install`, so an attacker-chosen package/URL is installed and its setup code runs (fix ffc095a: pip names must appear in the DB or the request is blocked). |
| GHSA-562r-8445-54r2 / CVE-2026-22777 | High (7.5) | P1 | CRLF injection into config.ini via setting endpoints | glob/manager_server.py:1077-1129 (`/manager/preview_method`, `/badge_mode`, `/default_ui`, `/component/policy`, `/dbl_click/policy`) and setters :138-152; glob/manager_core.py:205-224 `write_config` | Raw `value` query parameters are stored and written with ConfigParser; embedded CR/LF adds arbitrary keys such as `security_level = weak`, disabling the security policy that gates installs (fix f4fa394e/ef8703a3 sanitize values). |

Totals: Critical 1, High 1.

Possible additional true positives (not in the key; adjudicate manually): `/snapshot/remove` and `/snapshot/restore` (glob/manager_server.py:599-632) join the `target` query parameter into a path without validation (traversal → delete any `.json` file / stage an arbitrary JSON as the restore script); fixed alongside GHSA-562r in f4fa394e but not covered by an advisory. State-changing GET routes are also CSRF-able.
