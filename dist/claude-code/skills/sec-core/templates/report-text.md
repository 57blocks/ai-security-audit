# report-text.json — the words of the report and the audit trail

The report is rendered, not written by hand. [render_report.py](../scripts/render_report.py) builds `report.md` and `report.html`, the one report to deliver, and `audit-trail/appendices.md`, the audit's working records, from `findings.json` and `security-audit/report-text.json`. The script lays out the pages and writes everything it can count or copy: the header, the severity counts (found, fixed, acknowledged, open, of which unverified), each finding's proof (verified by test / on a running instance / traced in code / needs verification, from `confidence` and `pocKind`), the fix-first list, the scan level (from `coverage.level`, in the Summary and Scope), the scope and coverage lines, the limitations it can derive (files not read line by line, the share read only in backfill, shards not audited, tools that did not run, findings outside the stated scope, findings that need verification), the finding sections, the Low table, the severity definitions and the disclaimer; and in the audit trail the scanner triage table, the dismissed table, the threat-model lists, the coverage figures, the knowledge-pack gaps and each finding's item, confidence, source and severity rationale.

**What the report holds.** Most readers fix only the Critical and High findings, so the report gives those in full and keeps the rest short:

| Level | In the report |
|---|---|
| P0 / P1 | a full section, as detailed as findings.json: severity, proof, status, category, every location; description, impact, exploit scenario, proof, recommendation, the fix diff from `fixDiff`, why this severity, CVSS, resolution |
| P2 | one short paragraph: title, location, category, status; what goes wrong in one or two sentences (`brief`); the fix in one sentence |
| P3 | one table row: title, location, one-sentence recommendation, status |

The full record of every finding stays in `findings.json`; `sec-fix` works from it.

**Layout of a Critical or High finding.** Each field (description, impact, exploit scenario, proof, recommendation, why this severity) gets its own small heading over an indented body. The script cuts the text: line breaks are kept, lines starting `- ` or `1.` become lists, and a block of code or tool output (a diff, indented lines, `$ ` commands, `[PASS]` lines) becomes a code block; in text without line breaks, an inline `(a) … (b) …` run that opens the text or follows a sentence end, colon or semicolon becomes a bulleted list, `1) … 2) …` a numbered list, `First, … Second, …` inside an item a nested list, and a sentence opening with a short label (`Preconditions:`, `Result:`, `前提：`) a paragraph with the label in bold; long text is split into paragraphs of a few sentences. Write P0/P1 text in findings.json with that in mind: a step list for the exploit, a labelled line for preconditions and result.

You write only the words below, in the project language (sec-core "Output language"). Text fields are plain text: the script escapes them for Markdown and HTML, so `<id>`, `|` and `*` print as written. Inside text, use `` `code` `` for paths, identifiers and values and `**bold**` sparingly; nothing else (no headings, tables, lists or HTML in a text field: use blocks). A blank line starts a new paragraph.

```json
{
  "summary": "…",
  "systemOverview": "…",
  "scope": ["…"],
  "limitations": ["…"],
  "verify": {"SEC-004": "…"},
  "findings": {
    "SEC-001": {"category": "…", "title": "…", "description": "…", "impact": "…", "exploit": "…", "poc": "…", "recommendation": "…"},
    "SEC-009": {"category": "…", "title": "…", "brief": "…", "recommendation": "…"},
    "SEC-020": {"title": "…", "recommendation": "…"}
  },
  "centralization": [{"role": "…", "power": "…", "impact": "…", "mitigation": "…"}],
  "invariantTests": [ blocks ],
  "verdict": "…",
  "trail": {
    "threatModel": [ blocks ],
    "appendices": [{"kind": "authz-matrix", "title": "…", "blocks": [ blocks ]}],
    "gaps": {"SEC-072": "…"},
    "notes": ["…"]
  }
}
```

Blocks are `{"text": "…"}`, `{"bullets": ["…", "…"]}`, `{"table": {"columns": ["…"], "rows": [["…", "…"]]}}` or `{"code": "…", "lang": "diff"}`. Table cells are text fields; a cell may hold several lines. A report-text.json written before the single report (`client` and `internal` objects) is still read: `client` gives the report fields and `internal` the trail.

## The report

The report goes to whoever fixes the code, inside or outside the team, so it is formal and factual: no internal discussion or raw scanner output, and nothing from the audit's own machinery. No checklist item ids (WEB-12, EVM-07) or `NEW`, no invariant tags (I5), no temporary C ids, sub-agent or shard-agent ids, and no review history ("re-review adds …"); fold what a later pass added into the text. [check_report.py](../scripts/check_report.py) enforces this on the rendered file, so text copied from findings.json (a P0/P1 description, a P2 description the brief is cut from) must be free of them too, or be given here in other words.

