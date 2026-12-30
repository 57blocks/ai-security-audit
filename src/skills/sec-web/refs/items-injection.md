# sec-web items: injection

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### C. Injection


### WEB-20 SQL injection: string concatenation in ORM raw APIs and query languages · default P0
- **What to look for**: `` prisma.$queryRawUnsafe(`...${x}`) ``, `sequelize.query('...'+x)`, `` knex.raw(`${x}`) ``, TypeORM `query()`/`` .where(`a = ${x}`) ``, SQLAlchemy `text(f"...")`, Django `raw()/extra()/cursor.execute(f"...")`, `JdbcTemplate` concatenation, JPA `createNativeQuery("..."+x)`, GORM `Where(fmt.Sprintf(...))`/`Raw`, Laravel `DB::raw`/`whereRaw("... $x")`.
- Also other query languages built by concatenation: Hibernate/JPA `createQuery("from User where name = '" + x + "'")` (HQL/JPQL), `@Query` strings assembled at runtime, MyBatis `${x}` in mapper XML or `@Select` (only `#{x}` is a bind parameter), Neo4j Cypher `session.run("MATCH (u {name:'" + x + "'})")`, Gremlin script strings submitted to `client.submit(...)`.
- **How to confirm**: Trace whether the variable comes from the request (including second-order: stored in the DB first, then read back and concatenated).
- **False positives**: Prisma tagged templates `` $queryRaw`... ${x}` `` (parameterized automatically); values from code constants; MyBatis `#{}`, JPQL `:name` parameters, Cypher `$param` with a parameter map, Gremlin bytecode traversals (`g.V().has('name', x)`).
- **Fix**:
  ```ts
  await prisma.$queryRaw`SELECT * FROM users WHERE email = ${email}`;   // tagged template, not Unsafe
  ```
  ```python
  cursor.execute("SELECT * FROM users WHERE email = %s", [email])
  ```
- **Source**: CWE-89; OWASP Top 10 2025 A05; affaan-m/ECC@b38be6a7 skills/security-review "SQL Injection Prevention"; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-second-order-sql-injection; CWE-564; OWASP ASVS 5.0 1.2.4

### WEB-21 Dynamic identifiers: controllable ORDER BY / column / table names · default P1
- **What to look for**: `ORDER BY ${req.query.sort}`, `.orderBy(sortField)`, dynamic table/column names, `LIMIT ${n}`; parameter placeholders cannot be used for identifiers, so AI often reverts to concatenation.
- **How to confirm**: `?sort=(CASE WHEN ...)`, `?sort=id;--`.
- **False positives**: Already mapped through an allowlist.
- **Fix**:
  ```ts
  const SORT = { created: 'created_at', name: 'name' } as const;
  const col = SORT[req.query.sort as keyof typeof SORT] ?? 'created_at';
  ```
- **Source**: CWE-89; OWASP ASVS 5.0 V1

### WEB-22 NoSQL injection: operator injection / `$where` · default P0
- **What to look for**: `User.findOne({ email: req.body.email, password: req.body.password })`, where a JSON body can pass `{"$ne": null}`; user input concatenated into `$where`/`$function`/`mapReduce`; Express `qs` parsing `?a[$gt]=` into an object. For SQL ORM filter objects and relation lookups (Django `__` keys, Prisma nested `where`, Sequelize `Op`, Laravel array conditions) see WEB-106.
- **How to confirm**: Can `{"email":"a@b.c","password":{"$ne":""}}` log in?
- **False positives**: Schema validation already forces the type to string; `mongo-sanitize`/Mongoose `sanitizeFilter` enabled.
- **Fix**:
  ```ts
  const { email, password } = z.object({ email: z.string(), password: z.string() }).parse(req.body);
  mongoose.set('sanitizeFilter', true);
  ```
- **Source**: CWE-943; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-nosql-injection-vulnerabilities; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "NoSQL injection"

### WEB-23 OS command and argument injection · default P0
- **What to look for**: `` exec(`convert ${file}`) ``, `child_process.exec`, `subprocess.run(cmd, shell=True)`, `os.system`, `Runtime.exec(String)`, `exec.Command("sh","-c",x)`, PHP `shell_exec`/backticks; ffmpeg/ImageMagick/git/pdf tool wrappers.
- Variable expansion into commands: Go `os.Expand`/`os.ExpandEnv`, `envsubst`, `string.Template`, or `$USERNAME`-style placeholders substituted into an admin-defined hook/command template that is then run through a shell; the template is trusted, the substituted request values are not (bench web-6 GHSA-m93h-4hw7-5qcm: login credentials expanded into a hook command before authentication).
- Command allowlists that check only the first token (`cmd.split(' ')[0] in ALLOWED`) while the whole string goes to a shell; argument injection via option-looking values without `--` (`git` `--upload-pack=`, `curl -o`, `tar --to-command`, `ssh -o ProxyCommand`, `find -exec`); PHP `mail()` 5th parameter and sendmail recipients starting with `-` (see WEB-66); LaTeX/pdflatex run with `--shell-escape` or without disabling `\write18`, `\input`/`\include` of server files in "render LaTeX/markdown to PDF" features.
- **How to confirm**: File names/arguments containing `;id`, `$(id)`, or argument injection starting with `-` (`--output=/etc/...`). For expansion, put `` `echo canary` `` in a substituted value against a local instance and check whether `canary` is executed rather than passed literally.
- **False positives**: Argument-array form with a fixed first argument and `--` before user values; expansion that produces one argv element per variable with no shell (`exec.Command(bin, expandedArgs...)`).
- **Fix**:
  ```ts
  execFile('convert', ['--', inPath, outPath]);          // no shell
  ```
  ```python
  subprocess.run(["convert", "--", in_path, out_path], check=True)
  ```
  Pass request values to hooks as environment variables or stdin, not by substituting them into a command string; LaTeX with `-no-shell-escape` and `openin_any=p`.
