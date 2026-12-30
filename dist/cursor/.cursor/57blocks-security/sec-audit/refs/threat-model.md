# Threat model, invariants and sad paths

Used by sec-audit Step 1. The output goes into `threatModel` in findings.json and into every perspective brief, so sub-agents hunt against the same model instead of rebuilding it.

## 1. Inventory
Write these short lists:
- **Assets**: funds, user data by sensitivity, credentials and secrets, compute or paid quotas, the integrity of things other people trust (signed documents, audit logs, releases).
- **Principals**: anonymous visitor, each user role, each tenant/organization role, delegated admin, operator/admin, service accounts, third parties that call in (IdP, payment provider, webhooks, federated servers, message producers), and the AI agent if there is one. Say how each is created on a default install (self-signup, invite, SSO just-in-time, proxy header, seeded).
- **Default access mode**: on a default install, is login required at all? Is there a password-less, single-user or setup mode, and is it on by default? Who counts as "admin" or "operator" in that mode (often: anyone who can reach the port)? Write it as one line with the config key and its default (`file:line`). Every "only an admin/operator can set this" judgement in the audit is read against this line.
- **Stated trust model** (contracts, and any project whose docs rank roles): for each privileged role (owner, admin, guardian, curator, strategist, keeper, relayer, market or pool creator), what the README, audit or contest scope, docs or NatSpec say it may and may not do, quoted with `file:line`; "not stated" when silent. Read the brief first (sec-audit `--brief`), then the README, docs and NatSpec. The centralization rule in [severity.md](../../sec-core/severity.md) is applied against this line. When nothing states it, write "not stated"; owner powers that can move or freeze user funds are then listed first in the centralization appendix as assumptions the client must confirm (severity.md funds rules).
- **Security features and the adversary each one stops**: list every protective feature in scope (encryption at rest, password hashing, 2FA/MFA and recovery codes, WebAuthn, rate limits and lockouts, CSRF tokens, signatures and nonces, allowlist/whitelist or KYC phases, timelocks and multisig, pausing, sandboxing, audit logs, deny lists) and, for each, the adversary it exists to stop and what that adversary already holds: encryption at rest → someone who reads or writes the database or a backup; 2FA → someone with the password, or with a stolen session for the disable/enroll flows; a lockout → someone guessing online; a whitelist phase → an account that is not on the list; a timelock → a compromised admin key; a signature → anyone who saw an earlier signed message. Within that feature, that adversary is in scope: "the attacker would already need database access" does not dismiss a finding against the encryption, and "they already have the password" does not dismiss one against the 2FA. Then check the feature against that adversary: can they turn it off, downgrade it (plaintext accepted, weaker algorithm, a format flag they control), move protected values between users or rows, or bypass it through another path? Write one line per feature: feature, adversary and what they hold, enforcement point (`file:line`), result.
- **Entry points**: routes, server actions, GraphQL operations, gRPC methods, WebSocket messages, queue consumers, scheduled jobs, webhooks, CLI commands, file importers, contract functions. One line each with the principal that can reach it.
- **Sinks**: where data turns into action: SQL and query languages, shell, templates, HTML, file paths, outbound requests, deserializers, reflection, payments, emails, config writes, privilege changes.

## 2. Invariants
An invariant is a sentence that must stay true for every input and every order of operations. Write 5–20 for this project, specific enough to test:
- "A user reads only documents of tenants they are a member of, through every path (API, search, export, share link, feed)."
- "Only the owner or an admin changes `owner` and sharing fields."
- "A disabled account cannot act through any credential issued before it was disabled."
- "The amount charged equals the server-side price × quantity at the time of payment."
- "Files are read and written only under `DATA_ROOT`, after resolving links."
- "Each reset token works once, for one account, within 30 minutes."

For each invariant, write where the code enforces it (`file:line`) or "not found". An invariant without an enforcement point is a candidate issue now. Every perspective receives the list and reports, per invariant it touched, a path that breaks it or "held on the paths I checked".

## 3. Sad paths
Every trace through a check or a state change is tried against these inputs and conditions before it is called safe:
- empty, null, missing, zero, negative, maximum, overflow, NaN, very long, wrong type (array or object where a string was expected)
- duplicate, repeated, replayed, reordered, concurrent (20 at once)
- different encoding, case, Unicode form, trailing dot or slash, path separators, `..`, symlinks
- stale, expired, revoked, suspended, deleted and restored, partially migrated, legacy rows with null owner or tenant
- dependency down, timeout, exception, partial failure and rollback, default configuration, missing environment variable
- the other door: another API version, another transport, another role, another tenant, the admin panel, the importer, the background job

## 4. Lifecycle walk
Pick one protected object (a document, an order, an account) and follow it: create → share → cache, index, feed, export, backup → import or restore → change owner or permissions → suspend, delete → restore. At each step ask whether the owner, tenant and visibility conditions are still applied, and whether a copy survives the change. Write the walk into the audit-trail appendix.
