# Inventory, sharding and coverage

Used by sec-audit Step 0.5, Step 1, Step 3 and Step 3b. Every audit records file and entry-point coverage; an audit whose scope is larger than one review can read is split into shards, each reviewed by its own set of perspective sub-agents against one shared threat model. The script is [coverage.py](../../sec-core/scripts/coverage.py) (run it with `python3 <path of that file> ...`).

## Limits
| Setting | Default | Flag |
|---|---|---|
| No sharding up to | 15,000 non-blank lines in scope | |
| Lines per shard | at most 15,000, cut along module and directory boundaries | |
| Lines one sub-agent reads in full (a read group) | 6,000 | `--read-max N` |
| Files cut into slices | above 3,000 non-blank lines | `--file-max N` |
| Shards | at most 6 | `--max-shards N` |
| Perspective sub-agents | at most 6 per shard and 24 per audit; thorough mode doubles both | `--max-agents N` (per audit) |
| Coverage threshold | every entry point reviewed, and read files hold ≥ 95% of in-scope lines | `--coverage-threshold P` |
| Backfill rounds | at most 2 | |

Reconnaissance, Step 3b and backfill sub-agents do not count toward the perspective caps.

Why read groups: a sub-agent reads about 6,000 lines closely. When every perspective is given its whole shard, each re-reads the same entry points and leaves the large service files `entry-only`. Giving each line one owner who reads it in full, and letting the others trace into it, covers the shard in one pass with the same number of sub-agents.

`inventory` prints the perspective budget per audited shard (`agentsPerShard` in `inventory.json`) and warns when it falls below 3. Below that, perspectives are merged so far that one sub-agent covers access control, injection and authentication together, and recall drops even when coverage is met. Raise `--max-agents` to about 4 per audited shard (cost grows with it), or audit fewer shards per run and split the project across runs.

## 1. Inventory (Step 0.5)
First delete any `security-audit/coverage/` directory left by an earlier audit, so its returns cannot count toward this one; keep this audit's directory across its own backfill rounds. Then run `coverage.py inventory <project root> --scope <scope paths> --exclude <excluded paths> --out security-audit/coverage --max-shards <N>`. It lists every in-scope source file with its non-blank line count, leaves out tests, vendored, generated and minified files (counted per reason in `leftOut`), does not walk dependency, build-output and hidden directories (each listed in `skippedDirs`), and writes `security-audit/coverage/inventory.json`.
- Check `leftOut`, `skippedDirs` and the shard paths. When something left out or skipped is in fact shipped code (a `generated/` directory edited by hand, a `src/bin/` or `.well-known/` handler, a `vendor/` fork the project maintains), rerun with the same `--scope` and `--exclude` plus that path in `--include`; when a directory in the inventory is someone else's code copied in, add it to `--exclude`. Write the final `leftOut` counts, the skipped directories and any change to the internal report.
- One shard: the whole scope is shard `S1`; the slices, read groups and coverage returns below still apply.
- Several shards: the plan in `inventory.json` is the starting point. Move a directory between shards when it belongs with another (a controller and its service in different shards); keep each shard within the line limit. `sharedContext` lists directories named like shared code (auth, common, middleware, config): each stays in the shard that owns it and is also given to every other shard as read-only context.
- **More shards than the cap** (`overCap`): shards are ranked by risk (entry-point markers plus security-sensitive paths, summed over the shard). When someone can answer, show the plan (shards, lines, risk rank, the ones that would be left out, and perspectives per shard) and ask whether to raise `--max-shards` (with `--max-agents`) or which shards to audit, rerun `inventory` with `--select <shard ids>` (or the new limits), then continue. When perspectives per shard would fall below 3, say so in the question. When no one can answer (a headless or benchmark run), audit the selected shards; the report counts the files of every unselected shard as `not-selected` (in `uncovered`, never on the backfill list), judges `met` on the selected shards only, sets `allShardsAudited: false`, and both reports name those shards under "Limitations" as not audited. Never describe an unaudited shard as having no issues.
- **Configuration groups.** `inventory` keeps CI, build and deployment files (pipelines, Gradle builds and version catalogs, `.xcconfig`/`.entitlements`, Fastlane, Dockerfiles, Terraform, Firebase rules, …; not `project.pbxproj`, whose signing and build settings are traced from it when the `.xcconfig` files lack them; not under test, fixture or vendored directories), including those in hidden directories such as `.github`, in their own read group per shard (`S2-C1`, `config: true`). These groups are read in full at both scan levels, because they carry release, signing and secret decisions (field audits missed keystore-decoding PR builds, orphan pipeline templates and release-only switches when focused left them out). Configuration files of an unselected shard (over the cap) move to the configuration group of the highest-risk selected shard (`configFrom`), so they are audited whatever the shard plan. The deployment and supply-chain perspective owns them (the access-control perspective when there is none), in addition to the one code group it may own.
- **Slices and read groups.** A file above `--file-max` non-blank lines is cut into slices of about equal size, each ending just before a definition (with its doc comment) starts, named `<path>#L<start>-<end>` and listed under the file's `slices`. Each shard's files and slices are packed in path order into `readGroups` of at most `--read-max` lines (`S2-R1`, `S2-R2`, …). `inventory` warns when a shard has more read groups than the perspective budget gives it; raise `--max-agents` to the figure it prints rather than letting one perspective own two groups.
- Write the shard plan (id, paths, lines, risk rank, selected, read groups) into the internal report appendix.

