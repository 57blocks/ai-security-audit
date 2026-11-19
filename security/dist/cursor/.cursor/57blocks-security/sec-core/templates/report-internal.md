# Security Audit Report (internal) · {{project.name}}

> For internal use by the 57blocks project team only. Contains fix code and raw scanner triage; do not send directly to the client.

| Item | Value |
|---|---|
| Scope | {{scope.paths}} (excluded: {{scope.excluded}}) |
| Commit | `{{scope.commit}}` ({{scope.branch}}) |
| Build artifacts | {{contracts only: SHA-256 of each built contract (WASM or bytecode) and the toolchain; deployed hash and match/mismatch when a contract address or ID was given; otherwise omit the row}} |
| Date | {{scope.date}} |
| Domains | {{project.domains}} · Protocol types: {{project.protocolTypes}} |
| Verdict | P0 {{n.P0}} · P1 {{n.P1}} · P2 {{n.P2}} · P3 {{n.P3}} — {{delivery verdict: deliverable / deliverable after fixing P0/P1}} |

## 1. Must fix (P0 / P1)
Sort by severity, then by exploitability. Start with a list of the P0/P1 whose confidence is `needs-verification`: ID, what was traced, and the one fact a person must check (a library's behaviour, a deployment setting). They count toward the verdict until verified. For each:

### {{id}} [{{severity}}] {{title}}
- **Location**: `{{location}}`
- **Category**: {{category}} · {{cwe}} · confidence {{confidence}} · source {{source}}
- **Issue**: {{description}}
- **Exploit path**: {{exploit}}
- **Impact**: {{impact}}
- **PoC**: {{poc}}
- **Fix**: {{recommendation}}
  ```diff
  {{fixDiff}}
  ```
- **Status**: {{status}} {{fixCommit}} {{verification}}
- One-step fix: `sec-fix {{id}}`

## 2. Should fix (P2 / P3)
Same format as above; may be abbreviated.

## 3. Scanner result triage
| Tool | Version | Raw results | Confirmed true | Notes |
|---|---|---|---|---|

## 4. Dismissed suspected issues
| Suspected issue | Location | Reason dismissed |
|---|---|---|

## 5. Threat model summary
- Assets:
- Privileged roles:
- Trust boundaries:
- Entry points (count, and where the full list is; numbered E1, E2, …):
- Coverage: files read / entry-only / not read, share of lines read against the threshold, entry points reviewed, shards, backfill rounds, met or not
- Invariants: one line each with its enforcement point (`file:line` / not found) and the result (held / broken by SEC-xxx)

## 6. Audit appendices
- authorization matrix (entry point × action)
- sibling-function diff table
- funds/accounting write table (when funds are involved)
- design assumption table (whether enforced by code)
- AI projects: agent capability matrix and model-output sink table (sec-ai-llm "Audit perspectives")
- one row per attack pattern of each loaded application or protocol page (applicable / not applicable with reason / SEC-xxx)
- shard plan (sharded audits): shard id, paths, lines, risk rank, selected or not, perspectives dispatched, and what the inventory left out per reason (sec-audit refs/sharding.md)
- file coverage table: each in-scope file's status (read / entry-only / not read) and the sub-agents that read it, from `coverage/summary.json` `fileTable` (over 300 files: one row per directory with counts, plus every file not read in full)
- entry-point coverage: each E id, reviewed or not, and by whom
- backfill rounds: directories dispatched per round and the coverage after each
- key-flow tracer: one line per flow traced across shards, held or the candidate it became
- item assignment table (per shard when sharded; item IDs per perspective; item IDs left out, per reason; counts add up to each pack's total)
- candidate ledger (one row per subagent candidate: perspective, location, description, outcome: SEC-xxx / merged into SEC-xxx / dismissed with reason)
- lifecycle walk of one protected object (sec-audit refs/threat-model.md §4)
- coverage critic: uncovered entry points/invariants/states, weak dismissals, suspicious silence; what became of each line
- wildcard hunt: areas looked at and candidates returned
- variant search: patterns and scope searched per P0/P1, and each hit's outcome
- chain synthesis: pairs considered and why each did or did not chain
- live environment (live mode only): start command, versions, seeded accounts, checks run (contracts: chain id, fork block, what was read and run)
- contracts: guard matrix (state variable × writer × guard, lifted rules, gaps)
- contracts: invariants and fuzzing (each property, SHOULD-HOLD / EXPLORATORY, handler, runs and depth, result, tool versions; Halmos checks with bounds)
- centralization: one row per owner-only power (one finding each), who holds it, the stated trust model it was rated against (quote and file, or "not stated: client to confirm"), and its level

## 7. Knowledge pack gaps
List of findings with `category: NEW`, and which knowledge pack they should be added to.

## 8. Limitations
Directories and files not covered (`coverage.uncovered`, and shards not audited), tools that did not run successfully, assumptions that need human confirmation, perspective merges, safety-system blocks and what they affected, any model change during the audit.
