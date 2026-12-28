# sec-audit

Pre-delivery full-project audit. Flow: tool pre-check → file inventory and shard plan → reconnaissance and threat model → scanner triage → multi-perspective review (in parallel when subagents are supported) → adversarial verification → write findings.json, the internal report and the client report under `security-audit/`.

## Design decisions
- **Tools must be complete**: stop if any required tool in `tools.yaml` is missing, and print the install commands.
- **Read-only**: no code changes other than `security-audit/` and PoC tests; fixing is left to `sec-fix`.
- **findings.json is the single source of truth**; the report is generated from it, and re-runs keep the IDs of fixed/accepted findings.
- **Coverage is measured, not assumed**: every sub-agent returns a status for each file and entry point it was given; `sec-core/scripts/coverage.py` turns them into file and entry-point coverage, missing parts get up to two backfill rounds, and whatever is still short is listed under Limitations in both reports.
- **Large scopes are sharded**: above 15,000 lines the scope is split along module boundaries into shards of at most 15,000 lines (default cap 6 shards and 24 perspective sub-agents, raised with `--max-shards` and `--max-agents`), all reviewed against one shared threat model; files above 3,000 lines are cut into slices, and each shard is split into read groups of at most 6,000 lines, each read in full by one perspective while the others trace into it, with a key-flow tracer for flows that cross shards. Details in `refs/sharding.md`.
- **Two scan levels for big scopes**: after the inventory the user picks focused (every entry point in every shard reviewed, the highest-risk shards read line by line, the rest traced from their entry points) or full (everything read line by line), each shown with its shards, lines, sub-agents and an estimated cost; unattended runs use full up to 15,000 lines and focused above (`--level` to choose). Both reports state the level and what was only traced.
- **Reports are rendered, not hand-written**: the auditor writes only the prose (`report-text.json`); `sec-core/scripts/render_report.py` produces the report as Markdown and HTML, and the audit trail, with every count, table and coverage line taken from `findings.json`, so the two formats cannot drift and escaping is never left to the model.
- **Reports are checked before delivery**: findings cite each other by temporary C id until `assemble_findings.py` numbers them, and `sec-core/scripts/check_report.py` rejects a report with unknown or temporary ids, audit internals in the report (checklist ids, invariant tags, review history), multi-location cells, or findings outside the stated scope that the Scope section does not name.
- **One report, sized for the people who fix the code**: every P0/P1 in full (description, impact, exploit scenario, proof, recommendation, fix diff), each P2 in one short paragraph, each P3 as one table row. The audit's working records (scanner triage, dismissed candidates, threat model, coverage and review tables) go to `audit-trail/appendices.md`, not the report, so the report can be delivered as it is; the full record of every finding stays in `findings.json`.
- **Change audits**: with `--changes <base>..<head>` (or a patch file), the changed functions are read in full first with their callers and callees, unchanged code that reads new types, versions or optional inputs is checked for them, and the `change-map` appendix records each hunk ([refs/change-mode.md](refs/change-mode.md)).
- **Each security feature is checked against the adversary it exists to stop**: encryption at rest against a database reader or writer, 2FA against a password or session holder, a timelock against a compromised key; "the attacker would already need that" does not dismiss a finding against the feature built for it.
- **Secrets stay out of transcripts**: secret-bearing files and git history are read through `sec-core/scripts/redact.py`, findings name a secret by its masked form, and `check_report.py` rejects any output that still holds a secret value.
- **No scanner result drops out silently**: every raw result is a finding or a dismissal (`truePositives + dismissedResults = rawResults`, checked); `suppressions.py` lists code hidden from scanners by markers such as `gitleaks:allow`, and `deps_manifest.py` checks declared dependency versions against OSV when there is no lockfile.
- **CI, build and deployment files are always read in full**, at both scan levels, in their own read group.
- **Every assigned checklist item gets a verdict** (candidate, clear or not reached); items no perspective concluded go to an extra hunting round.
- **Runs can be linked**: `--previous <findings.json>` carries finding ids, fix history and regressions across checkouts; the candidate ledger is saved as it is written (`ledger.md`).
- **Team decisions count**: risks listed in `accepted-risks.md` (template in `sec-core/templates/`) with a named owner and a review date are filed as accepted, not as new open findings.
- **Less noise**: issues with no security consequence go to a `non-security` appendix, and every P2 must name who is harmed.
- **Ready to plan**: `export_tickets.py` writes `tickets.csv` (Jira import) and `tickets.md` with the open P0/P1, the findings that need verification and the facts to confirm.
- **Survives usage limits**: a usage or rate limit is not a safety stop; `--resume` continues from the saved inventory, returns, ledger and finding files.
- P0/P1 must have an exploit path; contract findings should include a PoC test where possible.
- The audit flow borrows the phased approach of cloudflare/security-audit-skill (MIT).

## Known limitations
- An AI-assisted audit does not replace a professional human audit; the report includes a disclaimer.
- Codex / Cursor without subagents run sequentially, which takes longer.
- File coverage is what the sub-agents report having read; the critic and backfill check it, but it is not traced mechanically.
- Above the shard cap, the lowest-risk shards are not audited unless the user raises `--max-shards`.
