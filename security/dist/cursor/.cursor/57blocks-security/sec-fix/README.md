# sec-fix

Fixes by finding ID (or in bulk by severity), then updates findings.json and the report status after verification; also used to mark accepted risk (must be a person's name) or false positives.

- Minimal fixes, no opportunistic refactoring; change all locations of the same root cause together.
- If there is a PoC, run it and turn it into a regression test.
- Does not commit automatically.
