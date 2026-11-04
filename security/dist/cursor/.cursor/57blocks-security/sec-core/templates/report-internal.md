# Security Audit Report (internal) · {{project.name}}

> For internal use by the 57blocks project team only. Contains fix code and raw scanner triage; do not send directly to the client.

| Item | Value |
|---|---|
| Scope | {{scope.paths}} (excluded: {{scope.excluded}}) |
| Commit | `{{scope.commit}}` ({{scope.branch}}) |
| Date | {{scope.date}} |
| Domains | {{project.domains}} · Protocol types: {{project.protocolTypes}} |
| Verdict | P0 {{n.P0}} · P1 {{n.P1}} · P2 {{n.P2}} · P3 {{n.P3}} — {{delivery verdict: deliverable / deliverable after fixing P0/P1}} |

## 1. Must fix (P0 / P1)
Sort by severity, then by exploitability. For each:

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

## 6. Audit appendices
- authorization matrix (entry point × action)
- sibling-function diff table
- funds/accounting write table (when funds are involved)
- design assumption table (whether enforced by code)
- AI projects: agent capability matrix and model-output sink table (sec-ai-llm "Audit perspectives")
- one row per attack pattern of each loaded application or protocol page (applicable / not applicable with reason / SEC-xxx)
- item assignment table (item IDs per perspective; item IDs left out, per reason; counts add up to each pack's total)
- candidate ledger (one row per subagent candidate: perspective, location, description, outcome: SEC-xxx / merged into SEC-xxx / dismissed with reason)

## 7. Knowledge pack gaps
List of findings with `category: NEW`, and which knowledge pack they should be added to.

## 8. Limitations
Directories not covered, tools that did not run successfully, assumptions that need human confirmation, perspective merges, safety-system blocks and what they affected, any model change during the audit.
