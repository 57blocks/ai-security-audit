# Inventory, sharding and coverage

Used by sec-audit Step 0.5, Step 1, Step 3 and Step 3b. Every audit records file and entry-point coverage; an audit whose scope is larger than one review can read is split into shards, each reviewed by its own set of perspective sub-agents against one shared threat model. The script is [coverage.py](../../sec-core/scripts/coverage.py) (run it with `python3 <path of that file> ...`).

## Limits
| Setting | Default | Flag |
|---|---|---|
| No sharding up to | 15,000 non-blank lines in scope | |
| Lines per shard | at most 15,000, cut along module and directory boundaries | |
| Shards | at most 6 | `--max-shards N` |
| Perspective sub-agents | at most 6 per shard and 24 per audit; thorough mode doubles both | `--max-agents N` (per audit) |
| Coverage threshold | every entry point reviewed, and read files hold ≥ 95% of in-scope lines | `--coverage-threshold P` |
| Backfill rounds | at most 2 | |

Reconnaissance, Step 3b and backfill sub-agents do not count toward the perspective caps.

`inventory` prints the perspective budget per audited shard (`agentsPerShard` in `inventory.json`) and warns when it falls below 3. Below that, perspectives are merged so far that one sub-agent covers access control, injection and authentication together, and recall drops even when coverage is met. Raise `--max-agents` to about 4 per audited shard (cost grows with it), or audit fewer shards per run and split the project across runs.

## 1. Inventory (Step 0.5)
First delete any `security-audit/coverage/` directory left by an earlier audit, so its returns cannot count toward this one; keep this audit's directory across its own backfill rounds. Then run `coverage.py inventory <project root> --scope <scope paths> --exclude <excluded paths> --out security-audit/coverage --max-shards <N>`. It lists every in-scope source file with its non-blank line count, leaves out tests, vendored, generated and minified files (counted per reason in `leftOut`), does not walk dependency, build-output and hidden directories (each listed in `skippedDirs`), and writes `security-audit/coverage/inventory.json`.
- Check `leftOut`, `skippedDirs` and the shard paths. When something left out or skipped is in fact shipped code (a `generated/` directory edited by hand, a `src/bin/` or `.well-known/` handler, a `vendor/` fork the project maintains), rerun with the same `--scope` and `--exclude` plus that path in `--include`; when a directory in the inventory is someone else's code copied in, add it to `--exclude`. Write the final `leftOut` counts, the skipped directories and any change to the internal report.
- One shard: the audit runs as before, with the coverage returns below.
- Several shards: the plan in `inventory.json` is the starting point. Move a directory between shards when it belongs with another (a controller and its service in different shards); keep each shard within the line limit. `sharedContext` lists directories named like shared code (auth, common, middleware, config): each stays in the shard that owns it and is also given to every other shard as read-only context.
- **More shards than the cap** (`overCap`): shards are ranked by risk (entry-point markers plus security-sensitive paths, summed over the shard). When someone can answer, show the plan (shards, lines, risk rank, the ones that would be left out, and perspectives per shard) and ask whether to raise `--max-shards` (with `--max-agents`) or which shards to audit, rerun `inventory` with `--select <shard ids>` (or the new limits), then continue. When perspectives per shard would fall below 3, say so in the question. When no one can answer (a headless or benchmark run), audit the selected shards; the report counts the files of every unselected shard as `not-selected` (in `uncovered`, never on the backfill list), judges `met` on the selected shards only, sets `allShardsAudited: false`, and both reports name those shards under "Limitations" as not audited. Never describe an unaudited shard as having no issues.
- Write the shard plan (id, paths, lines, risk rank, selected) into the internal report appendix.

## 2. Shared threat model (Step 1)
With one shard the main agent does Step 1 itself. With several, dispatch one read-only reconnaissance sub-agent per shard (in parallel) that returns, for its shard only: entry points with the principal that reaches each, sinks, trust boundaries it crosses, and design assumptions with their enforcement line. The main agent reads the README, docs, deployment and configuration files and the shared-context directories itself, then merges the returns into **one** threat model: assets, principals, default access mode, stated trust model and invariants are written once for the whole project.

Number the entry points `E1`, `E2`, … in `threatModel.entryPoints`, one id at the start of each line (`"E12 POST /api/orders (user) — orders/controller.py:40"`). This list is the denominator of entry-point coverage: a line without an id counts as never reviewed. It lists the entry points of the audited shards only, and every perspective brief carries the ids of the entry points in its shard.

