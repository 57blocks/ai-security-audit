# sec-audit

Pre-delivery full-project audit. Flow: tool pre-check → file inventory and shard plan → reconnaissance and threat model → scanner triage → multi-perspective review (in parallel when subagents are supported) → adversarial verification → write findings.json, the internal report and the client report under `security-audit/`.

## Design decisions
- **Tools must be complete**: stop if any required tool in `tools.yaml` is missing, and print the install commands.
- **Read-only**: no code changes other than `security-audit/` and PoC tests; fixing is left to `sec-fix`.
- **findings.json is the single source of truth**; both reports are generated from it, and re-runs keep the IDs of fixed/accepted findings.
- **Coverage is measured, not assumed**: every sub-agent returns a status for each file and entry point it was given; `sec-core/scripts/coverage.py` turns them into file and entry-point coverage, missing parts get up to two backfill rounds, and whatever is still short is listed under Limitations in both reports.
- **Large scopes are sharded**: above 15,000 lines the scope is split along module boundaries into shards of at most 15,000 lines (default cap 6 shards and 24 perspective sub-agents, raised with `--max-shards` and `--max-agents`), all reviewed against one shared threat model, with a key-flow tracer for flows that cross shards. Details in `refs/sharding.md`.
- P0/P1 must have an exploit path; contract findings should include a PoC test where possible.
- The audit flow borrows the phased approach of cloudflare/security-audit-skill (MIT).

## Known limitations
- An AI-assisted audit does not replace a professional human audit; the client report includes a disclaimer.
- Codex / Cursor without subagents run sequentially, which takes longer.
- File coverage is what the sub-agents report having read; the critic and backfill check it, but it is not traced mechanically.
- Above the shard cap, the lowest-risk shards are not audited unless the user raises `--max-shards`.
