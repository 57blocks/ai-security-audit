# sec-audit

Pre-delivery full-project audit. Flow: tool pre-check → file inventory and shard plan → reconnaissance and threat model → scanner triage → multi-perspective review (in parallel when subagents are supported) → adversarial verification → write findings.json, the internal report and the client report under `security-audit/`.

## Design decisions
- **Tools must be complete**: stop if any required tool in `tools.yaml` is missing, and print the install commands.
- **Read-only**: no code changes other than `security-audit/` and PoC tests; fixing is left to `sec-fix`.
- **findings.json is the single source of truth**; both reports are generated from it, and re-runs keep the IDs of fixed/accepted findings.
- **Coverage is measured, not assumed**: every sub-agent returns a status for each file and entry point it was given; `sec-core/scripts/coverage.py` turns them into file and entry-point coverage, missing parts get up to two backfill rounds, and whatever is still short is listed under Limitations in both reports.
- **Large scopes are sharded**: above 15,000 lines the scope is split along module boundaries into shards of at most 15,000 lines (default cap 6 shards and 24 perspective sub-agents, raised with `--max-shards` and `--max-agents`), all reviewed against one shared threat model; files above 3,000 lines are cut into slices, and each shard is split into read groups of at most 6,000 lines, each read in full by one perspective while the others trace into it, with a key-flow tracer for flows that cross shards. Details in `refs/sharding.md`.
- **Two scan levels for big scopes**: after the inventory the user picks focused (every entry point in every shard reviewed, the highest-risk shards read line by line, the rest traced from their entry points) or full (everything read line by line), each shown with its shards, lines, sub-agents and an estimated cost; unattended runs use full up to 15,000 lines and focused above (`--level` to choose). Both reports state the level and what was only traced.
- **Reports are rendered, not hand-written**: the auditor writes only the prose (`report-text.json`); `sec-core/scripts/render_report.py` produces both reports as Markdown and HTML, with every count, table and coverage line taken from `findings.json`, so the two formats cannot drift and escaping is never left to the model.
- **Reports are checked before delivery**: findings cite each other by temporary C id until `assemble_findings.py` numbers them, and `sec-core/scripts/check_report.py` rejects a report with unknown or temporary ids, audit internals in the client report (checklist ids, invariant tags, review history), multi-location cells, or findings outside the stated scope that the Scope section does not name.
- P0/P1 must have an exploit path; contract findings should include a PoC test where possible.
- The audit flow borrows the phased approach of cloudflare/security-audit-skill (MIT).

## Known limitations
- An AI-assisted audit does not replace a professional human audit; the client report includes a disclaimer.
- Codex / Cursor without subagents run sequentially, which takes longer.
- File coverage is what the sub-agents report having read; the critic and backfill check it, but it is not traced mechanically.
- Above the shard cap, the lowest-risk shards are not audited unless the user raises `--max-shards`.