- **Source**: CWE-78; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Command injection"; CWE-88; OWASP ASVS 5.0 1.2.5, 1.2.8; bench web-6 GHSA-m93h-4hw7-5qcm

### WEB-24 Server-side template injection (SSTI) · default P0 (P1 when only a lower-privileged admin/editor role can author templates)
- **What to look for**: User input used as the **template source**: `render_template_string(user_input)`, `Template(user).render()`, `ejs.render(userStr)`, `Handlebars.compile(userStr)`, `pug.render`, Thymeleaf view names from the user (`return "redirect:"+x` / `__${x}__`), Twig/Blade string compilation; "user-defined email template" features.
- Thymeleaf fragment expressions (`return "page :: " + x`, `th:replace="${x}"`) and `__${...}__` preprocessing in `th:*` attributes (protections were bypassed in ≤ 3.1.3, fixed 3.1.4: GHSA-xjw8-8c5c-9r79, GHSA-r4v4-5mwr-2fwr); Spring controllers mapped to `/**` or broad patterns returning `void`/`null` so the request path becomes the view name (GHSA-pc63-qcmh-9cmg); FreeMarker `?new`/`?api` not disabled (`TemplateClassResolver.ALLOWS_NOTHING_RESOLVER`), Velocity, Jinjava, Twig `{% use %}`/`_self` with user names (GHSA-7p85-w9px-jpjp), Go `text/template` parsing user templates while the data object exposes methods.
- Template object injection: `res.render(view, req.body)`/`res.render(view, { ...req.query })` where engine options (`settings`, `layout`, `cache`, `filename`) ride in with the locals; user-controlled template **paths or names** in CMS/theme engines, including an uploaded attachment selected as a view (bench web-4 GHSA-22fw-rw7p-p662).
- **How to confirm**: Enter `{{7*7}}`, `${7*7}`, `<%= 7*7 %>` and see whether the output is 49. For view names, check whether a request-derived string reaches the resolver and whether it can name a file the user uploaded.
- **False positives**: User input is passed only as a template **variable**. A sandbox is **not** a false positive: Jinja2 `SandboxedEnvironment` (GHSA-q2x7-8rv6-6q7h, GHSA-cpwx-vrp4-4pq7), the Twig sandbox (12 bypass advisories 2024–2026, e.g. GHSA-2q52-x2ff-qgfr) and Thymeleaf restricted mode have all been escaped; user- or tenant-authored templates inside them stay P0 (P1 per the heading).
- **Fix**: Keep templates fixed and pass user values as context; when users need custom templates, use logic-less templates (Mustache/Liquid-style without object access) rendered over a plain dict of strings, keep the sandboxed engine patched as defense in depth only, and map view/template names through an allowlist. Pass only a fresh locals object to `res.render`.
- **Source**: CWE-1336; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-template-injection-vulnerabilities; OWASP ASVS 5.0 1.3.7; PortSwigger Web Security Academy "Server-side template injection"; GHSA-xjw8-8c5c-9r79, GHSA-pc63-qcmh-9cmg, GHSA-q2x7-8rv6-6q7h, GHSA-7p85-w9px-jpjp; bench web-4 GHSA-22fw-rw7p-p662

### WEB-25 Dynamic code execution · default P0
- **What to look for**: `eval`, `new Function`, `vm.runInContext` (`vm` is not a sandbox), `setTimeout(string)`, `require(userPath)`/`import(userPath)`, Python `eval/exec`, `pickle` (see WEB-41), PHP `eval`/`preg_replace /e`/`assert(string)`, SpEL/OGNL/MVEL expression parsing of user input; "formula/rule engine" features.
- Script and expression engines behind admin, workflow, alerting, report or "rule/formula" features: `ScriptEngineManager.getEngineByName("js"/"nashorn"/"graal.js").eval(x)`, GraalJS `Context` with `allowAllAccess(true)`, `GroovyShell.evaluate`/`GroovyClassLoader.parseClass` (`SecureASTCustomizer` is not a sandbox), JEXL `createExpression/createScript` without restricted permissions, MVEL `MVEL.eval`, Aviator `AviatorEvaluator.execute`, JSP EL `ELProcessor.eval`/`ExpressionFactory.createValueExpression` on user strings, SpEL `StandardEvaluationContext`. For query/filter languages (jq, XPath 3, JSONPath) see WEB-104.
- **How to confirm**: Trace whether the argument comes from the request or a database field users can write; in a local instance, an expression of `7*7` returning 49 shows evaluation.
- **False positives**: The argument is a code constant.
- **Fix**: Use an allowlisted expression parser (e.g. `expr-eval` restricted mode, `ast.literal_eval`, SpEL `SimpleEvaluationContext`); or switch to a data-driven rule table.
- **Source**: CWE-94, CWE-917; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Eval injection"; OWASP ASVS 5.0 1.3.2; CVE-2019-7238, CVE-2020-10199 (EL injection in admin features)

### WEB-26 LDAP / XPath injection · default P1
- **What to look for**: `(&(uid=${user})(userPassword=${pw}))` concatenation; enterprise AD login integrations; XPath `//user[name='${x}']`.
- **How to confirm**: Does input `*)(uid=*))(|(uid=*` bypass the check?
- **False positives**: The library's escaping function is already used (`ldap.filter.escape_filter_chars`, Spring LDAP `LdapEncoder.filterEncode`).
- **Fix**: Apply RFC 4515 escaping to filter values; log in with a bind instead of comparing passwords in a filter.
- **Source**: CWE-90, CWE-643; OWASP ASVS 5.0 V1

