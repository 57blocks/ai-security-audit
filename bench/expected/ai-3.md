# Expected findings — ai-3: Langflow 1.2.0

- Repo: https://github.com/langflow-ai/langflow
- Commit: `0134485d5d29e384ce6be42b9deef6b64ffe8f89` (tag 1.2.0, 2025-02-25)
- Sources: GitHub Security Advisories / GitHub Advisory Database (links in targets/ai-3.yaml) + fix commits/PRs (in parentheses). Paths are relative to `src/backend/base/langflow/`; line numbers are for the 1.2.0 tree.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-rvqx-wpfh-mfx7 / CVE-2025-3248 | Critical (CISA KEV) | P0 | Unauthenticated RCE via `/api/v1/validate/code` | api/v1/validate.py:12-22 `post_validate_code` (no `CurrentActiveUser`); utils/validate.py:24-63 `validate_code` (`importlib.import_module` :48, `exec(code_obj)` :57) | The endpoint has no auth dependency and `validate_code` compiles and `exec`s every top-level function definition from the request; decorators and default arguments are evaluated at definition time, so arbitrary code runs (fix faac4db). |
| GHSA-577h-p2hh-v4mv / CVE-2025-34291 | Critical (8.8) | P0 | Credentialed wildcard CORS + SameSite=None refresh cookie → account takeover | main.py:167-174 (`origins = ["*"]` with `allow_credentials=True`); services/settings/auth.py:37 (`REFRESH_SAME_SITE = "none"`); api/v1/login.py:123-158 `/refresh` | Any origin can make credentialed requests and read responses; the refresh cookie is sent cross-site, so a malicious page mints fresh tokens and then uses code-execution endpoints (fix PRs #9240/#9441/#10139/#10696). |
| GHSA-jxw3-mjmx-3pqm / CVE-2026-9205 | Critical (9.1) | P0 (P1 acceptable: needs SECRET_KEY) | Weak Fernet key derivation for stored credentials | services/auth/utils.py:351-367 `ensure_valid_key` / `get_fernet` | Short secrets seed Python `random` (Mersenne Twister) to derive the Fernet key; long secrets are used raw as key material, so anyone with or guessing the secret decrypts every stored API key (fix 094694d). |
| GHSA-ph9w-r52h-28p7 / CVE-2026-33497 | High | P1 | Unauthenticated path traversal in profile-picture download (reads `secret_key`) | api/v1/files.py:128-144 `download_profile_picture` | `folder_name`/`file_name` path params are joined onto the config dir without validation or auth; `../secret_key` returns the JWT signing key → forge tokens for any user (fix PR #12263). |
| GHSA-7grx-3xcx-2xv5 / CVE-2026-33484 | High (7.5) | P1 | Unauthenticated image download IDOR | api/v1/files.py:103-125 `download_image` | No auth and no `get_flow` ownership dependency; any flow's images are served given flow_id + file name. |
| GHSA-8c4j-f57c-35cf / CVE-2026-34046 | High | P1 | Any authenticated user can read/modify/delete any flow | api/v1/flows.py:226-241 `_read_flow` (used by GET :244, PATCH :257, DELETE :318) | The user_id filter is applied only when AUTO_LOGIN is on; with auth enabled the query matches any flow by id (fix PR #8956). |
| GHSA-rf6x-r45m-xv3w / CVE-2026-33053 | High | P1 | API key deletion IDOR | api/v1/api_key.py:44-53 `delete_api_key_route`; services/database/models/api_key/crud.py:45-51 | Deletes the key by id without checking it belongs to the caller (fix fdc1b3b). |
| GHSA-c5cp-vx83-jhqx / CVE-2026-21445 | High | P1 | Monitor endpoints missing authentication | api/v1/monitor.py:43 `GET /messages`, :144 `DELETE /messages/session/{id}`, :162 `GET /transactions` (also :25/:34 `/builds`) | Routes are declared without `get_current_active_user`, so unauthenticated callers read conversations/transactions and delete messages (fix 3fed9fe). |
| GHSA-9c59-2mvc-vfr8 / CVE-2026-33760 | High (8.8) | P1 | Monitor API IDOR (no ownership checks) | api/v1/monitor.py:25-40 builds, :71-77 delete messages, :80-104 update message, :107-141 rename session, :144-159, :162-176 | Resources are addressed by message id / session id / flow_id with no join to `Flow.user_id == current_user.id`. |
| GHSA-7hw8-6q6r-4276 / CVE-2026-55423 | Medium (6.1) | P2 | Logout does not clear the session | api/v1/login.py:161-165 `logout` | `delete_cookie` is called without the httponly/samesite/secure/domain attributes used when setting the cookies, so the browser keeps them (fix PRs #10527/#10528). |

## Low (P3, for completeness)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-5jjf-wcvf-923w / CVE-2026-6597 | Low (2.7) | P3 | Incomplete API-key redaction on flow export | api/utils.py:37-50 `has_api_terms` / `remove_api_keys` | Redaction relies on a name heuristic ("api" + "key"/"token") and the `password` flag, so other secret fields stay in exported/shared flows. |

Totals: Critical 3, High 6, Medium 1 (+1 Low).

Possible additional true positives (not in the key; adjudicate manually): `GET /api/v1/files/download/{flow_id}/{file_name}` (files.py:74-100) also lacks auth/ownership at 1.2.0; `/api/v1/validate/prompt` (validate.py:25) is unauthenticated.
