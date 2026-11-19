# Coverage critic, wildcard hunt and Medium sweep

Used by sec-audit Step 3b, after the perspective sub-agents return and before verification. The fourth Step 3b sub-agent, the key-flow tracer, is described in [sharding.md](sharding.md) §4. All three below run as fresh sub-agents that did not take part in the perspectives, in parallel, read-only. They do not count toward the perspective sub-agent caps. Without sub-agents, the main agent does the three passes itself, in this order, after finishing all perspectives.

## Coverage critic
Goal: find what the perspectives did not look at, and challenge what they dismissed. Most missed issues in benchmarks were code a reviewer read and then dismissed with a weak reason.

**Give it**: the threat model (entry points, principals, sinks, invariants with enforcement points), the item assignment table, every perspective's candidate list, its "checked, nothing found" line and its `uncovered` list, all dismissals so far with their reasons, the scope, and `security-audit/coverage/summary.json` (files and entry points no sub-agent read, from the coverage returns; see [sharding.md](sharding.md)).

**It returns** four lists, one compact line each:
1. **Uncovered**: entry points, transports, API versions, importers, jobs or consumers no perspective mentioned; invariants no perspective reported on; lifecycle states (deleted, suspended, restored, migrated) nobody tried; sad paths skipped on a security check.
2. **Weak dismissals**: each dismissal whose reason does not meet the Step 4 dismissal rules. Typical weak reasons: "admin or operator controlled" when the threat model's default access mode has no login, or without naming the role and how it is obtained on a default install; a dismissal that ruled out one impact of the item (code execution) but not another (traversal, overwrite, effect on other members); "the framework protects it" without the version and source line; "by design" without a document at the same granularity; "not reachable" without the routing or permission line; a protection cited without checking its failure branch; "already protected" without the call chain showing the protection runs on this attack path and rejects the attacker's whole range (Step 4); "only on non-default config" when the default was not read.
3. **Suspicious silence**: actions on groups, roles and account states (disable, demote, delete, merge) that no perspective traced to their effect on members; error, 404 and validation responses that echo input and nobody checked for output encoding; also items marked "checked, nothing found" where the code the critic can see plainly matches the item's "What to look for".
   Contracts: state variables whose writers were never compared (no guard matrix row); paired operations with no diff row; ids or addresses passed in by any caller that no perspective tied to the protocol's own state; external protocols integrated whose state changes (expiry, pause, freeze, deprecation) nobody followed; owner-only findings rated P3 without reading the stated trust model.
4. **Unfinished candidates**: ledger rows still marked "needs verification", "maybe" or left without an outcome, and candidates dismissed only as "low impact" or "below the reporting floor".

The main agent re-opens each weak dismissal (it goes back through Step 4 as a candidate) and sends the uncovered list as one extra hunting round: either a sub-agent with the relevant items, or the main agent itself. The critic's lists and what became of each line go into the internal report appendix ("Coverage critic").

## Wildcard hunt
Goal: find issues no checklist item names. It gets the threat model and scope but **no item list**, and is told to ignore code the perspectives already reported on.

Look at:
- the strangest code: hand-rolled parsers, crypto, path or URL handling, custom serializers, reflection and dynamic dispatch, `eval`-like helpers, regexes on security decisions;
- half-finished features: TODO/FIXME/HACK, `temp`, `legacy`, `old`, `v1`, `debug`, `test` in names on production paths, feature flags, commented-out checks;
- API routes, GraphQL fields and RPC methods the shipped client never calls;
- combinations of features: two harmless features that together break an invariant (import + share, preview + cache, invite + SSO);
- git history when available: reverted or partially applied security fixes, recently added endpoints, commits whose message mentions security, permission or auth (`git log -p -S` on the guard names);
- environment assumptions: behaviour when an env var is missing, on another OS (Windows paths), behind a different proxy, with a different database collation;
- what the tests do not cover: security checks with no test, tests that assert the insecure behaviour.
- contracts: seams between lenses (a rounding error that breaks an invariant, an access gap with an economic payoff, a periphery contract or library that changes core state), deploy and upgrade scripts, callbacks and hooks the protocol receives, and the order of operations inside multicall, flash-loan and unlock callbacks.

It returns candidates in the perspective format, with `category: NEW` when no item fits, plus one line per area it looked at with nothing found.

## Medium sweep
Goal: find the bounded-loss, liveness and logic issues that perspectives skip while they chase P0/P1. Most missed key issues in benchmarks are Mediums. It gets the threat model, the scope, the invariants and the three appendix tables (authorization matrix, sibling diff, write table) as the perspectives left them, but no candidate list, so it does not anchor on what was already found.

For every function in scope that changes state (contracts: every external/public/entry function and message handler; web and backend: every state-changing route, job and consumer), ask four fixed questions and write one line per function:
1. **Boundaries**: what happens at 0, 1, the maximum, an empty list, the first and the last element, the first user and the last user to exit, and when two values are equal? Does any division, loop bound, remainder or minimum split amount break there?
2. **Rounding**: for each division or scaling, which way does it round, and who gains from it, the caller or the protocol? Can a repeated small call collect the difference, and can a last withdrawer be blocked by it?
3. **State machine**: can the function run out of order (before init, after close, pause, expiry or migration, twice, between the steps of a multi-step flow, while a callback or async message is pending)? Does a failed or bounced step leave state half-updated?
4. **Docs vs code**: for each claim the README, docs, NatSpec or comments make about this function (limits, fees, who may call, order of steps, what is refunded), find the line that enforces it. A claim with no enforcing line is a candidate.

It returns candidates in the perspective format (initial severity = the matched item's default, often P2), plus the per-function lines that found nothing, so the critic and the ledger can see what was swept.