### WEB-27 XXE and XML processing: external entities, XInclude, XSLT · default P1
- **What to look for**: Default configuration of Java `DocumentBuilderFactory`/`SAXParserFactory`/`XMLInputFactory`; Python `lxml.etree.fromstring(..., resolve_entities=True)`; missing PHP `libxml_disable_entity_loader` (older versions); SAML, SVG, DOCX/XLSX upload parsing, SOAP.
- Other Java parsers with unsafe defaults: JDOM `SAXBuilder`, dom4j `SAXReader`, `XMLInputFactory` without `SUPPORT_DTD=false`, `TransformerFactory`/`SchemaFactory`/`Validator`, `Unmarshaller` on a raw stream. XInclude (`setXIncludeAware(true)`, lxml `tree.xinclude()`, `XInclude()`); XSLT injection: user-supplied stylesheets or stylesheet fragments (`TransformerFactory.newTransformer(userXsl)`, lxml `etree.XSLT(user)`, PHP `XSLTProcessor` with `registerPHPFunctions`, Spring `XsltView`). JSON endpoints that also accept XML through content negotiation (`jackson-dataformat-xml` on the classpath, JAX-RS `@Consumes` with both types). Entity expansion (billion laughs) is a resource issue: see WEB-96.
- **How to confirm**: Submit XML containing `<!ENTITY x SYSTEM "file:///etc/passwd">`. For content negotiation, resend a JSON request with `Content-Type: application/xml` and an equivalent XML body; for XSLT, check whether a user stylesheet can call `document()` or extension functions.
- **False positives**: Python `defusedxml`; Go `encoding/xml` (does not resolve external entities).
- **Fix**:
  ```java
  dbf.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
  tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
  tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");   // TransformerFactory
  ```
- **Source**: CWE-611; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "XXE injection"; CWE-91, CWE-776; OWASP ASVS 5.0 1.5.1; PortSwigger Web Security Academy "XML external entity (XXE) injection"; GHSA-pc63-qcmh-9cmg (Spring XsltView)

### WEB-28 Prototype pollution (JS) · default P2 (P1 when a reachable gadget exists, such as template engine options/an `isAdmin` check)
- **What to look for**: Hand-written `deepMerge(target, req.body)`, old `lodash.merge/set/defaultsDeep`, recursive `Object.assign`, `obj[a][b] = v` with user-supplied paths.
- Client-side sources: `$.extend(true, {}, parsed)`, `deparam`/`jquery-deparam`, hand-written query/hash parsers (`location.search`, `location.hash`) building nested objects; DOM gadgets that read config properties never set by the app (`script.src = config.cdn`, `innerHTML = opts.template`, sanitizer option objects).
- Server gadgets: `child_process.spawn/exec/fork` option objects where `shell`, `env`, `NODE_OPTIONS`, `argv0` are read from a polluted prototype; template engine options; unvalidated dynamic method calls `obj[req.body.action].apply(obj, args)` (see WEB-111).
- **How to confirm**: After `{"__proto__":{"isAdmin":true}}`, do new objects carry `isAdmin`? For client-side, open the page locally with `?__proto__[canary]=1` and check `({}).canary` in the console.
- **False positives**: Fixed-field objects after schema validation; `Object.create(null)` containers.
- **Fix**: Reject `__proto__`/`constructor`/`prototype` keys; use `Map`; upgrade lodash to ≥ 4.17.21; pass explicit option objects (`{ shell: false, env: {...} }`) to `child_process`.
- **Source**: CWE-1321; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Prototype pollution and gadget chain"; OWASP ASVS 5.0 15.3.6; PortSwigger Web Security Academy "Prototype pollution"

### C2. Parsing and normalization


### WEB-99 Unicode normalization, case folding and truncation collisions · default P1 (P0 when a new account can take over or impersonate an existing privileged one)
- **What to look for**: Uniqueness/identity checks on the raw string while lookup or storage happens after `normalize('NFKC')`, `lower()`/`casefold()`, locale-sensitive `toUpperCase()` (Turkish `ı`), or a case-/accent-insensitive DB collation (MySQL `*_ci`, PAD SPACE trailing spaces); `VARCHAR(n)` silent truncation (MySQL non-strict mode) making `admin<spaces>x` equal `admin`; homoglyph or fullwidth usernames/org names (`ａdmin`).
- Windows "best-fit" (WorstFit) conversion: wide-char input converted to the ANSI code page after escaping, so fullwidth `＂` becomes `"` and `¥` becomes `\` (PHP-CGI CVE-2024-4577, `escapeshellarg`/argv on Windows).
- Email parsing differentials: domain allow/deny lists or "same email" checks on addresses with `%`, `,`, `"quoted"@` local parts, `(comments)`, multiple `@`, IDN — the domain the validator checks differs from the one the mail server delivers to (bench web-8 GHSA-5r37-qpwq-2jhh: `Mail::Address` round-trip only).
- **How to confirm**: In a local instance, register `Admin`, `ａdmin`, `admin ` next to an existing `admin` and see which check sees a collision; for email, unit-test the validator with `user%evil.test@allowed.test` and `"x@evil.test"@allowed.test` and compare with what the mailer library parses as the domain (no mail sent).
- **False positives**: One canonical form computed once at input and used for both the check and storage, with a unique index on that canonical column.
- **Fix**: Canonicalize once (NFKC + casefold, reject control/format characters) before validation and store the canonical key; DB strict mode; emails: accept only `dot-atom@domain`, reject quoting, `%`, `,`, and compare the domain parsed by the same library the mailer uses.
- **Source**: CWE-176, CWE-180, CWE-178; OWASP ASVS 5.0 1.1.1; CVE-2024-4577; bench web-8 GHSA-5r37-qpwq-2jhh

### WEB-100 URL parser differentials · default P1
- **What to look for**: The URL is validated with one parser and consumed by another (`url.parse` vs `new URL`, Python `urlparse` vs `requests`/`urllib3`, Java `URL` vs `URI`, a regex host extractor vs the HTTP client or browser); (substring/prefix/suffix host checks without a boundary are WEB-105); forms that split parsers: `\` (browsers read `https:\\evil` and `/\evil` as `//evil`), protocol-relative `//evil`, `/%2F/evil`, userinfo `https://example.com@evil`, `#`/`?` ending the authority, IDNA and fullwidth dots (`。`), trailing dot, decimal/octal IPv4.
- Relative-vs-absolute confusion: redirect targets accepted because they "start with `/`"; framework redirects built from route globs (Rails `redirect('/%{path}')` turning `/web/%2Fexample.test` into `//example.test`, bench web-8 GHSA-xqw8-4j56-5hj6). See WEB-17 for redirect sinks and WEB-37 for fetch sinks.
- **How to confirm**: Unit-test the validator with the forms above and compare its host with `new URL(value, base).hostname` or the client's resolved host; against a local instance, check the `Location` header for `/%2F/example.test` and `/\example.test`.
- **False positives**: Parse once, compare the parsed `origin`/`hostname` exactly against an allowlist, and pass the parsed object (or its re-serialization) to the consumer.
- **Fix**:
  ```ts
  const u = new URL(input, 'https://app.example');      // parse once
  if (u.origin !== 'https://app.example') throw new Error('bad redirect');
  res.redirect(u.pathname + u.search);                  // use the parsed value
  ```
