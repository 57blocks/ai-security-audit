# sec-check

Reviews the current changes (default `git diff HEAD`; a branch/commit range can also be given). Read-only, no scanning tools required; gitleaks / semgrep are used as a supplement when installed locally.

- Use: before committing, before a PR, after AI has changed a large block of code.
- Every P0/P1 must have a written exploit path; those without one are downgraded or excluded, to control false positives.
- Reference: the false-positive filtering approach of anthropics/claude-code-security-review (MIT).
