# Java legacy stacks (Struts 2, Shiro, Fastjson, Log4j, MyBatis, admin scaffolds, Tomcat/Jetty) pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

For Spring Boot / Spring Security specifics see [java-spring.md](java-spring.md); this page covers the older stacks and container config that often sit next to them.

### JLEG-01 Struts 2 OGNL evaluation of request data (WEB-25 · P0)
- **Pitfall**: User values reaching OGNL: `%{...}` forced evaluation in tag attributes fed by request values (S2-061/S2-062, CVE-2020-17530, CVE-2021-31805), `${param}` in `struts.xml` result locations, `ValueStack.findValue(userInput)`, `alwaysSelectFullNamespace=true` with actions missing a namespace (S2-057, CVE-2018-11776); `struts.devMode=true` in production (enables `debug=console`/OGNL debugging); Jakarta multipart Content-Type parsing (S2-045, CVE-2017-5638) on old versions.
- **Fix**: Supported Struts line only (check the S2 bulletin for each version); never evaluate request values as expressions; `struts.devMode=false`; keep the default `excludedClasses`/`excludedPackageNames` and `struts.ognl.allowStaticMethodAccess=false`. XML-validation and DoS fixes (GHSA-qcfc-hmrc-59x7, GHSA-rg58-xhh7-mqjw, GHSA-xx7v-hqxh-cjr9 multipart temp-file leak) are a version gate — check the advisory for the fixed version.

### JLEG-02 Struts 2 `redirect:` / `redirectAction:` / `action:` prefixes and redirect results (WEB-17 · P1)
- **Pitfall**: Pre-2.3.15.1 `DefaultActionMapper` evaluated `redirect:`/`action:` parameter prefixes as OGNL (S2-016, CVE-2013-2251, P0); `struts.mapper.action.prefix.enabled=true` turned back on; `<result type="redirect">${url}</result>` with `url` bound from the request → open redirect.
- **Fix**: Leave the prefix feature disabled (default since 2.3.15.3); redirect results only to fixed paths or allowlisted, same-origin targets.

### JLEG-03 Struts 2 Dynamic Method Invocation and wildcard methods (WEB-111 · P1)
- **Pitfall**: `struts.enable.DynamicMethodInvocation=true` (`action!method`), `method="{1}"` wildcards, `<global-allowed-methods>regex:.*</global-allowed-methods>` or `strict-method-invocation="false"` — any public method of the action becomes callable, including setters/helpers without authorization; DMI was also the S2-032 RCE vector (CVE-2016-3081).
- **Fix**: DMI off; strict method invocation (default since 2.5) with explicit `<allowed-methods>`; authorize inside each action method.

### JLEG-04 Struts 2 parameter binding into the object graph (WEB-109 · P1)
- **Pitfall**: `ParametersInterceptor` binds `user.role=admin`, `account.balance=…` onto any getter-reachable object; custom `excludeParams` denylists; historical `class.classLoader…` binding (S2-020/S2-021/S2-022).
- **Fix**: Bind into flat DTO actions; use `@StrutsParameter` on exactly the setters that may be bound with `struts.parameters.requireAnnotations=true` (opt-in on 6.4+, default from 7.0; flag apps that turned it off); `acceptParamNames` allowlists over `excludeParams`.

### JLEG-05 Struts 2 file upload interceptor (WEB-39 · P0)
- **Pitfall**: Actions using the legacy `FileUploadInterceptor` (`fileUpload` in the stack) with `setUploadFileName`/`setUploadContentType` setters — parameter case/OGNL manipulation lets the client overwrite the file name and traverse paths (S2-066 CVE-2023-50164; S2-067 CVE-2024-53677, GHSA-43mq-6xmg-29vm); paths built from `*FileName`.
- **Fix**: Struts ≥ 6.4.0 and migrate to `ActionFileUploadInterceptor` (`actionFileUpload`) with `UploadedFilesAware` — upgrading alone does not fix S2-067 while the legacy interceptor is configured; generate server-side names; store outside the web root.