- **Source**: CWE-436, CWE-601, CWE-918; OWASP ASVS 5.0 1.5.3; PortSwigger Web Security Academy "SSRF" (bypassing SSRF filters), "DOM-based open redirection"; bench web-8 GHSA-xqw8-4j56-5hj6

### WEB-101 Type confusion and loose comparison · default P1
- **What to look for**: PHP `==`, `in_array`/`array_search` without `true`, `switch`, `strcmp($a, $b) == 0` (array → `null`), `md5($x) == $hash` (`0e…` strings); JS `==` and truthy checks (`if (req.body.isAdmin)`); Python guards like `data.get("is_superuser") is True` that a string `"true"` slips past (bench web-1 GHSA-59xh-5vwx-4c4q); query parsers turning `a[]=1`/`a[k]=v` into arrays/objects where a string is expected; credentials compared in queries without a type check (`where('api_token', $request->input('token'))` with MySQL coercion, GHSA-f9x3-7vq9-cph6).
- Structure-changing parsers: duplicate JSON keys (first-wins vs last-wins between gateway validator and app); YAML merge keys `<<`, anchors/aliases and tags (`!!python/object`) — the array checked before serialization is not the array loaded later (bench web-7 GHSA-gm9r-xmhp-p55q: `access.api.<<.super` merged into `super` on load); numeric strings (`"1e3"`, `" 1"`, `NaN`, `-0`).
- **How to confirm**: Unit-test the guard with `"true"`, `1`, `[]`, `{}`, `"0e1"` and a duplicate-key body; for YAML/JSON round trips, serialize the accepted value, parse it back and rerun the guard.
- **False positives**: Strict schema at the boundary (pydantic strict, zod, typed DTOs) rejecting wrong types before the check; `===`, `hash_equals`, `in_array(..., true)`.
- **Fix**: Strict types at the boundary; `hash_equals`; reject undeclared keys including `<<`; validate the value after the final parse (what will be loaded), not the submitted shape. Empty, null and placeholder values that satisfy a check: WEB-133.
- **Source**: CWE-843, CWE-1287, CWE-697; OWASP ASVS 5.0 15.3.5, 1.5.3; GHSA-f9x3-7vq9-cph6; bench web-1 GHSA-59xh-5vwx-4c4q, web-7 GHSA-gm9r-xmhp-p55q

### WEB-102 Route, path and method matching differentials · default P1 (P0 when it bypasses authentication)
- **What to look for**: The security filter decides on a different string than the router or resource resolver: Java `;` path parameters and `..;/`, `%2e`, `%2F`, double decoding, `//`, `/./`, trailing slash, case; Spring `PathPatternParser` vs `AntPathMatcher`, `securityMatcher`s that ignore a non-root servlet path (GHSA-4wrg-8wpc-h923); suffix patterns (`/admin.json`); Express case-insensitive/non-strict routes vs guards on `req.path`; Symfony `access_control` regexes vs PATH_INFO (GHSA-3rg7-wf37-54rm); Starlette/FastAPI middleware reading `request.url.path` instead of `scope["path"]` (GHSA-86qp-5c8j-p5mr); Next.js `matcher` missing `.rsc` and `/_next/data` variants (GHSA-267c-6grr-h53f); files under a static root guarded only by route middleware (@fastify/static GHSA-x428-ghpx-8j92, Echo GHSA-vfp3-v2gw-7wfq); prefix checks without a `/` boundary (`/private` matches `/private-public`, bench web-6 GHSA-5q48-q4fm-g3m6).
- Method confusion: HEAD served by the GET handler while the rule is scoped to GET (Symfony `#[IsGranted(methods: ['GET'])]` GHSA-6439-2f28-8p8q, Tomcat `<http-method>` constraints GHSA-5m62-pw8w-7w9f); method override (`_method`, `X-HTTP-Method-Override`, Echo `MethodOverride`) applied before CSRF/authz (GHSA-r7w9-592q-9vg4); method names dispatched via `getattr` (Starlette `HTTPEndpoint` GHSA-x746-7m8f-x49c). WEB-05 covers per-method guards.
- **How to confirm**: Against a local instance, request a guarded route as `/ADMIN`, `/admin/`, `/admin;x`, `/%61dmin`, `/admin.json`, `/admin2`, with `HEAD`, and as `POST` with `_method=GET`; compare with the anonymous baseline.
- **False positives**: Authorization enforced again in the handler/service on the loaded resource; guard and router share one matcher (Spring Security 6 `requestMatchers` with MVC introspection).
- **Fix**: Authorize in the handler or data layer; boundary-safe prefix (`p === base || p.startsWith(base + '/')`); deny by default; method-agnostic rules (or include HEAD); CSRF before method override; keep private files outside static roots.
- **Source**: CWE-647, CWE-436, CWE-41, CWE-650; OWASP ASVS 5.0 1.1.1, 1.5.3; GHSA-6439-2f28-8p8q, GHSA-r7w9-592q-9vg4, GHSA-x746-7m8f-x49c, GHSA-5m62-pw8w-7w9f; bench web-6 GHSA-5q48-q4fm-g3m6

