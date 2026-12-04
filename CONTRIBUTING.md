# Contributing

Thanks for helping make AI-written code safer. Bug reports, new checklist items, framework coverage, benchmark targets and documentation fixes are all welcome.

## Reporting issues

- **Missed vulnerability or false positive:** open an issue with the domain, the framework or chain, a minimal code sample, and what the plugin reported versus what you expected.
- **Security issue in the plugin itself** (for example a rule that makes the agent write unsafe code): do not open a public issue; follow [SECURITY.md](SECURITY.md).

## Development

Everything is written once in `security/src/` and built into packages for Claude Code, Codex and Cursor.

```bash
cd security
npm run build     # validates skills, names and relative links, then writes dist/
```

1. Edit files under `security/src/`, never under `security/dist/` directly.
2. Run `npm run build` and commit `src/` and `dist/` together.
3. Every skill directory needs `SKILL.md` (for the AI) and `README.md` (for people).
4. Write new knowledge packs following [docs/pack-format.md](security/docs/pack-format.md), and register them in the `sec-core` routing table and in [sources.yaml](security/sources.yaml).
5. Content taken from another project must be rewritten, not copied, and its source pinned to a commit in `sources.yaml` and listed in [THIRD_PARTY_NOTICES.md](security/THIRD_PARTY_NOTICES.md). Only use sources whose license allows it.
6. After changing a knowledge pack or the severity rules, rerun the affected [benchmark](security/bench/README.md) targets and include the result in the pull request.
7. Everything in this repository is written in English (code, comments, skills, docs). A README may add translated copies such as `README.zh-CN.md`.

## Pull requests

- Keep each pull request focused on one change.
- Describe what changed, why, and how you verified it (build output, benchmark result, or a sample project).
- By submitting a contribution you agree that it is licensed under the [Apache License 2.0](LICENSE).