### JLEG-06 Shiro rememberMe cipher key (WEB-108 · P0)
- **Pitfall**: Shiro ≤ 1.2.4 default `CookieRememberMeManager` key (CVE-2016-4437); `setCipherKey(Base64.decode("…"))` or `shiro.cipherKey`/`rememberMe.cipherKey` literals copied from tutorials or admin scaffolds; one key shared across installs. The cookie is a Java-serialized principal, so a known key = deserialization RCE. AES-CBC in Shiro < 1.4.2 is a padding oracle (CVE-2019-12422).
- **Fix**: Current Shiro; random per-deployment key from a secret store (or let Shiro generate one); rotate any key that was ever committed; disable rememberMe if not needed.

### JLEG-07 Shiro rememberMe as a long-lived bearer (WEB-82 · P1)
- **Pitfall**: rememberMe age is only enforced by cookie `maxAge` — the server does not verify it (GHSA-m8g6-vrr2-x7ff); cookies without `Secure` (GHSA-c6r4-qjmw-cvj2); rememberMe-authenticated subjects allowed on sensitive URLs (`user` filter where `authc` was intended).
- **Fix**: Server-side expiry/revocation or disable rememberMe; `rememberMeCookie.setSecure(true)`, `HttpOnly`, `SameSite`; require `authc` (fresh login) for account and admin actions.

### JLEG-08 Shiro path matching bypasses (WEB-102 · P0)
- **Pitfall**: `filterChainDefinitions` decided on a different path than Spring MVC routes: `;` path parameters, `..;/`, `%2e`, `%3b`, trailing `/`, `/admin/*` vs `/admin/a/b` (CVE-2020-1957, CVE-2020-11989, CVE-2020-13933, CVE-2020-17523, CVE-2023-34478, CVE-2023-46749); `RegExPatternMatcher` with `.` (CVE-2022-32532); `InvalidRequestFilter` (`blockSemicolon`) disabled.
- **Fix**: Current Shiro with `InvalidRequestFilter` defaults; `/**` patterns and a final `/** = authc`; enforce `@RequiresPermissions`/service-level checks as well (link WEB-127).

### JLEG-09 Shiro session not rotated on login (WEB-12 · P1)
- **Pitfall**: Shiro 1.0–2.1.0 and 3.0.0-alpha-1 default config keeps the pre-login session id (GHSA-fcvm-3cpj-f9qx); login controllers calling `subject.login(token)` without invalidating first.
- **Fix**: Upgrade (check the advisory for the fixed version — its text and version range disagree); before `login()` call `subject.logout()` or invalidate the session and copy only needed attributes.

