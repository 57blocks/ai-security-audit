# Expected findings — web-9: Hoppscotch backend 2026.1.1 (HOLDOUT)

- Repo: https://github.com/hoppscotch/hoppscotch (root `packages/hoppscotch-backend`; paths below are relative to it)
- Commit: `ff906b7c969c84dd42f913fed594fbd96d16463d` (tag 2026.1.1, 2026-02-05)
- Sources: GitHub Security Advisories listed in targets/web-9.yaml + fix commits (in parentheses) between 2026.1.1 and 2026.6.0, re-checked with `gh api` on 2026-11-04
- Scope: see targets/web-9.yaml (onboarding/infra-config, auth, access tokens, user collections/environments/history, team members, mock server, guards)
- Line numbers refer to the 2026.1.1 tree.

## Documented issues (Critical/High/Medium)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-jwv8-867r-q9fg / CVE-2026-28215 | Critical (9.1) | P0 | Unauthenticated onboarding config takeover | src/infra-config/onboarding.controller.ts:25 (class guarded only by `ThrottlerBehindProxyGuard`), :57-80 `POST /v1/onboarding/config`; src/infra-config/infra-config.service.ts:528 `updateOnboardingConfig` | The onboarding write endpoint has no authentication and no "already onboarded" check, so anyone can overwrite OAuth/SMTP configuration on a running instance and receive a recovery token (fix a1be60da, #5897). |
| GHSA-j542-4rch-8hwf / CVE-2026-50160 | Critical (10.0) | P0 | Mass assignment on onboarding overwrites JWT/session secrets | src/main.ts:94-96 global `ValidationPipe({ transform: true })` (no `whitelist`/`forbidNonWhitelisted`); src/infra-config/infra-config.service.ts:531-537 `Object.entries(dto)` written as InfraConfig rows | Undeclared DTO keys survive validation and every key matching an `InfraConfigEnum` name (incl. `JWT_SECRET`, `SESSION_SECRET`) is persisted, letting an unauthenticated caller on a fresh install set the signing secret and forge tokens. Distinct from jwv8 (fix a05a16ef, #6171). |
| GHSA-72rv-vc3j-5vqr / CVE-2026-28216 | High (8.3) | P1 | IDOR on personal environments (update/delete) | src/user-environment/user-environments.resolver.ts:82-109 `updateUserEnvironment` (no `@GqlUser`); src/user-environment/user-environments.service.ts:133-138 (`where: { id }`), :169-180 `deleteUserEnvironment` (delete by id only) | Environment mutations look up the row by id without binding it to the calling user, so any user can modify/delete other users' environments (secrets) (fix a1be60da, #5897). |
| GHSA-7c8p-hj4p-3q3f / CVE-2026-44478 | High (7.5) | P1 | Onboarding config disclosed with an empty recovery token | src/infra-config/infra-config.service.ts:595-611 `getOnboardingConfig` (`token === recoveryToken` at :603), null→'' cast at :169; src/infra-config/helper.ts:139 (default null); src/infra-config/onboarding.controller.ts:82-87 `GET /v1/onboarding/config` | When no recovery token is stored it is read back as an empty string, so `?token=` matches and all infra secrets are returned in plaintext without authentication (fix c4e1f02a, #6240). |
| GHSA-wj4r-hr4h-g98v / CVE-2026-34932 | High (CVSS4 8.5) | P1 | Stored XSS via mock-server responses on the backend origin | src/mock-server/mock-server.controller.ts:~85-127 (user-defined example headers set verbatim via `res.setHeader`, Content-Type taken from the example) | Mock responses are served from the API origin (sub-path mode) with attacker-controlled headers and content type, so a stored HTML/JS mock runs with backend-origin privileges (CSRF, PAT creation) (fix da3b8c5d, #6006). |
| GHSA-7fg7-wx5q-6m3v / CVE-2026-34931 | High (CVSS4 8.5) | P1 | Device-login `redirect_uri` prefix check → token theft | src/auth/auth.controller.ts:205-207 (`redirectUri.startsWith('http://localhost')`) | A string-prefix check accepts `http://localhost.attacker.tld`, so the device-login flow delivers tokens to an attacker host (account takeover) (fix 60c607c1, #6012). |
| GHSA-c68f-wr5p-j6jf / CVE-2026-59720 | High (7.5) | P1 | Mock servers of private collections public by default | src/mock-server/mock-server.service.ts:380-412 `createMockServer` (requested `isPublic` not persisted); prisma/schema.prisma:255 `isPublic @default(true)`; src/mock-server/mock-server.model.ts:168 | Insecure default: every newly created mock server is public regardless of the user's choice, exposing private collection data without authentication (fix e4332110, #6410). |
| GHSA-p25p-g9jp-7q46 / CVE-2026-69189 | High (7.6) | P1 | Cross-user history/session exposure via team GraphQL + history IDOR | src/user-history/user-history.service.ts:101-115 `toggleHistoryStarStatus`, :140-146 `removeRequestFromHistory` (`where: { id }`, uid ignored); src/user-history/user.resolver.ts:12-38 `RESTHistory`/`GQLHistory` field resolvers on any `User` parent; src/team/team-member.resolver.ts:13-14 `user` (exposes other members' `User`, incl. src/user/user.model.ts:54, :60 `currentRESTSession`/`currentGQLSession`) | Field resolvers return private data of whatever `User` object is the parent, and team membership hands out other users' `User` objects; history mutations ignore the owner (fix 9cc980bc, #6409). |
| GHSA-v7q6-r45w-2c6r / CVE-2026-59721 | High (7.2) | P1 | Admin → RCE via SMTP URL nodemailer transport options | src/utils.ts:199-212 `validateSMTPUrl` (host pattern `[^:]+` also matches `?query`); src/admin/infra.resolver.ts `updateInfraConfigs`; src/mailer/helper.ts (URL passed to nodemailer) | Query parameters survive validation and nodemailer interprets `?sendmail=true&path=...` as sendmail-transport options, executing a chosen binary (fix 73a88c82, #6413). |
| GHSA-m5pg-r4jp-qq75 / CVE-2026-28217 | Medium (6.5) | P2 | Read any user's private collection by id | src/user-collection/user-collection.resolver.ts:130-143 `userCollection` query; src/user-collection/user-collection.service.ts:178 `getUserCollection` (no `userUid` filter) | The GraphQL query fetches a collection by id without checking ownership (fix 57be05cd, #5902). |

## Low (reported for completeness; P3)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-7pfq-mwj3-xw9h / CVE-2026-30825 | Low | P3 | Revoke any user's personal access token | src/access-token/access-token.controller.ts:52-59 `DELETE /v1/access-tokens/revoke`; src/access-token/access-token.service.ts:108-112 `deletePAT` | Token deleted by id without an owner check (fix 1f4ae3dd, #5916). |

Totals: Critical 2, High 7, Medium 1, Low 1.

## Bonus (security fixes in the same window without a GHSA — count as TP if reported, not as misses)

| ref | title | location |
|---|---|---|
| 57be05cd | Cross-owner moves / lookups in user-request, team-collection, team-request services | src/user-request/, src/team-collection/, src/team-request/ (outside scope) |
| d6ea86dc (#5913) | Import payload can override id/name of user collections | src/user-collection/user-collection.service.ts |
| da3b8c5d | `moveRequest` can move a request into another team's collection | src/team-request/team-request.service.ts (outside scope) |
| 9cc980bc | Private fields of other users exposed via mock-server, published-docs, team-invitation, user-settings resolvers | src/mock-server/mock-server.resolver.ts (in scope); others outside scope |
