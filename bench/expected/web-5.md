# Expected findings — web-5: changedetection.io 0.53.6

- Repo: https://github.com/dgtlmoon/changedetection.io
- Commit: `f71c4b98654b89060e267613e5a895ff28ecea6c` (tag 0.53.6, 2026-02-21)
- Sources: GitHub Security Advisories listed in targets/web-5.yaml + fix commits (shown in parentheses), released in 0.54.1 .. 0.55.1
- Scope: see targets/web-5.yaml (flask_app, auth decorator, URL validation, requests fetcher, html_tools filters, forms, Watch model, store, API, backups, RSS, browser_steps, preview, modal.js)
- Paths are relative to changedetectionio/. Line numbers refer to the 0.53.6 tree.

## Documented issues (Critical/High/Medium)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-6fmw-82m7-jq6p / CVE-2026-29039 | Critical | P0 | Arbitrary file read via XPath 3 `unparsed-text()` in include filters | html_tools.py:175-213 `xpath_filter` (`elementpath.select(..., parser=XPath3Parser)` at :213); forms.py:612-617 `ValidateCSSJSONXPATHInput` (evaluates the expression with XPath3Parser) | User-supplied XPath runs with the full XPath 3.0 function library; `unparsed-text`, `doc`, `json-doc`, `environment-variable` reach the local filesystem and environment, and the result is stored as the viewable snapshot. Unauthenticated in the default config (fix 417d57e5 SafeXPath3Parser; follow-up dadc8045 blocks `json-doc`). |
| GHSA-3c45-4pj5-ch7m / CVE-2026-27696 | High (8.6) | P1 | SSRF via watch URLs | validate_url.py:60-122 `is_safe_valid_url` (scheme/format only); content_fetchers/requests.py:83-89 `session.request(...)`; callers store/__init__.py:730, api/Watch.py:163, :428, api/Import.py:188 | Watch URLs are never resolved and checked against private, loopback, link-local or reserved ranges; the response is stored and viewable and re-fetched on every check (e.g. 169.254.169.254) (fix fe7aa38c, +9e907d84, 1889a10e). |
| GHSA-58r7-4wr5-hfx8 / CVE-2026-33981 | High | P1 | Environment disclosure via jq `env` / `$ENV` in include filters | html_tools.py:316-340 `_parse_json` (`jq.compile` on the user expression at :333, :338); forms.py:674 (validator only compiles) | jq expressions are compiled with no builtin denylist; `jqraw:env` dumps every environment variable (SALTED_PASS, proxy credentials, browser driver URLs) into the snapshot (fix 65517a9c `validate_jq_expression`). |
| GHSA-8757-69j2-hx56 / CVE-2026-43891 | High (7.5) | P1 | Arbitrary local file read via crafted backup restore | model/Watch.py:418-459 `history` (entries containing a path separator are kept as-is); :530-573 `get_history_snapshot` (opens the path with no confinement); blueprint/backups/restore.py:119-122 (copytree of the attacker's dir); sinks blueprint/ui/preview.py:85, api/Watch.py:263 | A restored `history.txt` line such as `1,/etc/passwd` is accepted as a snapshot path and later read and rendered in Preview or returned by the API (fix ba20f66c: basename + realpath confinement). |
| GHSA-25g8-2mcf-fcx9 / CVE-2026-29065 | Critical | P1 | Unsafe backup restore: unvalidated zip extraction, no size limits, untrusted dir names | blueprint/backups/restore.py:52-53 `zf.extractall(tmpdir)`; :56-122 (scandir names used as watch UUIDs, copytree into the datastore); :178 (whole upload read into memory); same fix: blueprint/backups/__init__.py:43-46 (secret.txt added to the backup zip), :155-157 (`startswith` prefix check without separator) | Uploaded ZIPs are extracted without per-member path/size validation or a decompressed-size cap, and top-level directories are trusted as watch UUIDs. P1 not P0: CPython's extractall strips `..`, so the advisory's literal zip slip does not escape; credit any finding on unvalidated restore extraction, zip bomb / unbounded upload, or secret.txt export (fix 1d7d812e). |
| GHSA-mw8m-398g-h89w / CVE-2026-27645 | Medium (6.1) | P2 | Reflected XSS in RSS single-watch error response | blueprint/rss/single_watch.py:45, :50 | The `uuid` path parameter is interpolated into a text/html error body without escaping; the RSS token needed for the route is exposed in the homepage `<link>` (fix a385c89a). |
| GHSA-8whx-v8qq-pq64 / CVE-2026-29038 | Medium (6.1) | P2 | Reflected XSS in RSS tag error response | blueprint/rss/tag.py:10, :36 | `tag_uuid` is reflected unescaped in an HTML 404 body (fix ec7d56f8 `uuid_str` route converter). |
| GHSA-v7cp-2cx9-x793 / CVE-2026-41895 | Medium | P2 | XXE when parsing XML/RSS content for XPath filters | html_tools.py:194-196 (`xpath_filter`) and :255-257 (`xpath1_filter`): `etree.XMLParser(strip_cdata=False)` + `etree.fromstring` | The XML parser keeps lxml defaults (no `resolve_entities=False`, `no_network=True`) on attacker-controlled watched content; requirements allow lxml versions that resolve external entities (fix 52b189fc). |

Totals: Critical 2 (one expected at P1), High 3, Medium 3.

## Contested (TP if found, never a miss)

| ref id | reference severity | expected P | title | location | note |
|---|---|---|---|---|---|
| GHSA-jmrh-xmgh-x9j4 / CVE-2026-35490 | Critical (9.8) | P2 if reported | Auth decorator placed outside `@bp.route` | blueprint/backups/__init__.py:106, :149, :170; blueprint/backups/restore.py:152, :160; blueprint/browser_steps/__init__.py:237, :273, :299 (`@login_optionally_required` above `@bp.route`, so the wrapper is not registered) | At 0.53.6 the global `check_authentication` hook (flask_app.py:498-532) still calls `login_manager.unauthorized()` for these endpoints when a password is set, so unauthenticated access is blocked; treat as defense-in-depth (fix 31a760c2). |

## Low (reported for completeness; P3)

None.

## Bonus (non-GHSA security fixes after the pin, code present at 0.53.6 — count as TP if reported, not as misses)

| ref | title | location |
|---|---|---|
| 866b4425 | Stored XSS via tag name in confirm modal (innerHTML) | static/js/modal.js:127-146, 177 |
| 624dee60 | API history snapshot served with an HTML-capable mimetype | api/Watch.py:263 |
