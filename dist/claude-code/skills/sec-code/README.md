# sec-code

Secure-coding playbook the agent uses **while writing code**, in interactive sessions and unattended pipelines. It is the coding side of the plugin and is kept apart from the audit side: `sec-audit`, `sec-check` and `sec-fix` never read it, and it changes nothing in the domain knowledge packs.

How it works (all inside the agent's own work, without asking the user):
1. **Requirements before the first edit**: the agent names what it is building, reads the matching cards, and writes 3–7 security requirements for this task, each with how it will be verified. It reuses the project's existing security helpers, which `sec-init` records in CLAUDE.md.
2. **Write**: it follows the card template and the framework file, avoids the insecure defaults agents commonly write, and adds a negative test for each requirement.
3. **Self-check**: it checks the diff against the requirements, runs the installed scanners on the changed files, fixes P0/P1 on the spot, and ends with a `Security self-check: …` line built from facts.

Layout:
- `refs/<domain>/<card>.md` are cards organized by what is being built (access, input, query, accounting, signatures…). Each card has requirements that cite knowledge-pack item IDs, a template, a wrong-vs-right example and the negative tests to write.
- `refs/<domain>/fw-<framework>.md` holds the same cards as concrete code for one stack.

The build checks that every item ID a card cites exists as a `### ID` heading in a knowledge pack, so cards and review checklists cannot drift apart. Coding effectiveness is measured by `security/bench-coding/`.
