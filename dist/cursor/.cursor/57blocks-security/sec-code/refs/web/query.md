# Card web/query: values are bound, identifiers come from an allowlist, filters are built by the server

**Use when** writing or changing SQL, an ORM call, a query builder, a raw query, a MongoDB/NoSQL filter, a search, filter, sort or pagination parameter, an LDAP/XPath/Cypher query, or a feature where users write filter expressions (jq, JSONPath, XPath).

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Every value is a bound parameter.** Use placeholders (`$1`, `?`, `%s`, `:name`, `#{}`) or the ORM's parameterizing API. String building into raw APIs is never allowed, even for "trusted" or numeric values: `$queryRawUnsafe`, `sequelize.query`, `knex.raw`, TypeORM `.where(`...${x}`)`, SQLAlchemy `text(f"…")`, Django `raw()`/`extra()`/`cursor.execute(f"…")`, JPA `createNativeQuery`/`createQuery` with `+`, MyBatis `${}`, GORM `Where(fmt.Sprintf…)`, Laravel `whereRaw("… $x")`/`DB::raw`. (WEB-20)
2. **Values read back from the database are bound too** (second-order): a stored name, tag or filter is still user input. (WEB-20)
3. **Identifiers come from a server-side map.** Sort column, sort direction, selected columns, table, group-by and JSON path names are looked up in a fixed map from public names to SQL fragments; an unknown key falls back to the default or returns 400. In JS check the key with `Object.hasOwn(MAP, key)` or use a `Map`, because `MAP["constructor"]` is not `undefined`. `LIMIT`/`OFFSET` are bound integers with a cap. (WEB-21, WEB-54)
4. **IN lists are parameterized and bounded.** Expand one placeholder per element or bind an array (`= ANY($1)` in Postgres, `whereIn`, `__in`); cap the list length; an empty list returns an empty result without running `IN ()`. The access condition still applies to every element: `WHERE id = ANY($1) AND tenant_id = $2`. (WEB-20, WEB-06)
5. **LIKE and regex search escape the user text.** Escape `\`, `%` and `_` and bind the pattern (`ILIKE $1 ESCAPE '\'`); for Mongo `$regex` or `new RegExp`, escape with `_.escapeRegExp` / `re.escape` or use a text index. Search only columns the caller may read. (WEB-89, WEB-96)
6. **NoSQL filters get scalars only.** Parse each field to its type before building the filter so `{"$ne": null}` or `?a[$gt]=` cannot become an operator; enable `mongoose.set('sanitizeFilter', true)`; never put input into `$where`, `$function`, `$accumulator` or `mapReduce`. (WEB-22, NODE-04)
7. **Request dicts never become ORM filters, includes or orderings.** No `filter(**request.GET)`, `Q(**data)`, `where: req.body.where`, `include: req.query.include`, `find({ where: req.body })`, `where($request->all())`, `->with($request->input('include'))`. Build the filter from an allowlist that maps each public filter name to one field and lookup (`status` → `status = ?`, `created_after` → `created_at >= ?`), per role. Relation traversal (`owner__password__startswith`, nested Prisma `where`) is never reachable from input. (WEB-106, PY-17)
8. **Filterable and sortable fields are fields the caller can read.** Hidden columns (`password_hash`, tokens, emails of others, private notes) are not in the filter, sort or search maps, so results cannot be used as an oracle. Counts, facets, totals and pagination metadata run on the already-scoped query. Unique-constraint violations on private data return a generic error. (WEB-89)
9. **The access scope is part of the query,** not a post-filter, for reads, updates, deletes, counts and exports (see `web/access.md`). (WEB-02, WEB-03)
10. **Other query languages bind or escape too.** Cypher `$param` with a parameter map, Gremlin bytecode traversals, LDAP filter values with RFC 4515 escaping (`escape_filter_chars`, `LdapEncoder.filterEncode`) and login by bind, XPath with variables. (WEB-20, WEB-26)
11. **User-written expressions run in a restricted language.** If users save jq/JSONPath/XPath/CEL filters, parse them and reject dangerous built-ins (jq `env`, `$ENV`, `input`, `inputs`, `import`, `include`; XPath 3 `doc`, `unparsed-text`, `environment-variable`), use XPath 1.0 or a function allowlist, and `jsonpath-plus` with `eval: false`. (WEB-104)
12. **Database errors never reach the client.** Return a generic 400/500; log the SQL error server-side. (WEB-43)

## Template
```text
SORT    = { "newest": "created_at DESC", "title": "title ASC" }        # public name → SQL fragment
FILTERS = { "status": ("status", "="), "created_after": ("created_at", ">=") }

list(req):
  actor  = req.principal
  q      = parse(req.query)                              # web/input: types, lengths, limit ≤ 100
  order  = SORT[q.sort] if hasOwn(SORT, q.sort) else SORT["newest"]     # 3
  where  = ["tenant_id = ?"]; args = [actor.tenant_id]   # 9  scope first
  for name, value in q.filters:                          # 7  only known names
    if name not in FILTERS: return 400
    col, op = FILTERS[name]; where += [col + " " + op + " ?"]; args += [value]
  if q.text: where += ["title ILIKE ? ESCAPE '\\'"]; args += ["%" + escapeLike(q.text) + "%"]   # 5
  sql = "SELECT <explicit columns> FROM docs WHERE " + join(where, " AND ") + " ORDER BY " + order + " LIMIT ?"
  run(sql, args + [q.limit])                             # 1  only fixed fragments are concatenated
```
Only constants from the code are ever concatenated; everything from the request goes through `args`.

## Wrong vs right
```ts
// Wrong: value, pattern and identifier interpolated into the SQL text
const rows = await pool.query(
  `SELECT * FROM docs WHERE owner_id = ${actor.id} AND title LIKE '%${q}%' ORDER BY ${req.query.sort}`);

// Right: bound values, escaped pattern, sort from an own-key map, capped limit
const SORT = { newest: "created_at DESC", title: "title ASC" } as const;
const key = String(req.query.sort ?? "newest");
const order = Object.hasOwn(SORT, key) ? SORT[key as keyof typeof SORT] : SORT.newest;
const pattern = "%" + q.replace(/[\\%_]/g, "\\$&") + "%";
const { rows } = await pool.query(
  `SELECT id, title, created_at FROM docs
   WHERE tenant_id = $1 AND owner_id = $2 AND title ILIKE $3 ESCAPE '\\'
   ORDER BY ${order} LIMIT $4`,
  [actor.tenantId, actor.id, pattern, Math.min(limit, 100)]);
```

## Negative tests to write
- A text parameter of `' OR '1'='1`, `1; DROP TABLE x--` and `\` returns no extra rows and no 500.
- `sort=(CASE WHEN 1=1 THEN id END)`, `sort=id;--`, `sort=constructor`, `sort=__proto__` → default order or 400, never a SQL error.
- Search for `%` and `_` matches only titles that literally contain them.
- JSON body `{"email":"a@b.c","password":{"$ne":""}}` and query `?status[$ne]=x` → 400, not a match.
- A filter on a hidden or related field (`owner__password__startswith=a`, `where[author][email][contains]=@`, `include=secrets`) → 400; result counts never differ by the hidden value.
- An IN list with another tenant's ids returns only the caller's rows; an empty list returns `[]`; a list over the cap → 400.

Framework specifics (Prisma, TypeORM, Sequelize, SQLAlchemy, Django ORM, JPA/MyBatis, GORM, Eloquent): your `fw-*` file, section "query".