- `summary`: two to four sentences: what was assessed, what was found, the overall judgement (where the risk concentrates, what is sound), and the current status. If any Critical/High finding is `needs-verification`, say how many and that they are traced in code but not yet proven by a test. When a safety system blocked any step, say that the assessment is incomplete and name every stop in one sentence.
- `systemOverview`: assets, privileged roles and their permissions, external dependencies (oracles, bridges, third-party APIs, LLM providers).
- `scope` (optional): extra Scope bullets. Contracts: the SHA-256 of each built contract and whether it matches the deployed code when addresses were given.
- `limitations`: what the script cannot know and the reader must: steps or review areas blocked by a safety system and what they affected, code that could not be built, perspective merges that matter to the reader. Do not repeat what the script lists.
- `verify`: for each P0/P1 at `needs-verification`, the one fact to confirm (a library's behaviour, a deployment setting). Shown in the report above the Critical and High findings, and in the tickets.
- `findings`: one entry per finding.
  - `category` (required for every P0–P2): the kind of issue in a few plain words: Access control, Authentication, Payments and refunds, Data exposure, Injection, Denial of service, Concurrency, Deployment configuration, Dependencies. Never the checklist item id.
  - P0/P1 are given **in full**: the report shows the findings.json `description`, `impact`, `exploit`, `poc`, `recommendation` and `severityRationale` (without its `[SEV-…]` tags) as they are. Give a field here only to replace audit-internal phrasing (checklist ids, (a)/(b)/(c) labels, invariant tags, sub-agent names) with plain prose, and keep every detail: each entry point, condition, amount, step and code reference. Never shorten it: check_report.py rejects a P0/P1 field here that is much shorter than the findings.json text. `title` (optional) likewise. `exploit` is a step description, never a ready-to-use payload. Each finding's location table shows only its first location, so put the most useful one first in `location`; the others follow under the description.
  - P2: `brief`, one or two sentences: what goes wrong and when. Omitted → the opening sentences of the description, cut at about 360 characters, which rarely reads well; write it. `recommendation`: the fix in one sentence (omitted → the opening of the findings.json recommendation).
  - P3: `recommendation` in one sentence and optionally `title`.
  - When the text cites another finding, cite it by SEC id and check the cited title is the one meant.
- `centralization`: one row per privileged power the trust model leaves to a role (rated P3 by the centralization rule): role, power, what a compromised or malicious holder could do, mitigation (timelock, multisig, cap). Shown under the Low findings; empty when there is none.
- `invariantTests` (contracts only): the properties checked by invariant fuzzing that held, with runs and depth, so they can be kept in CI; say that fuzzing found no counterexample and does not prove the property.
- `language` (optional): the report's language when the reader needs another than the project language (sec-core "Output language"); the audit trail stays in the project language. Write the report fields in it.
- `verdict` (optional): shown in the audit trail; replaces the default ("deliver after fixing the open P0/P1 findings" when any is open, else "deliverable"), for example when the audit is incomplete.

## The audit trail (`trail`)

- `threatModel`: the invariants, one line each with its enforcement point (`file:line` or not found) and the result (held / broken by SEC-xxx); anything else the threat-model lists do not show.
- `gaps`: for each finding with `category: NEW`, the knowledge pack it should be added to.
- `notes`: assumptions that need human confirmation, perspective merges, safety-system blocks and what they affected, and the stop count ("at least N stops seen", "the model may have changed after this stop"; never "same model throughout"), sessions used. The script adds the coverage, shard and tool lines. What the reader must know goes in `limitations` too.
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
  | `change-map` | one row per changed hunk: file and lines, function, what changed, perspective that read it, callers and callees checked, unchanged readers of new types or optional inputs checked, outcome (sec-audit refs/change-mode.md §4) | change audits (`scope.changes`) |
  | `live-environment` | start command, versions, seeded accounts, checks run (contracts: chain id, fork block) | live mode |
  | `guard-matrix` | state variable × writer × guard, lifted rules, gaps | contract domains |
  | `invariants-fuzzing` | each property, SHOULD-HOLD / EXPLORATORY, handler, runs and depth, result, tool versions; Halmos checks with bounds | contract domains |
  | `non-security` | reliability, correctness and code-style observations that are not security findings (severity.md), one line each with location | optional |
  | `build-artifacts` | SHA-256 of each built contract and the toolchain; deployed hash and match/mismatch when an address was given | contract domains |