## 1a. Scan levels (Step 0.5)
Reading a big scope in full costs a lot, so the user chooses between two levels. Both run the same audit (threat model, perspectives, Step 3b, verification, PoCs, reports) over **every** audited shard and review **every** entry point; they differ only in how much is read line by line. `inventory` without `--level` prints both (`levels` in inventory.json) with the key shards, the lines read in full and traced, perspectives, sub-agents and a cost range with the share of full; the cost is a rough model fitted on two bench runs (about ±40%).

| | focused | full |
|---|---|---|
| Key shards (read in full) | the highest-risk shards until they hold `--focus-risk` percent (default 70) of the risk score; the user may change them (`--focus <shard ids>`) | every shard |
| Other shards | traced from every entry point in them, not read line by line; their units are `entry-only` | — |
| Perspectives | up to 6 on a key shard; up to 3 on a traced shard (the six merged into three: access control and authentication; injection, parsing and browser; business logic, protocol and deployment) | up to 6 per shard |
| Read-group owners | the key shards' groups only (`fullRead: true`) | every group |
| Coverage `met` | every entry point reviewed, and the key shards' lines at the threshold | every entry point reviewed, and all audited lines at the threshold |
| Backfill | the key shards only | up to two rounds |
| Step 3b | as full | critic, fresh-eyes sweep, and the tracer when sharded |

Focused keeps the breadth of the audit (no shard is skipped, no entry point unreviewed) and spends line-by-line reading where the risk is.

