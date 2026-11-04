---
name: sec-fix
description: >-
  Fixes security issues by finding ID from the sec-audit report, verifies the fix, then updates findings.json and the report status; can also mark a finding as accepted risk or false positive.
  Use when the user says "sec-fix SEC-003", "fix SEC-001", "fix all the P0s" or "this one is a false positive / accepted risk".
user-invocable: true
---

# sec-fix: fix audit findings one by one

## Input
- `sec-fix SEC-003`: fix one finding.
- `sec-fix P0` / `sec-fix P0 P1`: fix one by one in severity order, verifying each fix.
- `sec-fix SEC-003 accept "reason" by Jane Doe`: mark as accepted risk. `by` must be a person's name; ask if the user did not provide one; never fill in an AI.
- `sec-fix SEC-003 false-positive "reason"`: mark as false positive.

## Fix steps
1. Read the finding in `security-audit/findings.json` and the knowledge pack item its `category` points to (e.g. EVM-07 → `../sec-web3-evm/SKILL.md`; AI-xx → the file named in the `../sec-ai-llm/SKILL.md` index).
2. Read the code to confirm the issue still exists (it may have been resolved as a side effect of another fix).
3. Make a **minimal** fix: change only the necessary code, no opportunistic refactoring; change all locations of the same root cause together.
4. Verify:
   - With a PoC: run it; after the fix it should fail (the attack no longer succeeds); keep the PoC as a regression test.
   - Without a PoC: write a targeted test, or at least run the relevant existing tests.
   - Re-check the changed files with the domain's scanner (when the tool is available).
5. Check whether the fix introduces new issues (permissions, compatibility, storage layout, upgrade safety).
6. Update findings.json: `status: fixed`, with the test name and result in `verification`; add `fixCommit` after the user commits.
7. Regenerate the affected parts of both reports (status column, counts, Resolution).

## Reply
In the project language (sec-core "Output language"; default English); text written into findings.json and the reports uses the same language.
- What was changed (file:line) and why it was fixed this way.
- Verification results.
- Number of remaining P0/P1.
- Do not commit automatically; ask the user to review and commit.
