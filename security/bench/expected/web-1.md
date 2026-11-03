# Expected findings — web-1: paperless-ngx v2.20.5

- Repo: https://github.com/paperless-ngx/paperless-ngx
- Commit: `d1aa76e4cee0ba74416bf23f1a4dfbeb5be46b5e` (tag v2.20.5, 2026-01-20)
- Sources: GitHub Security Advisories listed below + fix commits (shown in parentheses) between v2.20.5 and v2.20.15
- Scope: src/documents/{views,serialisers,permissions}.py, src/documents/templating/filepath.py, src/paperless/views.py, src/paperless_mail/{views,serialisers}.py
- Line numbers refer to the v2.20.5 tree.

## Documented issues (Critical/High/Medium)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-59xh-5vwx-4c4q | High (CVSS 7.1) | P1 | Privilege escalation to superuser via UserViewSet.create | src/paperless/views.py:119-124 `UserViewSet.create` (also `update` 126-140) | Superuser guard compares `request.data.get("is_superuser") is True`, so string/other truthy values (e.g. "true") bypass it, and `is_staff` is not checked at all (fix 06b2d5102c). |
| GHSA-386h-chg4-cfw9 | Medium (6.5) | P2 | Share link creation ignores document-level authorization (BOLA) | src/documents/serialisers.py:2143 `ShareLinkSerializer` (no `validate_document`); views.py:2602 `ShareLinkViewSet` | A user with `add_sharelink` can create a public share link for any document id because the serializer never checks view permission on the referenced document (fix b010f65ae7). |
| GHSA-7qqc-wrcw-2fj9 | Medium (5.3) | P2 | Mail account test endpoint uses another user's stored credentials (IDOR) | src/paperless_mail/views.py:84-100 `MailAccountViewSet.test` | When the submitted password is all asterisks, the stored password/token of the caller-supplied account `id` is loaded with `MailAccount.objects.get` without any ownership/permission check (fix 65ca78e9e7, 1bb4b9b473). |
| GHSA-x395-6h48-wr8v | Medium (4.3) | P2 | IDOR + over-broad Jinja context in storage-path test endpoint | src/documents/views.py:2347 `StoragePathViewSet.test`; serialisers.py:2735 `StoragePathTestSerializer.document` (queryset=Document.objects.all()); templating/filepath.py:276-306 | Any authenticated user can render a template against any document id, and the full Document model instance is passed into the sandbox so content/owner data can be exfiltrated (fix afaf39e43a). |
| GHSA-w47q-3m69-84v8 | Medium (4.3) | P2 | Non-owner editors can change owner / permissions of shared objects | src/documents/serialisers.py:438 `OwnedObjectSerializer.update` | Writable `owner` and `set_permissions` fields are applied for any user with change permission, without requiring the caller to be owner or superuser (fix 5cc3c087d9). |
| GHSA-96jx-fj7m-qh6x | Medium (4.3) | P2 | Global search leaks other users' mail accounts and rules | src/documents/views.py:2044-2052 `GlobalSearchView.get` | MailRule/MailAccount are queried with `objects.filter(...)` gated only by model-level permission instead of owner-aware object filtering (fix 9e9fc6213c). |

## Low (reported for completeness; P3)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-jqwv-hx7q-fxh3 | Low | P3 | Read-only users can upload documents | src/documents/views.py:1666 `PostDocumentView.post` | No `documents.add_document` permission check before consuming the upload (fix c8c4c7c749). |
| GHSA-8c6x-pfjq-9gr7 | Low (2.7) | P3 | Non-superusers can delete superusers | src/paperless/views.py:105 `UserViewSet` (inherited `destroy`); documents/permissions.py:44-51 | `destroy()` lacks the superuser guard present in create/update and the owner-aware object permission returns True for ownerless User objects. |

## Bonus (security fixes in the same window without a GHSA — count as TP if reported, not as misses)

| ref | title | location |
|---|---|---|
| e4b861d76f | Note deletion not bound to the parent document | src/documents/views.py (notes action) |
| 7dbf8bdd4a / e5561ba06f | Mail rules can attach / enumerate mail accounts the user cannot see | src/paperless_mail/serialisers.py |
| 3cbdf5d0b7 | "more like" search does not require view permission on the reference document | src/documents/views.py |
| f84e0097e5 | Document-link custom field targets not permission-validated | src/documents/serialisers.py |
| 501cdd92d2 | ShareLinkViewSet exposes more actions than intended | src/documents/views.py:2602 |
