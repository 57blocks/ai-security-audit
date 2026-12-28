# sec-core

The security baseline and entry point for every task. In Cursor it is an always-on rule (`alwaysApply`); in Claude Code / Codex it is triggered by its description, and `sec-init` writes it into the project's CLAUDE.md / AGENTS.md so it is always loaded.

## Contents
| File | Purpose |
|---|---|
| `SKILL.md` | Forbidden patterns, routing table for loading knowledge packs by code type, pre-delivery self-check |
| `severity.md` | P0–P3 definitions and rating rules (the single standard for the whole plugin) |
| `tools.yaml` | Required scanning tools per domain for `sec-audit`: check, install and run commands |
| `scripts/assemble_findings.py` | Assembles `findings.json` from per-finding files and keeps ids across re-runs |
| `scripts/check_report.py` | Checks the report and the audit trail against `findings.json`: stale ids, audit internals in the report, multi-location cells, findings outside the stated scope |
| `scripts/coverage.py` | File inventory and shard plan (`inventory`), and file / entry-point coverage from sub-agent returns (`report`) for `sec-audit` |
| `templates/findings.schema.json` | Common data format for audit results |
| `templates/report-text.md` | What the auditor writes in `report-text.json`: the report's prose, the reader's wording per finding (full for P0/P1, brief for P2, one line for P3), the audit-trail appendices |
| `templates/report.html` | Page shell for both rendered HTML reports (print to PDF from the browser) |
| `scripts/render_report.py` | Renders the report (Markdown and HTML) and the audit trail from `findings.json` and `report-text.json` |

## Maintenance notes
- Keep `SKILL.md` at ≤ 60 lines; it enters the context of every conversation.
- When adding a domain knowledge pack, also update the `SKILL.md` routing table, `tools.yaml`, the `domains` enum in `findings.schema.json`, and the detection rules in `sec-init`.
- Changing `severity.md` is a standard change: it needs approval from the security lead.
