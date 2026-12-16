# Coverage critic, wildcard hunt and Medium sweep

Used by sec-audit Step 3b, after the perspective sub-agents return and before verification. Three passes run as **two** fresh sub-agents that did not take part in the perspectives, in parallel, read-only: the **coverage critic**, and one **fresh-eyes sweep** that does the wildcard hunt and then the Medium sweep. The two sweeps share a sub-agent because neither may see the candidate list (so they do not anchor on what was found) and both read the whole scope; running them apart read the scope twice (bench web-10, web-12: each was 6–8% of the audit's cost). In a sharded audit a third sub-agent, the key-flow tracer ([sharding.md](sharding.md) §4), runs with them; with one shard there is no tracer and the critic checks the key flows (below). None counts toward the perspective sub-agent caps. Without sub-agents, the main agent does the passes itself, in this order, after finishing all perspectives.

## Coverage critic
Goal: find what the perspectives did not look at, and challenge what they dismissed. Most missed issues in benchmarks were code a reviewer read and then dismissed with a weak reason.

**Give it**: the threat model (entry points, principals, sinks, invariants with enforcement points), the item assignment table, every perspective's candidate list, its "checked, nothing found" line and its `uncovered` list, all dismissals so far with their reasons, the scope, and `security-audit/coverage/summary.json` (files and entry points no sub-agent read, from the coverage returns; see [sharding.md](sharding.md)).

**It returns** four lists, one compact line each:
1. **Uncovered**: entry points, transports, API versions, importers, jobs or consumers no perspective mentioned; invariants no perspective reported on; lifecycle states (deleted, suspended, restored, migrated) nobody tried; sad paths skipped on a security check.
2. **Weak dismissals**: each dismissal of a candidate that came in at P0–P2 whose reason does not meet the Step 4 dismissal rules. Typical weak reasons: "admin or operator controlled" when the threat model's default access mode has no login, or without naming the role and how it is obtained on a default install; a dismissal that ruled out one impact of the item (code execution) but not another (traversal, overwrite, effect on other members); "the framework protects it" without the version and source line; "by design" without a document at the same granularity; "not reachable" without the routing or permission line; a protection cited without checking its failure branch; "already protected" without the call chain showing the protection runs on this attack path and rejects the attacker's whole range (Step 4); "only on non-default config" when the default was not read.
3. **Suspicious silence**: actions on groups, roles and account states (disable, demote, delete, merge) that no perspective traced to their effect on members; error, 404 and validation responses that echo input and nobody checked for output encoding; also items marked "checked, nothing found" where the code the critic can see plainly matches the item's "What to look for".
   Contracts: state variables whose writers were never compared (no guard matrix row); paired operations with no diff row; ids or addresses passed in by any caller that no perspective tied to the protocol's own state; external protocols integrated whose state changes (expiry, pause, freeze, deprecation) nobody followed; owner-only findings rated P3 without reading the stated trust model.
4. **Unfinished candidates**: ledger rows still marked "needs verification", "maybe" or left without an outcome, and candidates dismissed only as "low impact" or "below the reporting floor".
5. **Key flows** (single-shard audits only, where no tracer runs): for each of the five flows in [sharding.md](sharding.md) §4 (authentication and sessions, tenant and object ownership, funds and accounting, secrets and credentials, privilege changes), whether the perspectives' candidates and appendix tables cover it end to end; a flow no one followed from its entry point to its sink goes on the Uncovered list. It names the gap; it does not trace the flow itself.

The main agent re-opens each weak dismissal (it goes back through Step 4 as a candidate) and runs one extra hunting round on the Uncovered and Suspicious silence lists, scoped to the lines on them and nothing else: the entry points, files, states and items each line names, not the shard or the scope. With no lines, there is no extra round. With up to five lines, the main agent checks them itself. With more, one sub-agent gets only those lines, the files they name and the items that apply, and returns candidates in the perspective format and one line per listed gap ("checked: nothing" or the candidate); it does not read beyond what the lines name. The critic's lists and what became of each line go into the internal report appendix ("Coverage critic").

## Fresh-eyes sweep: wildcard hunt, then Medium sweep
One sub-agent, two passes in this order over one reading of the scope. It gets the threat model, the scope, the invariants and the three appendix tables (authorization matrix, sibling diff, write table) as the perspectives left them, but **no candidate list and no item list**. It returns the two passes' outputs separately, so the internal report keeps a wildcard section and a Medium sweep section.

### Wildcard hunt
Goal: find issues no checklist item names. It ignores code the perspectives' appendix tables show was already reviewed for the same concern.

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

### Medium sweep
Goal: find the bounded-loss, liveness and logic issues that perspectives skip while they chase P0/P1. Most missed key issues in benchmarks are Mediums. It uses the same reading as the wildcard hunt; the missing candidate list keeps it from anchoring on what was already found.

For every function in scope that changes state (contracts: every external/public/entry function and message handler; web and backend: every state-changing route, job and consumer), ask four fixed questions and write one line per function:
1. **Boundaries**: what happens at 0, 1, the maximum, an empty list, the first and the last element, the first user and the last user to exit, and when two values are equal? Does any division, loop bound, remainder or minimum split amount break there?
2. **Rounding**: for each division or scaling, which way does it round, and who gains from it, the caller or the protocol? Can a repeated small call collect the difference, and can a last withdrawer be blocked by it?
3. **State machine**: can the function run out of order (before init, after close, pause, expiry or migration, twice, between the steps of a multi-step flow, while a callback or async message is pending)? Does a failed or bounced step leave state half-updated?
4. **Docs vs code**: for each claim the README, docs, NatSpec or comments make about this function (limits, fees, who may call, order of steps, what is refunded), find the line that enforces it. A claim with no enforcing line is a candidate.

It returns candidates in the perspective format (initial severity = the matched item's default, often P2), plus the per-function lines that found nothing, so the critic and the ledger can see what was swept. The sweep ends with one coverage return ([sharding.md](sharding.md) §3) whose `candidates` number those of both passes.