## 3. Perspectives per shard (Step 3)
For each shard, choose the perspectives that have attack surface in that shard's code (a shard with no routes and no state changes may need only one or two), at most 6, and assign items as Step 3 says. Write the item assignment table once per shard. When the total over all shards is above `--max-agents` (default 24), merge perspectives within the shards with the least surface first, and list the merges, and the resulting perspectives per shard, under "Limitations".

Each perspective brief adds:
- the shard's file list from `inventory.json` (paths only) and the shared-context directories, read-only;
- the whole threat model and the entry-point ids that fall in the shard;
- the instruction to read code outside the shard only to follow a call, and to report a candidate there under the file where the flaw is;
- a **coverage return** at the end of its final message, a JSON block in this form:
  ```json
  {"agent": "S2-access-control", "shard": "S2",
   "files": {"<path>": "read" | "entry-only" | "not-read"},
   "entryPoints": {"E12": "reviewed" | "not-reviewed"}}
  ```
  `read` means the whole file was read and checked against the assigned items; `entry-only` means only the functions on traced paths were read. Every file in the shard's list gets a status, and every entry-point id in the shard gets one.

The main agent saves each block as `security-audit/coverage/returns/<agent>.json`. A sub-agent whose return is missing or malformed is asked once to resend only the block; if it still does not, its files count as not read. Single-shard audits do the same with shard `S1`.

## 4. Key-flow tracer (Step 3b)
A fourth Step 3b sub-agent, dispatched with the other three. Shards cut flows in half; this sub-agent follows the flows that cross them. It gets the threat model, the shard plan and every perspective's candidate list, and traces each of these from its entry points to its sinks, across shard boundaries:
- authentication and sessions: where an identity is established, where it is read, and every service or module that trusts a value set elsewhere (headers, claims, internal APIs, message fields);
- tenant and object ownership: where the owner or tenant is checked, and every other module that reads or writes the same objects (exports, search, jobs, importers, internal APIs);
- funds and accounting: every module that changes a balance, a price, a share or a counter, and whether both sides of each change use the same basis;
- secrets and credentials: where they are created, stored, logged, passed on, rotated and revoked;
- privilege changes: role, permission and membership writes, and every cache or token that keeps the old value.

It returns candidates in the perspective format, one line per flow traced ("held" or the candidate), and its own coverage return for any file it read in full.

## 5. Coverage report and backfill (Step 3b)
Run `coverage.py report security-audit --threshold <P> --round 0` twice: once when the perspectives have returned, before the Step 3b sub-agents are dispatched (so the coverage critic gets `coverage/summary.json`), and again when the Step 3b sub-agents have returned (so the key-flow tracer's return counts). Backfill is decided on the second run. It merges the returns (best status per file), computes line-weighted file coverage (on the audited shards, and on the whole scope) and entry-point coverage, lists what falls short grouped by directory, writes `coverage/summary.json`, and puts `coverage` and `scope.sharded` into `findings/_meta.json` (create `_meta.json` first with the threat model, so entry points are counted).

When coverage is not met, run a backfill round: dispatch sub-agents over the listed directories (largest first, about one shard's worth of lines each) with the items of the perspectives that own those files, the same brief and the same coverage return. Their candidates join the ledger. Rerun the report with `--round 1`, and once more with `--round 2` if needed. After round 2, or earlier when coverage is met, stop: whatever is still short stays in `coverage.uncovered`, is listed under "Limitations" in both reports, and makes the delivery verdict say the audit is incomplete for those paths.

The coverage critic gets `coverage/summary.json` instead of relying on each perspective's `uncovered` line alone.

## 6. Merging across shards (Step 4)
Candidates from all shards go into one ledger, tagged with their shard. The merge rule is unchanged: the same root cause, fixed by one change, is one finding even when it shows in several shards (list every location). The chain search in Step 4 runs over the whole ledger, and the key-flow tracer's lines are its first input.

## 7. Reports
- findings.json: `coverage` (from the script) and `scope.sharded`.
- Client report, Scope: one Coverage line (files read and lines read as a percentage, entry points reviewed, number of shards, number of files not covered); when coverage is not met, list the directories not covered under Limitations.
- Internal report appendix: shard plan, file coverage table (each file's status and who read it, from `summary.json` `fileTable`; for more than 300 files, list directories with their counts and the files not read in full), entry-point coverage, backfill rounds, key-flow tracer.