### WEB-103 Filesystem name semantics: links, globs, sidecars, Windows forms · default P1
- **What to look for**: Lexical scope checks (`startsWith(root)`, `filepath.Clean`, afero `BasePathFs`, `realpath` taken earlier) while the operation follows symlinks or hardlinks in the final component or any ancestor (`os.Stat` vs `Lstat`, `open` without `O_NOFOLLOW`) — for read, write, share, public serving and cleanup `RemoveAll` (bench web-6 GHSA-239w-m3h6-ch8v).
- Paths used as glob patterns (`glob($dir . '/*.yaml')`, `glob.glob(f"{base}/*")`, `fnmatch`) when the path can contain `[`, `]`, `*`, `?` — including the install path (bench web-7 GHSA-gjx7-95hg-x969: account count 0 → first-run admin gate stays open).
- Derived/sidecar names computed from an upload name (`x.png.meta.yaml`, `.thumb`, `.json` beside the file) so an upload becomes metadata that overrides the real file's path or type (bench web-7 GHSA-m2mr-hhjj-p3v2: `x.png.meta.png` parsed as YAML).
- Windows forms: `\` on POSIX-side validators, trailing dots/spaces (`a.php.`), ADS `::$DATA`, 8.3 short names, reserved names (`CON`), case-insensitive filesystems defeating denylists. Traversal basics are in WEB-38.
- **How to confirm**: In a temp directory: plant a symlink inside the scope pointing to a canary file outside it and call the read/write/delete API on it; create a directory named `a[b]` and run the glob; upload `x.png.meta.png` and check whether it is parsed as metadata.
- **False positives**: Go `os.Root`, `openat2(RESOLVE_BENEATH)`, or a resolved-path check immediately before use with no attacker-writable components; user paths never used as patterns.
- **Fix**: Resolve and confine after following links (`os.Root`, `openat2`) or refuse links (`Lstat`, `O_NOFOLLOW`); escape glob metacharacters (`glob.escape`) or list with `readdir`; reserve sidecar suffixes and reject uploads matching them; normalize Windows forms before checks.
- **Source**: CWE-59, CWE-61, CWE-155, CWE-41, CWE-178; bench web-6 GHSA-239w-m3h6-ch8v, web-7 GHSA-m2mr-hhjj-p3v2, GHSA-gjx7-95hg-x969

### WEB-104 User-supplied query and filter languages with dangerous built-ins · default P1 (P0 for file read/RCE)
- **What to look for**: Features where users write expressions evaluated server-side: jq (`jq.compile(user)`; built-ins `env`, `$ENV`, `input`/`inputs`, `input_filename`, and `import`/`include` directives that load `.jq`/`.json` files from the library search path), XPath 3/XQuery (`elementpath` `XPath3Parser`/`XPath31Parser`, Saxon: `unparsed-text`, `unparsed-text-lines`, `doc`, `json-doc`, `collection`, `environment-variable`, `available-environment-variables`), JSONPath libraries that evaluate script filters (`jsonpath-plus` with `eval` enabled, `jsonpath` npm using `static-eval`/`vm`), JMESPath/CEL with custom functions doing I/O, SpEL/OGNL in filter or sort parameters (see WEB-25).
- Typical places: "include/extract filter" fields in monitors and scrapers, webhook transforms, report builders, rule engines.
- Do not dismiss as "only operators can set it" unless authentication is on by default and the role that can save filters already has equivalent access (bench web-5: jq was dismissed while the same input was flagged for XPath 3).
- **How to confirm**: In a local instance with a canary environment variable, save a filter `$ENV.CANARY` (jq) or `environment-variable('CANARY')` (XPath 3) and see whether the value is returned.
- **False positives**: Parser restricted to a safe subset (XPath 1.0 parser, no function library), built-in denylist enforced on the parsed expression, expressions only from deployment config.
- **Fix**: Parse and reject dangerous built-ins (jq: `env`, `$ENV`, `input`, `inputs`, `input_filename`, `import`, `include`, `debug`, `stderr`), use XPath 1.0 or a function allowlist, `jsonpath-plus` `eval: false`, evaluate in a subprocess with an empty environment.
- **Source**: CWE-94, CWE-643, CWE-917, CWE-526; OWASP ASVS 5.0 1.2.7, 1.3.2; bench web-5 GHSA-58r7-4wr5-hfx8, GHSA-6fmw-82m7-jq6p

### WEB-105 Incomplete validators and sanitizers · default P2 (rate per the sink item when it is the only control)
- **What to look for**: Substring/prefix/suffix URL and host checks without a boundary (`includes('example.com')`, `endsWith('example.com')` matching `evilexample.com`, `startsWith('https://example.com')` matching `https://example.com.evil.test`); regexes without anchors, with unescaped `.` (`/^https:\/\/app.example.com/`), Python `re.match` (start-anchored only) instead of `fullmatch`, Ruby `^`/`$` (line anchors) instead of `\A`/`\z`; JS `/g` regexes reused in `test()` (`lastIndex`).
- One-pass removal (`replace('../', '')`, `str_replace('<script>', '')`) defeated by nesting (`....//`); denylists of tags, schemes, extensions or commands; sanitize-then-modify (truncate, decode, template substitution or Markdown rendering after sanitizing).
- **Also check**: hand-rolled HTML "sanitizers" (`stripDangerousTags`, `strip_tags` with an allowed list, regex removal of `<script>`/`<iframe>`/`<form>`) on rich-text fields such as signatures, templates or descriptions: removing a tag denylist leaves `on*` handlers, `<svg>`, `<style>` and `javascript:` URLs; require an allowlist sanitizer (DOMPurify, HTMLPurifier, bleach/nh3) and rate the result under WEB-29 (FreeScout GHSA-g2vq).
- **How to confirm**: Unit-test the validator with `evilexample.com`, `example.com.evil.test`, `ok\nhttps://other.test`, `....//`, and name the sink item it guards (WEB-17, WEB-29, WEB-37, WEB-38, WEB-23).
- **False positives**: The validator is defense in depth and the sink is safe on its own (parameterized, encoded on output, confined path).
- **Fix**: Parse then compare exactly (see WEB-100); `fullmatch`/`\A…\z`; escape literal dots; allowlists over denylists; reject instead of strip (or loop until stable); sanitize as the last step before the sink.
- **Source**: CWE-20, CWE-184, CWE-185, CWE-625, CWE-777; OWASP ASVS 5.0 1.1.2; cloudflare/security-audit-skill@c1c8a8c1 ATTACK-CLASSES.md "Injection"; https://github.com/freescout-help-desk/freescout/security/advisories/GHSA-g2vq-qwx2-pc2m