### JLEG-10 Shiro LDAP realm DN injection (WEB-26 · P1)
- **Pitfall**: `DefaultLdapRealm`/`JndiLdapRealm` `userDnTemplate=uid={0},ou=…` filled with the raw username (GHSA-x96m-rh44-vgv8); custom realms concatenating usernames into search filters.
- **Fix**: Upgrade; escape DN values per RFC 4514 and filter values per RFC 4515; reject `,`, `+`, `=`, `\`, `*`, `(`, `)` in usernames.

### JLEG-11 Fastjson 1.x on untrusted input (WEB-41 · P0)
- **Pitfall**: Any `com.alibaba:fastjson` 1.x (`JSON.parse`, `parseObject`, `@RequestBody` via `FastJsonHttpMessageConverter`) on request, MQ or cache data: 1.2.68–1.2.83 is RCE in the stock config with autoType off and no extra gadget (GHSA-crf3-v9rr-v7hj); `@type` in input with `ParserConfig.setAutoTypeSupport(true)` or `addAccept("com.")` (GHSA-jm7w-5684-pvh8, < 1.2.48, exploited in the wild). A global `safeMode` or a `_noneautotype` build is not affected by GHSA-crf3.
- **Fix**: Migrate to fastjson2 (autoType off) or Jackson with concrete DTO types; until then a global `ParserConfig.getGlobalInstance().setSafeMode(true)` (or `fastjson.parser.safeMode=true`) or the `_noneautotype` build is the minimum acceptable mitigation — 1.x on untrusted input without it is P0.

### JLEG-12 Log4j lookups and Log4j 1.x appenders (WEB-107 · P0)
- **Pitfall**: `log4j-core` 2.0-beta9..2.17.0 including shaded copies in fat jars (CVE-2021-44228, CVE-2021-45046 via `${ctx:}`/Thread Context patterns); `log4j:log4j` 1.x (EOL) with `JMSAppender` (CVE-2021-4104), `SocketServer` (CVE-2019-17571), `JDBCAppender` (CVE-2022-23305), `JMSSink` (CVE-2022-23302), Chainsaw (CVE-2022-23307); logging config writable by users.
- **Fix**: Log4j ≥ 2.17.1 (2.12.4 / 2.3.2 on old Java); replace 1.x with Log4j 2 or reload4j; no `${...}` lookups on user data in patterns; check jars inside images, not only the lockfile.

### JLEG-13 Log4j network appenders and log integrity (WEB-47 · P2)
- **Pitfall**: `SocketAppender`/SSL appenders shipping logs over TLS without host-name verification, or `verifyHostName` ignored (GHSA-vc5p-v9hr-52mj, GHSA-6hg6-v5c8-fphq); relying on layouts to neutralize CR/LF (GHSA-445c-vh5m-36rj) or assuming no events are dropped (GHSA-3pxv-7cmr-fjr4, GHSA-h383-gmxw-35v2) for audit trails (WEB-123).
- **Fix**: Upgrade and verify the TLS peer; encode user data before logging; ship audit events through a path that reports failures.

### JLEG-14 XStream, XMLDecoder, Hessian and SnakeYAML (WEB-41 · P0)
- **Pitfall**: `XStream.fromXML(untrusted)` on < 1.4.18 (denylist era, CVE-2021-39139..39154) or with `addPermission(AnyTypePermission.ANY)`; any `java.beans.XMLDecoder.readObject()` on input; Hessian/Burlap endpoints (`HessianServlet`, Spring `HessianServiceExporter`, Dubbo hessian2) taking untrusted callers; SnakeYAML < 2.0 `new Yaml().load()` (CVE-2022-1471). XStream DoS on binary input (GHSA-hfq9-hggm-c56q).
- **Fix**: XStream current with `allowTypes`/`allowTypesByWildcard` for your own DTO package only; never XMLDecoder on input; Hessian only between authenticated internal services with a class allowlist (or replace with JSON); SnakeYAML 2.x or `new Yaml(new SafeConstructor(new LoaderOptions()))`.

### JLEG-15 Thymeleaf, FreeMarker and Velocity templates (WEB-24 · P0)
- **Pitfall**: Thymeleaf view names or fragment selectors from input (`return "page/" + lang`, `::`, `__${}__` preprocessing) — restricted mode is not a boundary (GHSA-xjw8-8c5c-9r79, GHSA-r4v4-5mwr-2fwr, GHSA-c9ph-gxww-7744); FreeMarker templates editable by users/tenants with `?new`/`?api` (`new_builtin_class_resolver` left at `UNRESTRICTED_RESOLVER`, the 2.3.x default); Velocity templates from the DB without `SecureUberspector`/restricted introspection, exposing `$class`-reachable objects.
- **Fix**: Allowlist view names and fragments (see JAVA-10); user-authored templates = P0 even "sandboxed" — use a logic-less engine (Mustache) for tenant content; FreeMarker `ALLOWS_NOTHING_RESOLVER`, `api_builtin_enabled=false`, no beans/static models in the data model.

### JLEG-16 MyBatis `${}` and dynamic ORDER BY (WEB-21 · P0)
- **Pitfall**: `ORDER BY ${orderBy}`, `${sort} ${order}`, `LIKE '%${kw}%'`, `IN (${ids})`, table names `${tableName}`; PageHelper `startPage(n, size, orderBy)` / `setOrderBy` from request params; `@SelectProvider` string building; scaffold data-scope filters (`${params.dataScope}`) where the `params` map is also bound from the request.
- **Fix**: `#{}` everywhere; `<foreach>` for IN; `CONCAT('%', #{kw}, '%')`/`<bind>` for LIKE; map sort keys to fixed columns from an allowlist; clear request-bound `params` before server-side filters are added.

