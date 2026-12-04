# sec-fix

Fixes by finding ID (or in bulk by severity), then updates findings.json and the report status after verification; also used to mark accepted risk (must be a person's name) or false positives.

- Minimal fixes, no opportunistic refactoring; change all locations of the same root cause together.
- If there is a PoC, run it and turn it into a regression test.
- Updates findings.json, then renders the reports with render_report.py and checks them with check_report.py; never edits the reports by hand.
- Does not commit automatically.