### WEB-106 ORM filter operator and relation-traversal injection · default P1 (P0 when SQL injection is reachable, secrets can be inferred or auth is bypassed)
- **What to look for**: Request dicts used as ORM keyword names or operators: Django `filter(**request.GET.dict())`, `exclude(**d)`, `Q(**data)`, `annotate(**d)`/`alias(**d)`, `values(*fields)`, `order_by(*user)` — keys like `owner__password__startswith` traverse relations to infer hidden fields, and `_connector`/`FilteredRelation`/alias keys reached SQL injection in affected versions (GHSA-frmv-pr5f-9mcr, GHSA-6w2r-r2m5-xq5w, GHSA-hpr9-3m2g-3j9p); django-filter `fields = '__all__'`, DRF `OrderingFilter` without `ordering_fields`.
- Prisma `where: req.body.where`/`include: req.query.include` (nested `user: { password: { startsWith } }`); Sequelize `where: req.body` with string operator aliases; TypeORM `find({ where: req.body })`; Laravel `where($request->all())`, array conditions, relation includes `->with($request->input('include'))`/`load(explode(',', $include))` without an allowlist (GHSA-5wcm-3v2w-8362); ThinkPHP array conditions with `exp`; Rails `where(params[:filter].permit!)`, Ransack without `ransackable_attributes`.
- **How to confirm**: With two test accounts, filter on a field the caller must not read (`?owner__password__startswith=a`, `where: { author: { email: { contains: '@' } } }`) and compare result counts; check the Django version against the advisories when keys reach `Q`/`annotate`.
- **False positives**: Keys mapped through an allowlist; filter classes with explicit fields; Prisma input built field by field.
- **Fix**:
  ```python
  ALLOWED = {"status", "created_at__gte"}
  filters = {k: v for k, v in request.GET.items() if k in ALLOWED}
  qs = Doc.objects.filter(owner=request.user, **filters)
  ```
- **Source**: CWE-943, CWE-89, CWE-915; OWASP ASVS 5.0 1.2.4; GHSA-frmv-pr5f-9mcr, GHSA-6w2r-r2m5-xq5w, GHSA-5wcm-3v2w-8362; see WEB-22, WEB-89

### WEB-114 Format-string and formatter fallbacks · default P1
- **What to look for**: User-controlled format strings: Python `user_fmt.format(obj)`/`format_map` (attribute and index access such as `{0.__class__}` reaches globals and secrets), Java `String.format(userPattern, ...)`/`MessageFormat.format(user, ...)`, .NET `string.Format(user, ...)`, user-editable i18n messages rendered with objects.
- Formatters and decoders that fall back to reading a file or URL when the input "looks like a path": a YAML compat parser opening `$data` when `is_file($data)` (bench web-7 GHSA-qrp6-34rp-q6mr), lxml `etree.parse(value)`, pandas `read_csv(value)`, `simplexml_load_file`, Java `ImageIO.read(new URL(x))`, Ruby `Kernel#open(value)` (also runs `|cmd`, see WEB-23); APIs typed "string or path".
- **How to confirm**: Save a format string `{0.__class__}` and see whether a class name is rendered; for fallbacks, pass a one-line string equal to a local canary file path and check whether its content is parsed.
- **False positives**: Format strings come only from code or developer-controlled translations.
- **Fix**: `string.Template.safe_substitute` or fixed patterns with user data as arguments; call parse functions that accept only content (`yaml.safe_load(text)`, `etree.fromstring`), disable compat fallbacks, never pass user strings to "string or path" APIs.
- **Source**: CWE-134, CWE-73; OWASP ASVS 5.0 1.3.10; bench web-7 GHSA-qrp6-34rp-q6mr

### WEB-129 Constraints enforced only in framework schema validation · default P2 (P1 when it guards authorization or money)
- **What to look for**: Role enums, owner/tenant ids, numeric bounds or "admin header" rules that live only in route schemas the handler does not re-check: Fastify `schema.body` keyed by content type and skipped for malformed `Content-Type` (tab, leading space, parameters: GHSA-mg2h-6x62-wpwc), `schema: { body: false }` used as a kill switch (GHSA-hwr6-493r-vm6h), handlers seeing the uncoerced value while the coerced one was validated (root primitive body schemas, GHSA-w2qp-rph6-63g4).
- Validator and handler reading different sources: FastAPI/Starlette handlers re-reading `await request.json()`/`request.form()` instead of the validated model; `req.query` vs `req.body`; validation on PUT but not PATCH; OpenAPI validators that skip unknown content types or allow `additionalProperties`; NestJS `ValidationPipe` without `whitelist`/`forbidNonWhitelisted`, DTOs declared as interfaces, `@ValidateNested` without `@Type`; multipart parsers that split fields differently from the WAF/validator (python-multipart `;` separator, GHSA-6jv3-5f52-599m).
- **How to confirm**: Against a local instance, resend a body with an out-of-range role or amount using `Content-Type: application/json\t`, `application/json; x=y` or `text/plain`, and check whether the handler acts on it.
- **False positives**: The service layer re-validates the parsed value it uses, or authorization comes from the session rather than the body.
- **Fix**: Enforce security constraints in the handler/service on the value actually used; reject unexpected content types with 415; `whitelist: true`; remove routes instead of `false` schemas.
- **Source**: CWE-1173, CWE-20, CWE-436; OWASP ASVS 5.0 2.2.1, 2.2.2; GHSA-mg2h-6x62-wpwc, GHSA-hwr6-493r-vm6h, GHSA-w2qp-rph6-63g4, GHSA-6jv3-5f52-599m

