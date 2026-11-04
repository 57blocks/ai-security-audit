# sec-web items: injection

Part of [sec-web](../SKILL.md). Its "Read first" section and general principles apply to every item here.

### C. Injection


### WEB-20 SQL injection: string concatenation in ORM raw APIs · default P0
- **What to look for**: `` prisma.$queryRawUnsafe(`...${x}`) ``, `sequelize.query('...'+x)`, `` knex.raw(`${x}`) ``, TypeORM `query()`/`` .where(`a = ${x}`) ``, SQLAlchemy `text(f"...")`, Django `raw()/extra()/cursor.execute(f"...")`, `JdbcTemplate` concatenation, JPA `createNativeQuery("..."+x)`, GORM `Where(fmt.Sprintf(...))`/`Raw`, Laravel `DB::raw`/`whereRaw("... $x")`.
- **How to confirm**: Trace whether the variable comes from the request (including second-order: stored in the DB first, then read back and concatenated).
- **False positives**: Prisma tagged templates `` $queryRaw`... ${x}` `` (parameterized automatically); values from code constants.
- **Fix**:
  ```ts
  await prisma.$queryRaw`SELECT * FROM users WHERE email = ${email}`;   // tagged template, not Unsafe
  ```
  ```python
  cursor.execute("SELECT * FROM users WHERE email = %s", [email])
  ```
- **Source**: CWE-89; OWASP Top 10 2025 A05; affaan-m/ECC@b38be6a7 skills/security-review "SQL Injection Prevention"; mukul975/Anthropic-Cybersecurity-Skills@54a79883 performing-second-order-sql-injection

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
- **What to look for**: `User.findOne({ email: req.body.email, password: req.body.password })`, where a JSON body can pass `{"$ne": null}`; user input concatenated into `$where`/`$function`/`mapReduce`; Express `qs` parsing `?a[$gt]=` into an object.
- **How to confirm**: Can `{"email":"a@b.c","password":{"$ne":""}}` log in?
- **False positives**: Schema validation already forces the type to string; `mongo-sanitize`/Mongoose `sanitizeFilter` enabled.
- **Fix**:
  ```ts
  const { email, password } = z.object({ email: z.string(), password: z.string() }).parse(req.body);
  mongoose.set('sanitizeFilter', true);
  ```
- **Source**: CWE-943; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-nosql-injection-vulnerabilities; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "NoSQL injection"

### WEB-23 OS command injection · default P0
- **What to look for**: `` exec(`convert ${file}`) ``, `child_process.exec`, `subprocess.run(cmd, shell=True)`, `os.system`, `Runtime.exec(String)`, `exec.Command("sh","-c",x)`, PHP `shell_exec`/backticks; ffmpeg/ImageMagick/git/pdf tool wrappers.
- **How to confirm**: File names/arguments containing `;id`, `$(id)`, or argument injection starting with `-` (`--output=/etc/...`).
- **False positives**: Argument-array form with a fixed first argument and `--` before user values.
- **Fix**:
  ```ts
  execFile('convert', ['--', inPath, outPath]);          // no shell
  ```
  ```python
  subprocess.run(["convert", "--", in_path, out_path], check=True)
  ```
- **Source**: CWE-78; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Command injection"

### WEB-24 Server-side template injection (SSTI) · default P0
- **What to look for**: User input used as the **template source**: `render_template_string(user_input)`, `Template(user).render()`, `ejs.render(userStr)`, `Handlebars.compile(userStr)`, `pug.render`, Thymeleaf view names from the user (`return "redirect:"+x` / `__${x}__`), Twig/Blade string compilation; "user-defined email template" features.
- **How to confirm**: Enter `{{7*7}}`, `${7*7}`, `<%= 7*7 %>` and see whether the output is 49.
- **False positives**: User input is passed only as a template **variable**.
- **Fix**: Keep templates fixed and pass user values as context; when users need custom templates, use logic-less templates (Mustache) or a sandbox (Jinja2 `SandboxedEnvironment`).
- **Source**: CWE-1336; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-template-injection-vulnerabilities

### WEB-25 Dynamic code execution · default P0
- **What to look for**: `eval`, `new Function`, `vm.runInContext` (`vm` is not a sandbox), `setTimeout(string)`, `require(userPath)`/`import(userPath)`, Python `eval/exec`, `pickle` (see WEB-41), PHP `eval`/`preg_replace /e`/`assert(string)`, SpEL/OGNL/MVEL expression parsing of user input; "formula/rule engine" features.
- **How to confirm**: Trace whether the argument comes from the request or a database field users can write.
- **False positives**: The argument is a code constant.
- **Fix**: Use an allowlisted expression parser (e.g. `expr-eval` restricted mode, `ast.literal_eval`, SpEL `SimpleEvaluationContext`); or switch to a data-driven rule table.
- **Source**: CWE-94, CWE-917; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "Eval injection"

### WEB-26 LDAP / XPath injection · default P1
- **What to look for**: `(&(uid=${user})(userPassword=${pw}))` concatenation; enterprise AD login integrations; XPath `//user[name='${x}']`.
- **How to confirm**: Does input `*)(uid=*))(|(uid=*` bypass the check?
- **False positives**: The library's escaping function is already used (`ldap.filter.escape_filter_chars`, Spring LDAP `LdapEncoder.filterEncode`).
- **Fix**: Apply RFC 4515 escaping to filter values; log in with a bind instead of comparing passwords in a filter.
- **Source**: CWE-90, CWE-643; OWASP ASVS 5.0 V1

### WEB-27 XXE: XML parser allows external entities · default P1
- **What to look for**: Default configuration of Java `DocumentBuilderFactory`/`SAXParserFactory`/`XMLInputFactory`; Python `lxml.etree.fromstring(..., resolve_entities=True)`; missing PHP `libxml_disable_entity_loader` (older versions); SAML, SVG, DOCX/XLSX upload parsing, SOAP.
- **How to confirm**: Submit XML containing `<!ENTITY x SYSTEM "file:///etc/passwd">`.
- **False positives**: Python `defusedxml`; Go `encoding/xml` (does not resolve external entities).
- **Fix**:
  ```java
  dbf.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
  ```
- **Source**: CWE-611; anthropics/claude-code-security-review@0c6a49f1 .claude/commands/security-review.md "XXE injection"

### WEB-28 Prototype pollution (JS) · default P2 (P1 when a reachable gadget exists, such as template engine options/an `isAdmin` check)
- **What to look for**: Hand-written `deepMerge(target, req.body)`, old `lodash.merge/set/defaultsDeep`, recursive `Object.assign`, `obj[a][b] = v` with user-supplied paths.
- **How to confirm**: After `{"__proto__":{"isAdmin":true}}`, do new objects carry `isAdmin`?
- **False positives**: Fixed-field objects after schema validation; `Object.create(null)` containers.
- **Fix**: Reject `__proto__`/`constructor`/`prototype` keys; use `Map`; upgrade lodash to ≥ 4.17.21.
- **Source**: CWE-1321; cloudflare/security-audit-skill@c1c8a8c1 CLIENT-SIDE.md "Prototype pollution and gadget chain"
