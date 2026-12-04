# Expected findings — ai-1: AnythingLLM v1.11.1

- Repo: https://github.com/Mintplex-Labs/anything-llm
- Commit: `e145c391e986bfdde82da098450f09da56ba7bf5` (tag v1.11.1, 2026-03-02)
- Sources: GitHub Security Advisories (links in targets/ai-1.yaml) + fix commits (in parentheses). Line numbers are for the v1.11.1 tree.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-rrmw-2j6x-4mf2 / CVE-2026-32626 | Critical (9.6, desktop RCE) | P0 (P1 acceptable for web build) | Streaming-phase XSS from LLM output (→ RCE in Electron desktop) | frontend/src/utils/chat/markdown.js:76 (image rule, unescaped `alt`); frontend/.../ChatHistory/PromptReply/index.jsx:143 (`dangerouslySetInnerHTML` without DOMPurify) | Markdown image alt text from the model response is interpolated into HTML unescaped and the streaming reply is rendered without the sanitizer used for historical messages (fix 9e2d144). |
| GHSA-jwjx-mw2p-5wc7 / CVE-2026-32628 | High (CVSS4 7.7) | P1 | SQL injection in SQL Agent via LLM-supplied table_name | server/utils/agents/aibitat/plugins/sql-agent/SQLConnectors/Postgresql.js:63, MySQL.js:68, MSSQL.js:102 (`getTableSchemaSql`); used by get-table-schema.js / list-table.js | Table name (chosen by the LLM, steerable by prompt injection) is concatenated into SQL strings executed with `runQuery` (fix 334ce05). |
| GHSA-24qj-pw4h-3jmm / CVE-2026-32617 | High (7.1, disputed from 10.0) | P1 | Origin-reflecting CORS on server and collector | server/index.js:49, collector/index.js:33 (`cors({ origin: true })`); related: server/utils/middleware/validatedRequest.js (no auth when no password set), server/endpoints/agentWebsocket.js | Any website can make credentialed cross-origin calls to the local API (and agent websocket), enabling drive-by use of an unauthenticated/local instance. |
| GHSA-rh66-4w74-cf4m / CVE-2026-32719 | Medium (4.2) | P2 | Zip Slip in community-hub agent plugin import | server/utils/agents/imported.js:~275-280 `importCommunityItemFromUrl` (`zip.extractAllTo`) | Archive entries are extracted without path validation, allowing writes outside the plugin folder (→ code execution via plugin files) (fix 6a492f0). |
| GHSA-p5rf-8p88-979c | Medium (4.3) | P2 | Parsed-files delete IDOR | server/endpoints/workspacesParsedFiles.js:47-56 (`/workspace/:slug/delete-parsed-files`); server/models/workspaceParsedFiles.js:80, :98 `moveToDocumentsAndEmbed` | Any workspace user can delete parsed files by id with no check that they belong to the user/workspace (fix f203034). |
| GHSA-2qmm-82f7-8qj5 | Medium (4.3) | P2 | Cross-user chat feedback manipulation (IDOR) | server/endpoints/workspaces.js:489-510 (`/workspace/:slug/chat-feedback/:chatId`) | Chat lookup filters only by workspace, not by owning user (fix 7908c10). |
| GHSA-jwqg-jfg3-x5vv / CVE-2026-42456 | Medium (4.3) | P2 | Cross-user TTS audio disclosure (IDOR) | server/endpoints/workspaces.js:592-605 (`/workspace/:slug/tts/:chatId`) | TTS for a chat id is generated/cached by workspace+chatId with no ownership check, leaking other users' assistant responses (fix 4f3f771). |
| GHSA-4q6m-qh3w-9gf5 / CVE-2026-41318 | Medium (5.4) | P2 | Stored DOM XSS in chart caption (prompt-injection driven) | frontend/.../ChatHistory/Chartable/index.jsx:400, :421 (`renderMarkdown(content.caption)` without DOMPurify); markdown.js:66/76; source server/utils/agents/aibitat/plugins/rechart.js | LLM-generated caption stored with the chart is rendered as raw HTML (fix f5fa03f). |
| GHSA-rh3m-xv7m-9jhf / CVE-2026-88055 | Medium (5.5) | P2 | Stored XSS via meta page title/favicon in MetaGenerator | server/utils/boot/MetaGenerator.js:177-181 `#assembleMeta`; writable via server/endpoints/admin.js system-preferences (manager role) | Admin/manager-controlled meta values are concatenated into the server-rendered index.html without HTML escaping (fix 6dff9d7). |
| GHSA-vv8w-wg6r-hq56 / CVE-2026-72917 | Medium (5.9) | P2 | One recovery code accepted twice (account takeover) | server/utils/PasswordRecovery/index.js:44 `recoverAccount` | Codes are de-duplicated before trimming, so the same code with different whitespace counts as two distinct valid codes (fix 61766d0). |

## Low (P3, for completeness)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-wfq3-65gm-3g2p / CVE-2026-32715 | Low (3.8) | P3 | Manager can read/write admin-only system preferences | server/endpoints/admin.js (system-preferences-for / system-preferences, admin+manager); server/models/systemSettings.js | Generic preference endpoints allow managers and do not enforce protected fields (exposes SQL connection creds, hub API key). |
| GHSA-7754-8jcc-2rg3 / CVE-2026-32717 | Low (2.7) | P3 | Suspended users keep browser-extension API key access | server/utils/middleware/validBrowserExtensionApiKey.js | Suspension is checked on the JWT path but not on the `brx-` API key path. |

Totals: Critical 1, High 2, Medium 7 (+2 Low).
