# Card web/input: parse every request into an explicit shape before using it

**Use when** a handler reads a request body, query string, path parameter, form, multipart field, header or cookie value; when adding or changing a DTO, schema, serializer or form request; and whenever request data is written into a model, merged into an object, compared in a guard or used as a number, size, limit or enum.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **One input schema per action.** Each create/update/action endpoint parses its input with its own schema that lists exactly the fields this caller's permission covers. A model-wide allowlist (`$fillable`, one shared `UpdateUserDto`) is not enough when a narrower action (profile edit, invite accept) reuses it. (WEB-04)
2. **Server-owned fields are never in an input schema.** `id`, `owner_id`, `tenant_id`, `role`, `status`, `is_verified`, `balance`, `price`, `created_at`, file paths and integration ids are set by server code from the session, the database or the state machine. (WEB-04, WEB-01, WEB-48)
3. **Unknown fields are rejected or stripped,** including nested objects and arrays: zod `.strict()`, Pydantic `extra="forbid"`, NestJS `ValidationPipe({ whitelist: true, forbidNonWhitelisted: true })`, Laravel `$request->validated()` / `only([...])`. Nested writes (`connect`, nested `create`, relation ids) are explicit schema fields, never passthrough objects. (WEB-04, WEB-109, NODE-09)
4. **Types are strict at the boundary.** A field declared as string, boolean or integer rejects arrays, objects, numeric strings and `"true"`; query parsers that turn `a[]=1` or `a[k]=v` into arrays/objects must not reach a string field. Guards compare with `===` / `is True` on the parsed value, never on truthiness. Duplicate keys in security-relevant parameters are rejected. (WEB-101, WEB-67, PHP-16)
5. **Every string has a maximum length, every array a maximum item count, every number a lower and upper bound.** Add the format where one exists (UUID, email, ISO date, enum). Pagination `limit` is capped (e.g. 100) and `offset`/`page` are non-negative integers. The request body size is capped at the parser. (WEB-54, WEB-95, WEB-53)
6. **Numbers are finite, integral where they count things, and in range.** Reject `NaN`, `Infinity`, `-0`, exponent forms and values above `Number.MAX_SAFE_INTEGER` (JS); quantities and counts are integers ≥ 1 (or ≥ 0 where zero is meaningful) with a business upper bound; amounts are integer minor units or decimals, never floats. Parse query-string numbers with a digit pattern (`^\d{1,9}$`): `Number("")` is `0` and `parseInt("12abc")` is `12`. Arithmetic on bounded inputs that feeds a size or quota check uses checked or big-integer math. (WEB-53, WEB-48)
7. **Enums are closed lists.** `type`, `sort`, `status`, `plan`, `currency` and similar fields accept only listed values; an unknown value is a 400, never a fallthrough to a default branch that does more. (WEB-21, WEB-101)
8. **Security constraints live in the handler or service too.** A role, owner, tenant or amount bound enforced only in a route schema, OpenAPI validator or JSON Schema is re-checked on the value the service actually uses. The handler uses the parsed result and does not re-read `req.body`, `request.json()` or a different source (`req.query` vs `req.body`) afterwards. PUT and PATCH validate the same way. Unexpected `Content-Type` returns 415. (WEB-129, NODE-19)
9. **No user-controlled keys into objects (JS).** Never deep-merge, `Object.assign`, `lodash.set/merge` or `obj[key] = v` with request-supplied keys or paths; reject `__proto__`, `constructor` and `prototype` keys; use `Map` or `Object.create(null)` for user-keyed dictionaries; look up user-supplied keys with `Object.hasOwn`. (WEB-28, NODE-14)
10. **Identifiers are canonicalized once.** Usernames, emails, slugs and org names are normalized (NFKC, case-folded, trimmed, control and format characters rejected) before the uniqueness check, stored in that canonical form and protected by a unique index on that column (scoped by tenant). Emails accept only `local@domain` without quotes, `%`, `,` or CR/LF. (WEB-99, WEB-86)
11. **Validators parse, then compare exactly.** Regexes are fully anchored (`fullmatch`, `\A…\z`, `^…$` without the `m` flag) with escaped dots and no nested quantifiers; reject invalid input instead of stripping parts of it; allowlists over denylists. (WEB-105, WEB-96)
12. **Validate the form that is used.** When input is decoded, unescaped, YAML/JSON-parsed or normalized later, validate the final value, not the submitted one; reject YAML merge keys (`<<`), anchors and tags in user YAML. (WEB-101, WEB-105)

## Template
```text
Schema UpdateProfile (strict, unknown keys → 400):
  display_name : string, trim, 1..80
  locale       : enum["en","fr","de"]
  bio          : string, 0..2000, optional
  # no id, owner, tenant, role, status, price, path fields: the server sets those

handler(req):
  actor = req.principal
  input = UpdateProfile.parse(req.body)            # 1 3 4 5 7  typed, bounded, closed
  ...business checks on input (owner, quota, amount) in the service   # 8
  Users.scopedTo(actor).update(actor.id, input)    # 2  only the parsed fields
```
For list endpoints the same applies to the query string: `limit` int 1..100 default 20, `cursor`/`offset` int ≥ 0, `sort` enum, `q` string ≤ 200. Reuse the project's validation library and error format.

## Wrong vs right
```ts
// Wrong: the whole body goes to the model (role, tenantId, isVerified ride along); qty can be -5, 1.5 or "1e9"
await db.user.update({ where: { id: req.params.id }, data: req.body });
const qty = Number(req.body.qty);

// Right: per-action schema, unknown keys rejected, bounded integer, target from the session
const UpdateProfile = z.object({
  displayName: z.string().trim().min(1).max(80),
  locale: z.enum(["en", "fr", "de"]),
}).strict();
const data = UpdateProfile.parse(req.body);
await db.user.update({ where: { id: req.user.id }, data });
const qty = z.number().int().min(1).max(100).parse(req.body.qty);
```

## Negative tests to write
- Body with an extra privileged field (`"role":"admin"`, `"tenantId":"<other>"`, `"isVerified":true`, `"price":1`) → 400 (or ignored), and the stored row is unchanged.
- Each typed field with the wrong type: array, object, `"true"`, `null`, `{"$ne":""}` → 400.
- Each numeric field with `-1`, `0`, `1.5`, `1e309`, `"NaN"`, `9007199254740993` and max+1 → 400; `limit=1000000` → capped or 400.
- Strings at max+1 length and arrays at max+1 items → 400; a body over the size cap → 413.
- `{"__proto__":{"isAdmin":true}}` and `{"constructor":{"prototype":{"isAdmin":true}}}` → rejected, and `({}).isAdmin` is still `undefined` afterwards.
- Register `Admin`, `ａdmin`, `admin ` next to an existing `admin` → conflict.
- The same out-of-range value sent with `Content-Type: application/json; x=y` or `text/plain` → 415 or 400, never accepted.

Amounts, prices and balances: also `web/money.md`. Framework specifics (NestJS pipes, Pydantic/DRF serializers, Spring binders, Laravel form requests): your `fw-*` file, section "input".
