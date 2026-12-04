---
paths:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte}"
  - "**/*.py"
  - "**/*.{java,kt}"
  - "**/*.go"
  - "**/*.php"
  - "**/*.rb"
  - "**/*.cs"
  - "**/*.{sql,graphql,proto}"
---
# 57blocks trigger table: web and API code
When what you are building matches a signal, do the must-do.

| Signal | Must-do | Ref |
|---|---|---|
| Users choose or change a unique identifier (handle, username, slug, org name, email) | NFKC-normalize and case-fold, reject control/format characters, then check uniqueness, reserved names and length on that canonical form; store it under a unique index | WEB-99, WEB-86 · web/input#10 |
| An upload is limited to certain file types | Decide the type from the content (magic bytes) against an allowlist and serve with that type; never trust the extension or client Content-Type | WEB-39 · web/files#2 |
| Server fetches a URL a user or tenant influences | Block every non-public address including IPv6 forms that embed IPv4 (`::ffff:0:0/96`, `::/96`, `64:ff9b::/96`, `2002::/16`); check the resolved IP inside the connect hook; re-check each redirect hop | WEB-37 · web/outbound#5 |
| Webhook or callback grants value (payment, credit, fulfilment) | Verify the signature over the raw body with a timestamp tolerance, dedupe by event id in the same transaction, and reconcile status and amount with the stored order; a reversal (refund, return, chargeback) takes the value back, also when it arrives before the original event | WEB-50, WEB-51, WEB-94 · web/money#8, web/money#9, web/money#12 |
| Code verifies JWTs (sessions, SSO, issuer with several audiences) | Pin the algorithm; require `exp`, `iss` and `aud` to be present and match this service | WEB-11 · web/auth#6 |
| Login, reset, invite or signup responds about an account | Same status, body and timing whether or not the account exists | WEB-18 · web/auth#2 |

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Only when you cannot do a line without help, read the one card section (`sec-code`) or pack item it cites, not the whole file.
