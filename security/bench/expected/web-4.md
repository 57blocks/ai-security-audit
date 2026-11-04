# Expected findings — web-4: Halo v2.24.0

- Repo: https://github.com/halo-dev/halo
- Commit: `82614b322a2ce52c944d4d3c30967520713bfbd7` (tag v2.24.0, 2026-04-16)
- Sources: GitHub Security Advisories listed in targets/web-4.yaml + fix commits (shown in parentheses), released in 2.24.1, 2.24.3, 2.27.0 and 2.27.2
- Scope: see targets/web-4.yaml (theme resolution and dialect processors, UC/console endpoints, user and attachment services, migration, security/authorization, role templates)
- `A/` = application/src/main/java/run/halo/app/. Line numbers refer to the v2.24.0 tree.

## Documented issues (Critical/High/Medium)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-7mxx-m76m-ff49 | High | P1 | Delegated user manager can escalate to super administrator | A/core/endpoint/console/UserEndpoint.java:667-675 `grantPermission` → A/core/user/service/impl/UserServiceImpl.java:170 `grantRoles`; UserEndpoint.java:446-460 `createUser` (`userRequest.roles()`) → UserServiceImpl.java:328 `createUser`; UserEndpoint.java:579-590 `changeAnyonePasswordForAdmin`; application/src/main/resources/extensions/role-template-user.yaml:19 (`users/permissions`, `users/password` granted to the manage-users template) | Role names in the request (including `super-role`) are bound without checking that the caller holds or may delegate them, and a user manager can reset any user's password, including a super admin's. A non-super-admin with the "User manage" role becomes super admin (fix 8660db029b: `requireSuperAdministrator()` on grant/password reset, roles removed from create, role template narrowed). |
| GHSA-77mw-wphr-8cwg | Medium | P2 | Unauthenticated path traversal through `preview-theme` | A/theme/ThemeResolver.java:61-76 `getTheme` (`themeRoot.get().resolve(themeName)` at :75 with the `preview-theme` query value), :40-42 `getThemeContext`; gate `ThemeActivationState.supportsPreviewTheme` :127-136 (true for anonymous unless preview is disabled, default false) | The query-supplied theme name is resolved under the themes root without normalization or `FileUtils.checkDirectoryTraversal` (which the static-asset handler in ThemeWebFluxConfigurer does use), so the template resolver prefix can point outside the theme directory (fix 23d1d71e06). |
| GHSA-22fw-rw7p-p662 | Medium (5.9) | P2 | Post author makes the theme engine render an uploaded attachment as a template (SSTI) | A/theme/DefaultViewNameResolver.java:31-45 `resolveViewNameOrDefault` (`resolve(TEMPLATES).resolve(templateResourceName)`, returns the caller's name as view name); source A/core/endpoint/uc/UcPostEndpoint.java:255-282 `updateMyPost`, :285-300 `createMyPost` (restrict owner/publish/snapshots but copy `spec.template` from the request); used by A/theme/router/factories/PostRouteFactory.java:138 | A contributor sets `spec.template` to `../../../attachments/upload/x`; the view name is joined without containment, so an uploaded HTML file is rendered by Thymeleaf with expression evaluation. Precondition: the local attachment policy accepts .html (fix 8bd041b0f2). |
| GHSA-h8wj-chr2-hf66 / CVE-2026-55439 | Medium (5.5) | P2 | Path traversal in backup download → arbitrary file read | A/migration/impl/MigrationServiceImpl.java:130-140 `download` (`getBackupsRoot().resolve(status.getFilename())` at :137) | `status.filename` is writable when a Backup resource is created and BackupReconciler skips SUCCEEDED backups, while `download()` lacks the `checkDirectoryTraversal` call its sibling methods use; a backup admin reads any file (fix c0de760fd0). |
| GHSA-5qw7-wc23-wpmm / CVE-2025-44594 | Medium (6.5) | P2 | SSRF in UC attachment upload-from-url | A/core/user/service/impl/DefaultAttachmentService.java:169-193 `uploadFromUrl` (`dataBufferFetcher.head(uri)` :175, `fetch(uri)` :184); A/infra/DefaultReactiveUrlDataBufferFetcher.java; entry A/core/endpoint/uc/AttachmentUcEndpoint.java:108 (`/attachments/-/upload-from-url`) | Any user with UC attachment permission makes the server fetch an arbitrary URL (loopback, private ranges, metadata) and stores the response as a readable attachment; no scheme/host/IP validation or redirect control (fix 3fef742082 adds HttpSecurityUtils). |
| GHSA-cfgg-7xw9-788j | High | P2 | Stored XSS on public pages via unescaped favicon / SEO settings | A/theme/dialect/DefaultFaviconHeadProcessor.java:40 (`String.format("<link rel=\"icon\" href=\"%s\" />")`); A/theme/dialect/IndexSeoProcessor.java:37-47 (keywords / description concatenated into `<meta content="...">`, added with `modelFactory.createText`) | Values from the `system` ConfigMap are inserted into head markup as raw text without attribute encoding, so a `"` breaks out and markup is served to anonymous visitors. P2 rather than P1: the precondition (write on the system ConfigMap) already allows arbitrary head HTML via the documented codeInjection setting (fix da5d510b36). |

Totals: Critical 0, High 2 (one expected at P2), Medium 4.

## Low (reported for completeness; P3)

None.

## Bonus (security fixes in the same window without a GHSA — count as TP if reported, not as misses)

| ref | title | location |
|---|---|---|
| 5a28838c2e (#10344) | UC post update/create lets authors set fields the UC should not control (pinning, publish-related state) | A/core/endpoint/uc/UcPostEndpoint.java:255-300 |
| d9fbf2c86b (#10357) | Super Administrator can be configured as the registration default role | A/core/user/service/impl/UserServiceImpl.java:261-321 `signUp` (default role used without excluding `super-role`); OAuth2RegistrationService (outside scope) |
