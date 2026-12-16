# report-text.json — the words of both reports

The reports are rendered, not written by hand. [render_report.py](../scripts/render_report.py) builds `report-client.md`, `report-client.html`, `report-internal.md` and `report-internal.html` from `findings.json` and `security-audit/report-text.json`. The script lays out the pages and writes everything it can count or copy: the header, the severity counts (found, fixed, acknowledged, open, of which unverified), each finding's proof (verified by test / on a running instance / traced in code / needs verification, from `confidence` and `pocKind`), the highest-priority list, the scan level (from `coverage.level`, in the Executive Summary and Scope), the scope and coverage lines, the limitations it can derive (files not read line by line, the share read only in backfill, shards not audited, tools that did not run, findings outside the stated scope, findings that need verification), every finding section and the hardening table, the severity definitions and the disclaimer, and on the internal side every finding with its diff, the scanner triage table, the dismissed table, the threat-model lists, the coverage figures and the knowledge-pack gaps.

You write only the words below, in the project language (sec-core "Output language"). Text fields are plain text: the script escapes them for Markdown and HTML, so `<id>`, `|` and `*` print as written. Inside text, use `` `code` `` for paths, identifiers and values and `**bold**` sparingly; nothing else (no headings, tables, lists or HTML in a text field: use blocks). A blank line starts a new paragraph.

```json
{
  "client": {
    "detail": "summary",
    "share": [],
    "summary": "…",
    "systemOverview": "…",
    "scope": ["…"],
    "limitations": ["…"],
    "findings": {
      "SEC-001": {"category": "…", "title": "…", "description": "…", "impact": "…", "exploit": "…", "recommendation": "…"}
    },
    "centralization": [{"role": "…", "power": "…", "impact": "…", "mitigation": "…"}],
    "invariantTests": [ blocks ]
  },
  "internal": {
    "verdict": "…",
    "verify": {"SEC-004": "…"},
    "threatModel": [ blocks ],
    "appendices": [{"kind": "authz-matrix", "title": "…", "blocks": [ blocks ]}],
    "gaps": {"SEC-072": "…"},
    "limitations": ["…"]
  }
}
```

Blocks are `{"text": "…"}`, `{"bullets": ["…", "…"]}`, `{"table": {"columns": ["…"], "rows": [["…", "…"]]}}` or `{"code": "…", "lang": "diff"}`. Table cells are text fields; a cell may hold several lines.

## Client report

The client report is formal and factual: no internal discussion, fix diffs or raw scanner output, and nothing from the audit's own machinery. No checklist item ids (WEB-12, EVM-07) or `NEW`, no invariant tags (I5), no temporary C ids, sub-agent or shard-agent ids, and no review history ("re-review adds …"); fold what a later pass added into the text. [check_report.py](../scripts/check_report.py) enforces this on the rendered file.

- `detail` (optional): `"full"` puts every finding in the client report. Absent or `"summary"` (the default) gives counts by severity and category and no per-finding details, so nothing reaches a client that a person has not chosen to share (field audit: a full client report could not be sent without manual filtering).
- `share` (optional): SEC ids whose full section appears in a summary client report. Only the user adds ids here.
- `summary`: two to four sentences: what was assessed, what was found, the overall judgement (where the risk concentrates, what is sound), and the current status. If any Critical/High finding is `needs-verification`, say how many and that they are traced in code but not yet proven by a test. When a safety system blocked any step, say that the assessment is incomplete and name every stop in one sentence.
- `systemOverview`: assets, privileged roles and their permissions, external dependencies (oracles, bridges, third-party APIs, LLM providers).
- `scope` (optional): extra Scope bullets. Contracts: the SHA-256 of each built contract and whether it matches the deployed code when addresses were given.
- `limitations`: what the script cannot know: steps or review areas blocked by a safety system and what they affected, code that could not be built, perspective merges that matter to the client. Do not repeat what the script lists.
- `findings`: one entry per finding that gets its own section (every P0–P2, and each P3 with an exploit path). Each finding's location table shows only its first location, so put the most useful one first in `location`.
  - `category` (required): the kind of issue in a few plain words: Access control, Authentication, Payments and refunds, Data exposure, Injection, Denial of service, Concurrency, Deployment configuration, Dependencies. Never the checklist item id.
  - `description`: the finding's description as plain prose for the client. Keep the broken rule, every entry point and the trigger condition; drop the (a)/(b)/(c) labels and invariant tags. Omitted → the findings.json text is used, and the checker will reject any internal wording in it.
  - `title`, `impact`, `exploit`, `recommendation` (optional): client wording when the findings.json text is too internal. `exploit` is a step description, never a ready-to-use payload.
  - For a P3 in the hardening table, an entry with `recommendation` (one sentence) and optionally `title` is enough.
  - When the text cites another finding, cite it by SEC id and check the cited title is the one meant.
