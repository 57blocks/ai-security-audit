# Security Assessment Report — {{project.name}}

**Prepared by** 57Blocks · **For** {{project.client}} · **Date** {{scope.date}} · **Commit** `{{scope.commit}}`

> Client report: formal wording, facts only; no internal discussion, fix diffs or raw scanner output. Written in the project language (sec-core "Output language"; default English), or in another language when the user asks for it for a particular client.

## 1. Executive Summary
Two to four sentences: what was assessed, what was found, current status. If any Critical/High finding is still `needs-verification`, say how many and that they are traced in code but not yet proven by a test.

| Severity | Found | Fixed | Acknowledged | Open |
|---|---|---|---|---|
| Critical (P0) | | | | |
| High (P1) | | | | |
| Medium (P2) | | | | |
| Low / Info (P3) | | | | |

## 2. Scope
- Repository / paths:
- Commit:
- Build artifacts (contracts only): SHA-256 of each built contract, and whether it matches the deployed code when addresses were given
- Out of scope:
- Coverage: files read in full (count and share of in-scope lines), entry points reviewed (n of N), number of review shards, and files not covered (count); from `coverage` in findings.json
- Methodology: automated analysis ({{tools}}) + AI-assisted multi-perspective manual review + adversarial verification of every Critical/High finding.

### Limitations
What this assessment did not cover or could not verify: tools that did not run, code that could not be built, directories not covered when coverage is below the threshold (from `coverage.uncovered`, grouped by directory), shards not audited, and any step or review area blocked by a safety system, with the findings or areas affected. If anything was blocked, also say in the Executive Summary that the assessment is incomplete. Write "None" only when all of this was checked and nothing applies.

## 3. System Overview & Trust Model
Assets, privileged roles and their permissions, external dependencies (oracles, bridges, third-party APIs, LLM providers).

## 4. Findings
Each P0–P2 finding and each P3 **with a concrete exploit path** gets its own section in the format below; P3 hardening items without an exploit path do not get their own section and go into the "Hardening Recommendations" summary table at the end of this section.


### {{id}} — {{title}}
| Severity | Status | Category | Location |
|---|---|---|---|
| {{industry label}} ({{severity}}) | {{Fixed / Acknowledged / Open}} | {{category}} | `{{location}}` |

**Description** — {{description}}

**Impact** — {{impact}}

**Exploit Scenario** — {{exploit}}

**Recommendation** — {{recommendation}}

**Resolution** — {{fixCommit and verification method; or the acceptedBy statement}}

### Hardening Recommendations (Low / P3)
One row per P3 hardening item without an exploit path, without Description/Impact/Exploit Scenario; the Executive Summary P3 count still includes these items.

| ID | Title | Location | Recommendation | Status |
|---|---|---|---|---|
| {{id}} | {{title}} | `{{location}}` | {{one-sentence recommendation}} | {{Fixed / Acknowledged / Open}} |

### Centralization Risks
One row per privileged power that the trust model leaves to a role (rated P3 by the centralization rule): role, power, what a compromised or malicious holder could do, and the mitigation (timelock, multisig, cap). Write "None" when there is none.

### Invariant Tests (contracts)
Contract audits only; omit this section for other domains. The properties checked by invariant fuzzing that held, with runs and depth, so they can be kept in CI. Say that fuzzing found no counterexample; it does not prove the property.

## 5. Severity Classification
Definitions of Critical / High / Medium / Low (taken from severity.md).

## 6. Disclaimer
This assessment was performed with AI-assisted tooling and reflects the code at the commit listed above. It is not a guarantee that the code is free of vulnerabilities and does not replace an independent professional audit. For contracts that will hold significant value, an external audit is strongly recommended.
