# Method: parser differentials

Use together with [SKILL.md](../SKILL.md), perspective 2. A parser differential is two pieces of code that read the same input differently: the check decides on one reading, the action uses the other. Items WEB-99–103 and WEB-129 describe the classes; this page is the procedure.

## Procedure
1. **List the security decisions on structured strings**: authorization by path or route, host and URL allowlists, file-scope checks, email or username uniqueness and domain rules, content-type or schema validation, signature checks on documents.
2. **For each decision, name both parsers**: the one that decides and the one that acts later. Typical pairs are below. If you cannot name the second parser, read on until you find where the value is used.
3. **Feed the disagreement inputs** from the table to both, in a unit test or a local request, and compare what each sees. A difference that changes the decision is a finding under the matching item; record pairs that agree in the appendix.

| Decision | Parser that decides | Parser that acts | Inputs where they disagree |
|---|---|---|---|
| Route authorization | security filter, middleware matcher, `access_control` | router, static file handler, servlet container | `;param`, `..;/`, `%2e`, `%2f`, double encoding, trailing `/`, case, `.json`/`.rsc` suffix, `//`, HEAD vs GET, `X-HTTP-Method-Override`, `X-Original-URL` |
| URL allowlist (SSRF, redirect, CORS) | `new URL`, `urlparse`, regex, `startsWith` | HTTP client, browser, redirect follower | `\`, `@`, userinfo, `#`, `%2f`, IDNA/punycode, trailing dot, IPv6 and IPv4-mapped forms, decimal/octal IPs, scheme-relative `//`, redirects |
| File scope | `path.resolve`/`normalize` + prefix check | `open`, archive extractor, `glob`, OS | symlinks and hardlinks, `\` on Windows, trailing dots and spaces, `::$DATA`, `[`/`*` glob characters, prefix without `/` boundary, case-insensitive filesystems |
| Identity uniqueness | application check before save | database collation, IdP, mail server | Unicode NFC/NFKC, case folding (`ß`, Turkish `İ`), homoglyphs, column truncation, trailing spaces, quoted and `%`/`,` local parts |
| Body and schema validation | framework schema, validator | handler, ORM | malformed `Content-Type`, duplicate JSON keys, arrays where strings were expected, `__proto__`, type coercion, YAML merge keys and tags |
| Document signatures | signature verifier | application reading fields | XML signature wrapping, comments in canonicalization, JSON-LD `@graph`/embedded objects, fields outside the signed part |

## What to write
For each pair: the decision (`file:line`), both parsers, the inputs tried, and whether they agreed. A disagreement is reported under the item of the decision it bypasses (WEB-102 for route authorization, WEB-100 for URLs, WEB-103 for files, WEB-99 for identity, WEB-129 for schemas, WEB-75/74 for signatures).