- `centralization`: one row per privileged power the trust model leaves to a role (rated P3 by the centralization rule): role, power, what a compromised or malicious holder could do, mitigation (timelock, multisig, cap). Empty when there is none.
- `invariantTests` (contracts only): the properties checked by invariant fuzzing that held, with runs and depth, so they can be kept in CI; say that fuzzing found no counterexample and does not prove the property.

## Internal report

- `verdict` (optional): replaces the default ("deliver after fixing the open P0/P1 findings" when any is open, else "deliverable"), for example when the audit is incomplete.
- `verify`: for each P0/P1 at `needs-verification`, the one fact a person must check (a library's behaviour, a deployment setting).
- `threatModel`: the invariants, one line each with its enforcement point (`file:line` or not found) and the result (held / broken by SEC-xxx); anything else the threat-model lists do not show.
- `gaps`: for each finding with `category: NEW`, the knowledge pack it should be added to.
- `limitations`: assumptions that need human confirmation, perspective merges, safety-system blocks and what they affected, and the stop count ("at least N stops seen", "the model may have changed after this stop"; never "same model throughout"). The script adds the coverage, shard and tool lines.
- `appendices`: one entry per appendix, in this order, each `{"kind": "…", "title": "…", "blocks": [ … ]}`, with tables where the content is tabular. An appendix that does not apply to this project is still listed, as `{"kind": "…", "title": "…", "notApplicable": "<reason>"}`. [check_report.py](../scripts/check_report.py) rejects a report missing a required kind; "required" below says when.

  | kind | Contents | Required |
  |---|---|---|
  | `authz-matrix` | authorization matrix (entry point × action) | always |
  | `sibling-diff` | sibling-function diff table | always |
  | `write-table` | funds/accounting and state write table | always (`notApplicable` when nothing holds funds or counters) |
  | `design-assumptions` | design assumption table (whether enforced by code) | always |
  | `ai-capability` | agent capability matrix (sec-ai-llm "Audit perspectives") | domain `ai-llm` |
  | `ai-sinks` | model-output sink table | domain `ai-llm` |
  | `page-patterns` | one row per attack pattern of each loaded application or protocol page (applicable / not applicable with reason / SEC-xxx) | when a page was loaded |
  | `shard-plan` | shard id, paths, lines, risk rank, selected or not, perspectives dispatched, what the inventory left out per reason | sharded audits |
  | `read-groups` | per shard, each read group (units, lines) and its owner; files cut into slices; the ownership figures from `coverage.ownership`; hand-off candidates and what became of each | always |
  | `file-coverage` | each file's status and the sub-agents that read it, from `coverage/summary.json` `fileTable` (over 300 files: one row per directory with counts, plus every file not read in full) | always |
  | `entry-coverage` | each E id, reviewed or not, and by whom | always |
  | `backfill` | backfill groups per round (units, lines, owning perspective's items), the appendix rows each returned, coverage after each | when backfill ran |
  | `key-flow-tracer` | one line per flow traced, held or the candidate it became | sharded audits (with one shard the critic's key-flow lines go under `coverage-critic`) |
  | `item-assignment` | item IDs per perspective and per shard; IDs left out, per reason; counts add up to each pack's total | always |
  | `candidate-ledger` | one row per sub-agent candidate: perspective, location, description, outcome (SEC-xxx / merged into SEC-xxx / dismissed with reason); a row may show its C id beside the SEC id | always |
  | `dismissal-review` | each P0–P2 dismissal or merge reviewed: stands (with the line) or reopen, and what became of each reopen | always |
  | `poc-review` | one row per P0/P1 PoC: SEC id, success criterion, result, verdict | any P0/P1 |
  | `lifecycle-walk` | lifecycle walk of one protected object (sec-audit refs/threat-model.md §4) | always |
  | `coverage-critic` | uncovered entry points/invariants/states, weak dismissals, suspicious silence; what became of each line | always |
  | `wildcard-hunt` | areas looked at and candidates returned (the fresh-eyes sweep's first pass) | always |
  | `medium-sweep` | one line per state-changing function, and the candidates (the fresh-eyes sweep's second pass) | always |
  | `extra-hunt` | the critic's lines sent to the extra hunting round, who checked them (main agent or sub-agent), and the outcome of each | when the critic listed any |
  | `variant-search` | patterns and scope searched per P0/P1, and each hit's outcome | any P0/P1 |
  | `chain-synthesis` | pairs considered and why each did or did not chain | always |
  | `centralization` | one row per owner-only power: who holds it, the stated trust model it was rated against (quote and file, or "not stated: client to confirm"), its level | always |
  | `live-environment` | start command, versions, seeded accounts, checks run (contracts: chain id, fork block) | live mode |
  | `guard-matrix` | state variable × writer × guard, lifted rules, gaps | contract domains |
  | `invariants-fuzzing` | each property, SHOULD-HOLD / EXPLORATORY, handler, runs and depth, result, tool versions; Halmos checks with bounds | contract domains |
  | `non-security` | reliability, correctness and code-style observations that are not security findings (severity.md), one line each with location | optional |
  | `build-artifacts` | SHA-256 of each built contract and the toolchain; deployed hash and match/mismatch when an address was given | contract domains |