With no one to answer: `full` up to 15,000 lines (`--single-max`), `focused` above, with the recommended key shards. With one shard, focused and full are the same audit. Record the level in `scope.level` of findings.json (coverage.py also writes it to `coverage.level`); both reports state it, the client report in its Executive Summary and Scope (render_report.py does this from `coverage.level` and the shards' `key` flags).

## 2. Shared threat model (Step 1)
With one shard the main agent does Step 1 itself. With several, dispatch one read-only reconnaissance sub-agent per shard (in parallel) that returns, for its shard only: entry points with the principal that reaches each, sinks, trust boundaries it crosses, and design assumptions with their enforcement line. The main agent reads the README, docs, deployment and configuration files and the shared-context directories itself, then merges the returns into **one** threat model: assets, principals, default access mode, stated trust model and invariants are written once for the whole project.

Number the entry points `E1`, `E2`, … in `threatModel.entryPoints`, one id at the start of each line (`"E12 POST /api/orders (user) — orders/controller.py:40"`). This list is the denominator of entry-point coverage: a line without an id counts as never reviewed. It lists the entry points of the audited shards only, and every perspective brief carries the ids of the entry points in its shard.

## 3. Perspectives per shard (Step 3)
For each shard, choose the perspectives that have attack surface in that shard's code (a shard with no routes and no state changes may need only one or two), at most 6, and assign items as Step 3 says. Write the item assignment table once per shard.

**Give every read group one owner.** Assign each of the shard's `readGroups` to exactly one perspective, the one whose items concern most of that code: routes, controllers, guards and middleware → access control or authentication; services and domain rules that change money, balances, quotas or state → business logic and funds; parsers, renderers, query builders, uploads → injection and parsing; deployment, configuration and pipelines → deployment and supply chain. A perspective owns at most one code group (plus a configuration group, above); when a shard has more groups than perspectives, add a second sub-agent for the perspective with the most surface rather than doubling a group's owner. The owner reads every unit of its group in full and returns it `read`. The other perspectives read only what their traces reach and return those units `entry-only`; they do not re-read a group they do not own. Write a **read-group assignment table** per shard (group, units, lines, owner) into the internal report appendix.

**Second reading (smart-contract domains).** One reader per line leaves the code that moves value read once, and two runs of the same audit then miss different issues in it. When the audit has a smart-contract domain, pick per audited shard the one or two code groups that hold the most value writes (the funds/accounting write table rows and the invariants that touch funds; break ties by `risk`), and give each a **second reader**: a perspective other than the owner whose items also concern that code (for a group owned by funds flow, state and upgrade or oracle and price; for one owned by permissions, funds flow). The second reader reads the group in full against its own items, as if it owned it, and still owns its own group; no sub-agent is added. Its brief names it on a line of its own, `Read in full (second reading): S1-R2 — <units>`, and its coverage return lists the group in `"secondRead": ["S1-R2"]`, so coverage.py records it as a second reading rather than as an owner reading outside its group. Candidates it finds in the group are its own, not hand-offs. Write the choice (groups, owners, second readers, the reason each group was chosen) into the shard plan appendix. Skip it for a group whose second reader would then own more than 12,000 lines in all, and say so.

**Hand-offs.** An owner reads code that other perspectives also care about. While reading, it notes anything that matches another perspective's concern (a missing ownership check seen by the funds owner, an unchecked amount seen by the access-control owner) as a candidate tagged `hand-off: <perspective>`, with location and one line; it does not trace it. Hand-off candidates join the ledger like any other, and the main agent gives each to the named perspective's items in Step 4. Caps and merging: sec-audit Step 3.

Each perspective brief adds:
- the units of the read group it owns (paths and slice ranges, from `readGroups`), to read in full, or none; and the units of any group it reads as second reader;
- the shard's file list from `inventory.json` (paths only) and the shared-context directories, read-only, to trace into;
- the whole threat model and the entry-point ids that fall in the shard;
- the instruction to read code outside the shard only to follow a call, and to report a candidate there under the file where the flaw is;
- a **coverage return** at the end of its final message, a JSON block in this form:
  ```json
  {"agent": "S2-access-control", "shard": "S2", "owns": ["S2-R1"],
   "secondRead": [],
   "files": {"<path>": "read" | "entry-only" | "not-read"},
   "entryPoints": {"E12": "reviewed" | "not-reviewed"},
   "items": {"WEB-11": "candidate" | "clear" | "not-reached"},
   "candidates": {"1": "src/a.ts:42 one line", "2": "…"}}
  ```
  `candidates` lists every candidate in the report, hand-offs included, under the number it has there (`{}` when there are none). The main agent's ledger cites each as `<agent>#<n>`, and check_report.py fails on one with no outcome, so a candidate missing from this list is one that can be lost. Every sub-agent that can return candidates sends this block, the Step 3b, backfill and extra-hunt ones too, and each has its own `agent` name (the second `--thorough` set as well).
  Before dispatch, the main agent writes the item assignment table to `security-audit/coverage/items.json` (`{"<agent>": ["WEB-11", …]}`), so an item a perspective leaves out of its return still counts as unconcluded. `items` gives every checklist item the brief assigned: `candidate` (it returned one), `clear` (checked on its code, nothing found) or `not-reached`. Verdicts count per perspective: one perspective's `clear` does not cover the same item left open by another. A backfill or extra-hunt sub-agent that concludes another perspective's items adds `"for": "<that agent>"` to its return. `coverage.py report` lists each item a perspective did not conclude (`items.notReached`, as `ID (agent)`) and the returns without verdicts; the main agent sends each unconcluded item to the Step 3b extra hunting round.
  Keys are file paths, or slice ids (`<path>#L<start>-<end>`) for a sliced file; a path stands for every slice of its file. `read` means the whole unit was read and checked against the assigned items; `entry-only` means only the functions on traced paths were read. `owns` lists the read groups the brief gave this perspective (`[]` when none). Every unit of the owned group gets a status; a unit outside it is `entry-only` at most, since the owner reads it in full; every entry-point id in the shard gets one. `coverage.py report` lists groups with no owner or two owners and the lines each perspective marked `read` outside its groups; the internal report gives these numbers, and a perspective that re-read another group is told so when it is re-dispatched.

The main agent writes the owner into each perspective's brief before dispatch, one line per perspective: `Read in full (you own it): S2-R1 — <units>`, or `Read in full: none; trace into the shard`. A brief that lists the groups without naming the owner is not enough: every perspective then reads every group.

The main agent saves each block as `security-audit/coverage/returns/<agent>.json`. A sub-agent whose return is missing or malformed is asked once to resend only the block; if it still does not, its files count as not read. Single-shard audits do the same with shard `S1`.

## 4. Key-flow tracer (Step 3b)
Sharded audits only: a third Step 3b sub-agent, dispatched with the coverage critic and the fresh-eyes sweep. Shards cut flows in half; this sub-agent follows the flows that cross them. With one shard no flow crosses a boundary, so no tracer runs and the coverage critic checks that each key flow below was covered (refs/critic-wildcard.md). It gets the threat model, the shard plan and every perspective's candidate list, and traces each of these from its entry points to its sinks, across shard boundaries:
- authentication and sessions: where an identity is established, where it is read, and every service or module that trusts a value set elsewhere (headers, claims, internal APIs, message fields);
- tenant and object ownership: where the owner or tenant is checked, and every other module that reads or writes the same objects (exports, search, jobs, importers, internal APIs);
- funds and accounting: every module that changes a balance, a price, a share or a counter, and whether both sides of each change use the same basis;
- secrets and credentials: where they are created, stored, logged, passed on, rotated and revoked;
- privilege changes: role, permission and membership writes, and every cache or token that keeps the old value.

It returns candidates in the perspective format, one line per flow traced ("held" or the candidate), and its own coverage return: its `candidates`, and any file it read in full.

## 5. Coverage report and backfill (Step 3b)
Run `coverage.py report security-audit --threshold <P> --round 0` twice: once when the perspectives have returned, before the Step 3b sub-agents are dispatched (so the coverage critic gets `coverage/summary.json`), and again when the Step 3b sub-agents have returned (so the key-flow tracer's and the sweep's returns count). Backfill is decided on the second run. It merges the returns (best status per file), computes line-weighted file coverage (on the audited shards, and on the whole scope) and entry-point coverage, lists what falls short grouped by directory, writes `coverage/summary.json`, and puts `coverage` and `scope.sharded` into `findings/_meta.json` (create `_meta.json` first with the threat model, so entry points are counted).

When coverage is not met, run a backfill round: dispatch one sub-agent per entry of `backfillGroups` in `summary.json` (units not yet read, packed in path order into at most `--read-max` lines each; never more). Give each the items of the perspective that owned those units (from the read-group assignment table), the same brief, the threat model, and the same coverage return plus `"round": <n>` so the report can tell first-pass reading from backfill. A backfill sub-agent also produces the appendix rows for its units that the owner would have written: authorization-matrix rows for entry points in them, funds/accounting write-table rows for writes in them, sibling-diff rows for variant pairs in them; the main agent adds these rows to the shard's tables. A backfill that returns no rows for units holding entry points or writes is incomplete; dispatch it once more before counting its units as read. Their candidates join the ledger. Rerun the report with `--round 1`, and once more with `--round 2` if needed. After round 2, or earlier when coverage is met, stop: whatever is still short stays in `coverage.uncovered`, is listed under "Limitations" in both reports, and makes the delivery verdict say the audit is incomplete for those paths.

## 6. Merging across shards (Step 4)
Candidates from all shards go into one ledger, tagged with their shard. Merge as in Step 4: the same root cause, fixed by one change, is one finding even when it shows in several shards (list every location). The chain search in Step 4 runs over the whole ledger, and the key-flow tracer's lines are its first input.

## 7. Reports
- findings.json: `coverage` (from the script) and `scope.sharded`.
- Client report, Scope (rendered by render_report.py from `coverage`): one Coverage line (files read and lines read as a percentage, entry points reviewed, number of shards, number of files not covered); when coverage is not met, list the directories not covered under Limitations. When backfill ran, Limitations also gives `files.firstPassPct` and the share of lines read in full only by backfill (`backfillOnlyLines`); describe the uncovered files from `coverage.uncovered` as they are (whole files read only along traced paths), not as parts of other files.
- Internal report appendix: shard plan, file coverage table (each file's status and who read it, from `summary.json` `fileTable`; for more than 300 files, list directories with their counts and the files not read in full), entry-point coverage, backfill rounds (with `firstPassPct` and `backfillOnlyLines`), key-flow tracer.
