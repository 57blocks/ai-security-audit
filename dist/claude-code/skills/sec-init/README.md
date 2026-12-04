# sec-init

Enables the security baseline in a project: detects domains, writes always-on rules in three places, `CLAUDE.md`, `AGENTS.md` and `.cursor/rules/57blocks-security.mdc` (with `57blocks-security:start/end` markers, safe to re-run), and completes `.gitignore`.

- Run once per project; once committed it takes effect for the whole project team.
- Re-run when the project adds a domain (e.g. contracts are added later).
- The detection rules must stay consistent with the `sec-core` routing table.