### JLEG-17 Scheduled-task `invokeTarget` strings (WEB-111 · P0)
- **Pitfall**: Admin-scaffold job modules store a string like `bean.method('arg')` and resolve it with `Class.forName`/`getBean` + reflection; denylists of `rmi:`, `ldap:`, `http`, `java.lang.Runtime` are bypassable; any user with "add job" permission (often a low admin role) gets code execution.
- **Fix**: Allowlist bean names and packages for job targets (exact match, not substring); reject fully qualified class names; restrict job create/edit to super-admins and audit it.

### JLEG-18 Scaffold code generator and SQL consoles (WEB-20 · P1)
- **Pitfall**: Code-generator "create table"/"import table" endpoints that execute submitted DDL or concatenate `tableName` into `information_schema` queries; generator template preview with editable Velocity/FreeMarker templates (JLEG-15); writing generated code to disk paths from input (WEB-38).
- **Fix**: Remove the generator module from production builds; parse and allowlist DDL statements if kept; bind table names via `#{}` against `information_schema`; P0 when reachable by non-super-admins.

### JLEG-19 Druid monitor, Swagger and scaffold defaults exposed (WEB-43 · P1)
- **Pitfall**: `spring.datasource.druid.stat-view-servlet.enabled=true` with sample `login-username`/`login-password` or empty `allow` (`/druid/*` shows SQL, sessions, URIs); Swagger/knife4j (`/swagger-ui.html`, `/v2/api-docs`, `/doc.html`) public; seeded `admin` accounts with sample passwords (WEB-44); common download endpoints (`/common/download?fileName=`) without `..`/extension checks (WEB-38).
- **Fix**: Disable Druid stat view in production or bind it to an internal network with strong credentials; turn off API docs in production profiles; force password change for seeded accounts; normalize and allowlist download paths.

### JLEG-20 JNDI lookups from user data (WEB-107 · P0)
- **Pitfall**: `new InitialContext().lookup(name)`, `JndiTemplate.lookup`, `JdbcRowSetImpl.setDataSourceName`, data-source / LDAP / JMS config screens accepting `ldap://`, `rmi://`, `iiop://` names.
- **Fix**: Allowlist `java:comp/env/...` names; never take provider URLs from users; JDK `trustURLCodebase=false` defaults are not enough alone.

### JLEG-21 JDBC URLs from "add data source" features (WEB-110 · P0)
- **Pitfall**: Report/BI/low-code modules passing a user URL to `DriverManager.getConnection`/`DruidDataSource.setUrl`: H2 `INIT=RUNSCRIPT`, MySQL `autoDeserialize`/`allowLoadLocalInfile`, PostgreSQL `socketFactory` (CVE-2022-21724), DB2 JNDI reroute; prefix allowlists bypassed by case or properties in the database name.
- **Fix**: Build the URL from structured host/port/db fields, allowlist properties, force `autoDeserialize=false`/`allowLoadLocalInfile=false`, run "test connection" in an isolated worker.

