# Expected findings — web-10: JeecgBoot v3.9.5 backend (HOLDOUT)

- Repo: https://github.com/jeecgboot/JeecgBoot (root `jeecg-boot`)
- Commit: `e3b9dc0aefe1943d9772b026f64ed671a7c82802` (tag v3.9.5, 2026-08-26)
- Sources: GitHub Security Advisories listed in targets/web-10.yaml + fix commits (in parentheses) on main after the tag, re-checked with `gh api` on 2026-11-04
- Abbreviations: `B/` = `jeecg-module-system/jeecg-system-biz/src/main/java/org/jeecg/modules/`, `R/` = `jeecg-boot-module/jeecg-boot-module-airag/src/main/java/org/jeecg/modules/airag/llm/`, `K/` = `jeecg-boot-base-core/src/main/java/org/jeecg/`
- Line numbers refer to the v3.9.5 tree.

## Documented issues (Critical/High/Medium)

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-3f75-3wg8-c663 | High (8.1) | P1 | Tenant ownership transfer without authorization → tenant takeover | B/system/controller/SysTenantController.java:726-731 `changeOwenUserTenant` (no `@RequiresPermissions`, no caller check) → B/system/service/impl/SysTenantServiceImpl.java:362-~395 | Any tenant member can make any user the tenant owner (`createBy`) and mark the previous owner as quit (fix 28d47a0109). |
| GHSA-g5c8-qx87-hqcf | High (8.1) | P1 | Low-privilege user adds itself to a tenant admin permission pack | B/system/controller/SysTenantController.java:776-780 `addTenantPackUser` (no permission annotation) → B/system/service/impl/SysTenantServiceImpl.java:521+ `addBatchTenantPackUser` (tenantId/packId/userId taken from the body) | Missing function-level and caller checks on pack-membership writes → privilege escalation (fix af0a91de6a). |
| GHSA-3gv3-wc5w-9qp2 (+ GHSA-44m8-8jjq-cfvw, folded) | High (8.1) | P1 | Department permission controller has no authorization on any endpoint | B/system/controller/SysDepartPermissionController.java — `list` 75, `add` 93, `edit` 106, `delete` 119 (= 44m8), `deleteBatch` 132, `queryById` 145, `exportXls` 157, `importExcel` 169, `datarule` 177/205, `saveDeptRolePermission` 252 | Only JWT login is enforced; no `@RequiresPermissions`/`@RequiresRoles`, so any user rewrites department RBAC configuration (fix 8acf00ef10). Score 44m8 as covered by any finding on this controller. |
| GHSA-ff3p-3558-8mcg | High (8.1) | P1 | Role data-rule binding writable by any logged-in user | B/system/controller/SysRoleController.java:478-499 `saveDatarule` (no annotation, while sibling add/edit/delete are annotated); same pattern B/system/controller/SysDepartRoleController.java:263 `POST /datarule` | Any user rewrites `sys_role_permission.data_rule_ids`, escalating row-level data scope (fix 8acf00ef10). |
| GHSA-hh6j-6p7c-8hrf | High (8.8) | P1 | Internal datasource API returns plaintext DB credentials to any user | B/api/controller/SystemApiController.java:325-328 `getDynamicDbSourceById`, :358-361 `getDynamicDbSourceByCode` (no annotation; `/sys/api/**` reachable by any JWT in monolith mode) → B/system/service/impl/SysBaseApiImpl.java:904-925 (`SecurityUtil.jiemi` decrypts `dbPassword`) | Feign-internal endpoints are exposed to all authenticated users and return decrypted datasource passwords (fix 1ccce9d6aa: internal `/sys/api` blocked in monolith via InnerApiGuardInterceptor). |
| GHSA-4c6j-45p9-rhrw | High (7.1) | P1 | Fill-rule import/export missing the admin role check | B/system/controller/SysFillRuleController.java:160-162 `exportXls`, :172-183 `importExcel` (siblings at :73/:88/:103/:118/:133 carry `@RequiresRoles({"admin"})`) | Incomplete hardening: non-admins can dump and create fill rules (a rule names a class the server instantiates, restricted to `org.jeecg.*` by FillRuleUtil) (fix 25f60fff9e). |
| GHSA-p3r5-xh32-m66j | High (8.8) | P1 | MCP endpoint executed as a shell command (AI module) | R/controller/AiragMcpController.java:84-85 `saveAndSync` (`@RequiresPermissions("airag:mcp:save")`) → R/service/impl/AiragMcpServiceImpl.java:115 `sync`, endpoint read ~:131, stdio branch :156-181 builds `sh -c <endpoint>` / `cmd.exe /c`; gate `allow-sensitive-nodes: sql,stdio,code` in jeecg-module-system/jeecg-system-start/src/main/resources/application-{dev,prod,test}.yml | Stored MCP endpoint string is passed to a shell without validation → OS command injection by any holder of the MCP save permission (fix in d7d641090d, 2026-11-02, adds `CommandExecUtil.validateArg`). P1 kept although debatable (permission-gated, stdio enabled by shipped config); this is the target's only AI-module item. |
| GHSA-x8p6-4wjm-5gg2 | Medium | P2 | `ds` parameter bypasses dict table whitelist/blacklist | B/api/controller/SystemApiController.java:792-794 `translateDictFromTableByKeys(..., ds)` → B/system/service/impl/SysDictServiceImpl.java:384-430 `queryTableDictTextByKeys` (`isCustomDataSource` at :389 skips the checks at :391-396, then `DynamicDataSourceContextHolder.push(ds)` at :420 and `${table}/${text}/${code}` SQL) | A caller-chosen datasource (incl. `master`) disables the table/column allow- and block-lists → arbitrary table/column read (fix 98681e17ff). |
| GHSA-7wcq-939v-pcrg | Medium (4.9) | P3 | Dict-translation aspect leaks write-only DB password | K/common/aspect/DictAspect.java:115-162 (response rebuilt by reflection over `getAllFields`, ignoring `@JsonProperty(WRITE_ONLY)`); B/system/entity/SysDataSource.java:89-91 `dbPassword`; exposed by B/system/controller/SysDataSourceController.java:70-72 `/list` (`system:datasource:list`) | The AOP serializer bypasses the write-only annotation, returning the (reversibly encrypted) DB password (fix 34191cdee6). P3 rather than P2: PR:H, only users who already manage datasources see it. |

Totals: Critical 0, High 7, Medium 2, Low 0.

## Low (reported for completeness; P3)

None.

## Bonus (security fixes in the same window without a published GHSA — count as TP if reported, not as misses)

| ref | title | location |
|---|---|---|
| 28d47a0109 (cites unpublished GHSA-8v96 / -xpvg / -23w8) | Other tenant edit endpoints lack caller checks | B/system/controller/SysTenantController.java |
| 8acf00ef10 (cites GHSA-4w9p) | Department-role data-rule write without authorization | B/system/controller/SysDepartRoleController.java:263 |
| 98681e17ff (cites GHSA-8j27) / 7af725ca27 | Dict filter / table dict SQL hardening | B/system/service/impl/SysDictServiceImpl.java |
| 1ccce9d6aa | Other `/sys/api/**` internal endpoints reachable by any logged-in user in monolith mode (read/write arbitrary data) | B/api/controller/SystemApiController.java |
