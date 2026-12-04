# Expected findings — web-2: LinkAce v2.5.5

- Repo: https://github.com/Kovah/LinkAce
- Commit: `1035d0f0c88c7d47b8e20632c61690643694cf73` (tag v2.5.5, 2026-04-12)
- Sources: GitHub Security Advisories (Kovah/LinkAce) listed below; each location re-verified in the v2.5.5 tree.
- Scope: app/, routes/, resources/views/components/, resources/views/models/links/

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-jx4g-ph82-x9mm / CVE-2026-45343 | High (8.5) | P1 | Stored XSS in admin audit log via SSO display name | app/Http/Controllers/SocialiteController.php:35-36,61 (source); app/View/Components/History/ActivityEntry.php:36; resources/views/components/history-entry.blade.php:2 (`{!! $change !!}`) | OAuth-provided name is saved without the `alpha_dash` validation used elsewhere and later interpolated unescaped into an audit-log entry rendered raw for admins. |
| GHSA-37m5-936h-w455 / CVE-2026-45344 | High (8.1) | P1 | Setup DB password newline injection into .env → pre-auth RCE | app/Http/Controllers/Setup/DatabaseController.php:98-115 `storeConfigurationInEnv` (via `configure` :30); app/Http/Requests/SetupDatabaseRequest.php (no format rules); unauthenticated /setup routes in routes/web.php | Unescaped DB credentials are written into `.env` with `preg_replace`, letting a quote+newline inject arbitrary env vars (e.g. MAIL_SENDMAIL_PATH) on an uninitialised instance. |
| GHSA-6r73-pchm-4m39 / CVE-2026-49436 | High (7.3) | P1 | Stored XSS via `javascript:` URL in bulk link API | app/Http/Requests/Models/Api/BulkStoreLinksRequest.php:14 (`models.*.url` lacks `url` rule); sink resources/views/models/links/partials/show/link-details.blade.php:23 | Bulk-create API skips the URL-format validation of the normal store request, and the stored URL is rendered as an `href`. |
| GHSA-cj8f-h888-m57m / CVE-2026-45342 | High (7.1) | P1 | IDOR: any user can update others' links/lists/tags/notes | app/Policies/LinkPolicy.php:29-31 (and LinkListPolicy, TagPolicy, NotePolicy `update`); app/Policies/Api/AuthorizesUserApiActions.php:26-37 `userCanUpdateModel`; BulkEdit controllers | `update()` policies reuse the visibility-based "can view" check instead of requiring ownership, so any non-private resource is writable by every user. |
| GHSA-p25r-m7hm-2rh2 / CVE-2026-104184 | High (7.1) | P1 | Mass assignment of `user_id` in API link update | app/Http/Controllers/API/LinkController.php:61-63 (`$request->all()`); app/Models/Link.php:62 (`user_id` fillable) | Raw request body instead of validated data is passed to `$link->update()`, and `user_id` is fillable, enabling ownership transfer / content injection. |
| GHSA-568c-jrfp-ffjg / CVE-2026-59968 | Medium (~4.3-6.5) | P2 | List-links API leaks other users' private links | app/Http/Controllers/API/ListLinksController.php:18 | Links of a viewable list are returned without the `visibleForUser()` scope used by every other handler. |
| GHSA-j8h3-8j87-6q88 / CVE-2026-104186 | Medium (4.3) | P2 | Atom feed IDOR exposes private list/tag names | app/Http/Controllers/App/FeedController.php:46 `listLinks`, :78 `tagLinks` | Route-model-bound list/tag is used with no policy/visibility check, so private list/tag metadata is returned. |
| GHSA-m2vw-5qrg-6x57 / CVE-2026-104185 | Medium (4.3) | P2 | HTML import duplicate check is an oracle for other users' private URLs | app/Actions/ImportHtmlBookmarks.php:42 (`Link::whereUrl(...)`) | Duplicate detection queries all users' links, and the skipped/queued counts reveal whether any user (incl. private) saved a URL. |

Totals: High 5, Medium 3.
