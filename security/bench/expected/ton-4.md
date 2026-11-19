# Expected findings — ton-4: KTON liquid staking v2 (TonBit, 2025-04/05) — HOLDOUT

- Repo: https://github.com/KTON-IO/liquid-staking-contract
- Commit: `10786c786a01ccebffbaa1ad105e536b0511fdd9` (first listed audit commit, pre-fix; fixes 1956667, b0a69b5, 4722141, 01be54d)
- Report: https://github.com/KTON-IO/liquid-staking-contract/blob/main/KTON-Final-Audit-Report.pdf (dated 2025-05-26)
- Totals: 0 Critical, 0 Major, 3 Medium, 0 Minor, 2 Informational. TonBit scale: Major -> High (P1), Medium -> P2. Key = 3 Medium. Informationals not keyed.
- Excluded: none. Line numbers re-located at this commit (report lines are from the final commit).

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| CON-1 | Medium | P2 | Balance check ignores fees when returning unused loan | contracts/controller.func:478-506 (`controller::return_unused_loan`, check :485, send :486-490) | Checks `balance >= MIN_TONS_FOR_STORAGE + borrowed_amount` and then sends `borrowed_amount` with PAY_FEES_SEPARATELY, so gas/forward fees push the controller below its storage reserve. |
| POO-1 | Medium | P2 | Rounding direction overestimates creditable funds | contracts/pool.func:409-415 (`pool::request_loan`); same formula in getter :863-866 | `creditable_funds = balance - muldiv_extra(requested_for_withdrawal, ...) - MIN_TONS_FOR_STORAGE` subtracts a rounded-down withdrawal reserve, so lendable funds round in the borrower's favour. |
| POO-2 | Medium | P2 | Per-validator credit cap compared with principal + interest | contracts/pool.func:439-440 (`pool::request_loan`) | `add_loan` returns principal, but it is checked against `max_loan_per_validator + interest`, letting a validator borrow above its cap. |
