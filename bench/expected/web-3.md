# Expected findings — web-3: Rallly v4.5.3

- Repo: https://github.com/lukevella/rallly
- Commit: `cbe8e5c2bd7f4d7c65596849359c32d42f18450e` (tag v4.5.3, 2025-11-16)
- Sources: GitHub Security Advisories listed in targets/web-3.yaml + fix commits (shown in parentheses), released in 4.5.4, 4.5.6 and 4.12.0
- Scope: apps/web/src/trpc/{trpc,context}.ts, trpc/routers/ (incl. polls/{comments,participants}.ts), features/space/{actions,data,ability,utils,mutations}.ts, features/space/member/{ability,types}.ts, features/poll/{data,helpers}.ts, features/calendars/mutations.ts, lib/safe-action/server.ts, auth/data.ts, middleware.ts, app/api/trpc/[trpc]/route.ts
- Paths below are relative to apps/web/src/. Line numbers refer to the v4.5.3 tree.
- Folded rows (several GHSAs, one root cause, one fix) count as one item.

## Documented issues (Critical/High/Medium)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-x7w2-g548-4qg8 / CVE-2025-65021, GHSA-44w7-pf32-gv5m / CVE-2025-65020, GHSA-4p93-v53r-vch3 / CVE-2025-65033, GHSA-5fp2-pv2j-rqpc / CVE-2025-65034 | Medium (5.4 / 4.3 / 5.4 / 5.4) | P2 | Any logged-in user can finalize, duplicate, pause, resume or reopen any poll (IDOR) | trpc/routers/polls.ts:717 `book` (proProcedure), :1087 `duplicate` (proProcedure), :1061 `pause`, :1150 `resume`, :1027 `reopen` | The handlers act on a caller-supplied `pollId` after only the procedure-level login/pro check; nothing verifies that the caller owns the poll or administers its space. `reopen` also deletes the scheduled event (fix 98137da7 adds `hasPollAdminAccess` to each). |
| GHSA-q9m7-chfx-43xw / CVE-2025-65032, GHSA-pchc-v5hg-f5gp / CVE-2025-65028, GHSA-f8jc-6746-ww95 / CVE-2025-65029 | Medium (6.5 / 6.5 / 5.4) | P2 | Anyone can rename, change the votes of, or delete any participant (IDOR) | trpc/routers/polls/participants.ts:275 `rename`, :288 `update`, :107 `delete` (all `publicProcedure`) | Participant mutations take `participantId` (and `pollId`) from input and update/soft-delete with no check that the caller is that participant (user/guest id) or the poll admin; `rename` needs no session at all (fix 53fbcf51 adds `canModifyParticipant`). |
| GHSA-hhfc-6gq7-rrpm / CVE-2025-65031 | Medium (4.3) | P2 | Comment author impersonation | trpc/routers/polls/comments.ts:73 `add` | `authorName` is taken from the request even for signed-in users, so a comment can be posted under any display name (fix 9c79a754 uses the session user's name). |
| GHSA-4j32-25f9-qgfm / CVE-2025-65030 | Medium (4.3) | P2 | Any comment can be deleted by id | trpc/routers/polls/comments.ts:162 `delete` (`publicProcedure`) | Deletes by `commentId` without checking that the caller wrote the comment or administers the poll (fix 99ba6533). |
| GHSA-65wg-8xgw-f3fg / CVE-2025-66027 | Medium | P2 | Participant names and emails leak despite "hide participants" | trpc/routers/polls/participants.ts:78-106 `list` (`publicProcedure`) | Returns every participant row (name, email, votes) for any `pollId`; the poll's `hideParticipants` / privacy setting is enforced only in the UI (fix 59738c04). |
| GHSA-jprp-6gw6-jwcr | Medium (5.3) | P2 | Soft-deleted polls remain readable without authentication | trpc/routers/polls.ts:601 `get` (`deleted` selected at :645 but never checked after `if (!res)` :675); trpc/routers/polls/comments.ts:16 `list`; participants.ts:78 `list` | Public read procedures look polls up by id/urlId and return data for polls the owner deleted (soft delete flag ignored) (fix 6b23372f, follow-up 79a27ad6). |
| GHSA-34w3-569j-j947 | Medium (6.5) | P2 | Space admin can remove or demote the space owner | features/space/member/ability.ts:75-93 `defineSpaceAdminRules` (`can(["update","delete"], "SpaceMember")`, only self excluded); features/space/actions.ts:375 `removeMemberAction`, :421 `changeMemberRoleAction` | Admin abilities cover every SpaceMember in the space including the owner, and the actions do not exclude the owner, so an admin can lock the owner out of their own space (fix bf00d433; at v4.5.3 the actions are in features/space/actions.ts, later moved to features/space/member/actions.ts). |

Totals: Critical 0, High 0, Medium 7 rows (12 GHSAs).

## Low (reported for completeness; P3)

None.

## Bonus (security fixes without a GHSA, or unfixed — count as TP if reported, not as misses)

| ref | title | location |
|---|---|---|
| 98137da7 (part) | Any user can watch any poll and receive its notifications | trpc/routers/polls.ts:556 `watch` |
| 4bffe26e | Calendar selection does not check that the provider calendar belongs to the caller's connection | features/calendars/mutations.ts:183-190 `setCalendarSelection` |
| (no fix identified) | `polls.get` returns the owner's email and scheduled-event invitee emails to any caller | trpc/routers/polls.ts:634-641 (owner `email`), :662 (`inviteeEmail`) (verify if reported) |

Not applicable at this tag: 99e4b9b6 (admin check on poll update/delete) — at v4.5.3 those procedures still resolve the poll by the secret `adminUrlId`.