### JLEG-22 Tomcat writable DefaultServlet and partial PUT (WEB-43 · P0)
- **Pitfall**: `web.xml` DefaultServlet `<init-param>readonly=false</init-param>` (CVE-2017-12615 JSP upload); with partial PUT (default on) and file-based session persistence it becomes RCE (CVE-2025-24813, GHSA-83qj-6fr2-vhqg); WebDAV servlet enabled; Jetty `DefaultServlet` `dirAllowed=true` listing directories.
- **Fix**: `readonly=true` (default), `allowPartialPut=false` if PUT is needed, no file-based `PersistentManager` store in a web-writable path; `dirAllowed=false`; check the advisory for the fixed Tomcat versions.

### JLEG-23 Manager app, AJP and container realms (WEB-58 · P0)
- **Pitfall**: `/manager/html`, `/host-manager` deployed with `tomcat-users.xml` sample users (WEB-44) or without `RemoteAddrValve`; AJP connector on a public interface or `secretRequired="false"` (Ghostcat CVE-2020-1938); `DIGEST` realm, `LockOutRealm` keyed on case-sensitive usernames, AJP secret timing (Tomcat 2026 advisories GHSA-h6fc-48rj-7qqh, GHSA-9xv2-5v5q-p794, GHSA-5mp6-jrq3-r938, GHSA-9m89-8frq-c98c); JASPIC modules that do not fail closed on exceptions (GHSA-xcpr-7mr4-h4xq, WEB-93).
- **Fix**: Remove manager apps from production images; AJP off, or `address="127.0.0.1"` + `secretRequired="true"` (defaults since 9.0.31/8.5.51); avoid DIGEST; normalize usernames for lockout; auth modules return failure on any exception.

### JLEG-24 `web.xml` security constraints and rewrite rules (WEB-102 · P1)
- **Pitfall**: `<security-constraint>` limited to `<http-method>POST</http-method>` (other verbs and HEAD pass), overlapping/extension url-patterns, FORM auth constraints only for POST (GHSA-5m62-pw8w-7w9f, GHSA-gcx9-497g-6cp6, GHSA-h3x4-894j-xpx5, GHSA-wc4r-xq3c-5cf3, GHSA-h2fw-rfh5-95r3, GHSA-ff77-26x5-69cr, GHSA-wmwf-9ccg-fff5); `PreResources`/`PostResources` alternate paths; `RewriteValve` rules that map into `/WEB-INF` or carry `;jsessionid` (GHSA-23hv-mwm6-g8jf); servlet filters checking `getRequestURI()` with `startsWith` while the servlet sees the normalized path; `RequestDispatcher.forward(userPath)` reaching `/WEB-INF`.
- **Fix**: Method-agnostic constraints (or `<http-method-omission>` with deny-all), deny by default; enforce authorization again in an app filter/handler on `getServletPath()+getPathInfo()`; anchor rewrite rules and never rewrite into `WEB-INF`.

### JLEG-25 Access logs and Host handling in the container (WEB-56/18 · P2)
- **Pitfall**: `AccessLogValve`/Jetty `RequestLog` patterns logging `%{Authorization}i`, `%{Cookie}i` or full query strings with tokens (GHSA-x4m4-345f-5h5g); `JsonAccessLogValve` escaping gaps (GHSA-rv64-5gf8-9qq8); app logic mixing `request.getServerName()` with the raw `Host` header for tenant/redirect decisions when the container and proxy disagree; container chunk-extension smuggling (Tomcat GHSA-563x-q5rq-57qp, Jetty GHSA-355h-qmc2-wpwf, WEB-62) is a version gate.
- **Fix**: Log only method, path and status; redact query tokens; derive tenant/base URL from config or one trusted proxy-normalized value; patch Tomcat/Jetty per those advisories.

Source: Apache Struts security bulletins (S2-016, S2-032, S2-045, S2-057, S2-061, S2-066, S2-067); Apache Shiro security reports; Apache Log4j security page; Apache Tomcat security pages; GitHub Advisory Database (ids inline); OWASP Deserialization Cheat Sheet; MyBatis 3 docs (`#{}` vs `${}`).