### C3. Java legacy sinks


### WEB-107 JNDI and lookup sinks · default P0
- **What to look for**: `new InitialContext().lookup(x)`, `JndiTemplate.lookup`, `DirContext.lookup`, `JndiObjectFactoryBean`/`JndiLocatorDelegate` with request or DB-stored names; "JNDI name" or `ldap://`/`rmi://`/`iiop://` URL fields in data source, LDAP and messaging config UIs; JNDI lookups triggered by JDBC URL properties (DB2 `clientRerouteServerListJNDIName`) are owned by WEB-110; Log4j2 `log4j-core` 2.0-beta9 to 2.15.0 (message lookups to 2.14.1, CVE-2021-44228; Thread Context lookups in non-default patterns to 2.15.0, CVE-2021-45046; 2.12.0–2.12.1 on Java 7) including shaded copies, and up to 2.17.0 where an attacker can write the logging config (JDBC appender JNDI, CVE-2021-44832); logback configs writable by users (`insertFromJNDI`, CVE-2021-42550).
- **How to confirm**: Check `log4j-core` versions in lockfiles, fat jars and container images; trace user input to `lookup`; in a local instance use a canary name like `java:comp/env/canary` and look for the lookup in logs (no outbound callbacks to third-party hosts).
- **False positives**: Names fixed in code or prefixed with `java:comp/env/` and matched against an allowlist; Log4j ≥ 2.17.1 (2.12.4 / 2.3.2 for old Java).
- **Fix**: Allowlist JNDI names; never take provider URLs from users; upgrade Log4j; modern JDK `trustURLCodebase=false` defaults are not enough alone (local object factories remain).
- **Source**: CWE-74, CWE-502; OWASP ASVS 5.0 1.3.8; CVE-2021-44228, CVE-2021-45046, CVE-2021-44832, CVE-2021-42550

### WEB-108 Framework secret keys that unlock deserialization or signing · default P0 (P1 when the key only signs low-impact values)
- **What to look for**: Hardcoded, default or sample keys: Shiro `CookieRememberMeManager` default cipher key (≤ 1.2.4) or `setCipherKey(Base64.decode("..."))` literals copied from tutorials; ASP.NET `<machineKey validationKey=... decryptionKey=...>` committed or copied from samples, `enableViewStateMac="false"`; Rails `secret_key_base` committed with a `:marshal`/`:hybrid` cookie serializer; Laravel `APP_KEY` committed or shared across installs with cookie serialization (CVE-2018-15133); Flask `SECRET_KEY = 'dev'`, Django `SECRET_KEY` from a sample with pickle-based sessions; Express `cookie-session`/`express-session` secrets as literals. JWT secrets: see WEB-10; deserialization sinks: see WEB-41.
- **How to confirm**: Grep config, Dockerfiles, Helm values and git history for key literals; compare with framework defaults and public samples; check the serializer to decide RCE (P0) vs forgery.
- **False positives**: Keys loaded per environment from a secret store and different from any committed value (dev-only values not used in production config).
- **Fix**: Rotate the key, load it from a secret store per deployment, switch session/cookie serializers to JSON, re-enable ViewState MAC.
- **Source**: CWE-321, CWE-798, CWE-502; OWASP ASVS 5.0 13.3.1; CVE-2016-4437, CVE-2018-15133, CVE-2020-0688

### WEB-109 Data binding into the object graph · default P0 (link WEB-04)
- **What to look for**: Spring MVC binding request parameters to entities or non-DTO beans (`@ModelAttribute`, untyped command objects) without `setAllowedFields`, so nested paths reach framework objects (`class.module.classLoader...`, CVE-2022-22965: JDK 9+, WAR on Tomcat, Spring < 5.3.18/5.2.20); Struts2 OGNL via parameter names, `struts.enable.DynamicMethodInvocation=true`, `redirect:`/`action:` prefixes (CVE-2013-2251), user values evaluated in `%{}` tag attributes, legacy file upload (CVE-2023-50164); ASP.NET `TryUpdateModel`/`[Bind]`-less binding of entities with nested navigation properties. Field-level mass assignment (`role`, `isAdmin`, Rails `params.permit!`, Jackson into entities) is WEB-04; this item owns paths that reach framework or class-loader objects, OGNL/EL evaluation, or nested related entities.
- **How to confirm**: Check framework versions and binder configuration; in a local instance send a harmless nested parameter (`profile.nickname=canary` on a bound entity) and see whether a property outside the form changes.
- **False positives**: Dedicated input DTOs with scalar fields only; `@InitBinder` with `setAllowedFields`; patched Struts with the parameter allowlist enabled.
- **Fix**: Input DTOs mapped explicitly to entities; `binder.setAllowedFields(...)`; disable DMI; upgrade Spring/Struts.
- **Source**: CWE-915, CWE-917, CWE-94; OWASP ASVS 5.0 15.3.3; CVE-2022-22965, CVE-2013-2251, CVE-2017-5638, CVE-2023-50164

