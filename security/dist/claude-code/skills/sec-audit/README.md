# sec-audit

Pre-delivery full-project audit. Flow: tool pre-check → reconnaissance and threat model → scanner triage → multi-perspective review (in parallel when subagents are supported) → adversarial verification → write findings.json, the internal report and the client report under `security-audit/`.

## Design decisions
- **Tools must be complete**: stop if any required tool in `tools.yaml` is missing, and print the install commands.
- **Read-only**: no code changes other than `security-audit/` and PoC tests; fixing is left to `sec-fix`.
- **findings.json is the single source of truth**; both reports are generated from it, and re-runs keep the IDs of fixed/accepted findings.
- P0/P1 must have an exploit path; contract findings should include a PoC test where possible.
- The audit flow borrows the phased approach of cloudflare/security-audit-skill (MIT).

## Known limitations
- An AI-assisted audit does not replace a professional human audit; the client report includes a disclaimer.
- Codex / Cursor without subagents run sequentially, which takes longer.