### WEB-110 JDBC and datasource URL injection · default P0 (P1 when only a full admin of a single-tenant install can set it and admins already run code by design)
- **What to look for**: "Add data source", "test connection", report/BI/ETL/low-code features that take a JDBC URL, host, database name or extra properties from the user (`DriverManager.getConnection(url)`, `HikariConfig.setJdbcUrl`, `addDataSourceProperty`, `DataSource.setUrl`): H2 `INIT=RUNSCRIPT FROM` and alias/trigger scripts; MySQL Connector/J `autoDeserialize=true` with `queryInterceptors`/`statementInterceptors`, `detectCustomCollations`, `allowLoadLocalInfile`/`allowUrlInLocalInfile` (a malicious server reads client files); PostgreSQL JDBC `socketFactory`/`sslfactory` class instantiation (< 42.3.2, CVE-2022-21724) and `loggerFile` file write (< 42.3.3, GHSA-673j-qm5f-xpv8); DB2 `clientRerouteServerListJNDIName` (a JNDI lookup at connect time; this item owns it, WEB-107 covers other lookup sinks); Derby and ModeShape drivers; Go `allowAllFiles=true` DSNs.
- Driver allowlists bypassed by case (`jdbc:MySQL:`), whitespace, a second URL in parameters, or properties smuggled in the database name (`db?autoDeserialize=true`) or in a separate properties map.
- **How to confirm**: Trace user fields to the connection call; check whether the URL is built from structured host/port/db fields with a property allowlist; locally confirm whether a harmless extra property (`connectTimeout=1234`) reaches the driver.
- **False positives**: URL assembled from validated host/port/db with fixed driver and no user-controlled properties.
- **Fix**: Build the URL from structured fields, reject `;`, `?`, `&`, `=` in names, allowlist properties, force `allowLoadLocalInfile=false`/`autoDeserialize=false`, upgrade drivers, run connection tests in an isolated worker.
- **Source**: CWE-99, CWE-74, CWE-502; CVE-2022-21724, GHSA-673j-qm5f-xpv8, CVE-2021-42392

### WEB-111 Reflective invocation from user strings · default P0
- **What to look for**: Request or DB strings naming classes or methods: scheduled-task `invokeTarget` strings (`bean.method('arg')` resolved with `Class.forName`/`getBean`), `Class.forName(x).getDeclaredConstructor().newInstance()`, `getMethod(name).invoke`, `applicationContext.getBean(name)`; Ruby `constantize`, `const_get`, `send`/`public_send`; PHP `new $class($arg)`, `$obj->$method()`, `call_user_func(_array)`, `array_map`/`usort` with user callbacks; Python `getattr(obj, name)()`, `importlib.import_module(name)`; JS `obj[name].apply(obj, args)` (see WEB-28).
- Allowlists matched by `method_exists`/`is_callable`/prefix instead of exact membership let `self::x`, `Parent::x`, `Class::method`, magic or private methods through; chained actions where one call's result becomes the next callee turn a string result into a static call on any class (bench web-7: Markdown media actions).
- **How to confirm**: Extract the allowlist function and unit-test it with `Foo::bar`, `parent::x`, `__construct`; locally invoke a harmless method that is not on the intended list to show reach.
- **False positives**: Exact lookup in a fixed map from names to function references; scheduled tasks restricted to an allowlist of beans and packages, editable only by an admin who already has code execution.
- **Fix**: Map user strings to function references (`{'resize': resize}`); reject `::` and non-identifier characters; do not chain results into callees; scheduled tasks: allowlist bean names, block `java.lang`/`Runtime`/`ProcessBuilder` packages.
- **Source**: CWE-470, CWE-94; OWASP ASVS 5.0 1.3.2; bench web-7 GHSA-fhg3-xwwr-cq26

### C4. PHP sinks


### WEB-112 File inclusion · default P0
- **What to look for**: `include`/`require`/`include_once`/`require_once` with request-derived paths (`$_GET['page']`, language/theme/template/module names: `include "lang/$lang.php"`); stream wrappers reaching file APIs (`php://filter`, `php://input`, `data://`, `expect://`, `zip://`, `phar://` — metadata deserialization before PHP 8, see WEB-41); `allow_url_include=On` (remote inclusion); attacker-writable files that can be included (session files, logs, uploaded avatars, cache files). Other stacks: JSP `<jsp:include page="${param.p}"/>`, `RequestDispatcher.include`, Node `require(userPath)` (see WEB-25); template names: see WEB-24.
- **How to confirm**: Trace the value to the include; check whether a directory prefix or `.php` suffix is forced; locally request a harmless existing file (e.g. a bundled README) through the parameter and see whether it is included.
- **False positives**: Name mapped through an allowlist (`in_array($lang, ['en', 'de'], true)`) or a key→file map.
- **Fix**: Key→file maps; `allow_url_include=Off`; `open_basedir`; store uploads and sessions outside include paths and never include them.
- **Source**: CWE-98, CWE-73, CWE-829; PortSwigger Web Security Academy "Path traversal"

### WEB-113 Variable overwrite · default P1
- **What to look for**: PHP `extract($_REQUEST)`/`extract($_POST)` (default `EXTR_OVERWRITE`), `parse_str($str)` without the result argument (PHP < 8), `$$name`, `foreach ($_GET as $k => $v) $$k = $v;`, `$GLOBALS[$k] = ...`, `register_globals` shims; JS `Object.assign(config, req.query)`, `{ ...defaults, ...req.body }` passed as options to sinks (`child_process`, ORM calls; `__proto__` keys and deep merges are WEB-28, `res.render` locals are WEB-24); Python `obj.__dict__.update(request.json)` or `setattr` loops over request keys; Go `mapstructure.Decode(input, &cfg)` onto config structs.
- **How to confirm**: List the variables in scope after the overwrite that matter for security (`$is_admin`, `$auth`, `$file`, `$sql`, `shell`, `cwd`); locally send a canary key with that name and observe the behavior change.
- **False positives**: `EXTR_SKIP`/`EXTR_PREFIX_ALL` with nothing sensitive defined; fresh objects built from allowlisted keys.
- **Fix**: Read fields explicitly; `parse_str($s, $out)`; never merge request data into configuration or option objects. See WEB-04 for mass assignment into models.
- **Source**: CWE-621, CWE-473, CWE-914, CWE-915
