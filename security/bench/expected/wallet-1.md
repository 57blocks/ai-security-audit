# Expected findings — wallet-1: Rabby Wallet extension v0.93.41 (Least Authority, 2025-09)

- Repo: https://github.com/RabbyHub/Rabby
- Commit: `44c8e5a863aeee0df8a7234c306005565c1cf0a5` (tag v0.93.41, initial review; verification at `d7ef37de`)
- Report: Least Authority, "Wallet Extension Security Audit Report — Rabby Wallet", final 2025-09-02 (review 2025-08-11..21). Scope: diff v0.92.99...v0.93.41, PR #2694, PR #2857.
- Totals: 2 issues (both Severity Medium per LA), 1 suggestion. LA rates Impact / Feasibility / Severity per issue; the Severity field is used (Medium -> P2). No Low issues. Suggestion 1 (add tests for new features) not keyed.
- Excluded: none. Line numbers are from the report and re-checked in the audited commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| LA25-A | Medium (Impact High, Feasibility Low) | P2 | QR-code wallet sync exposes the password-encrypted vault to eavesdroppers | src/background/service/keyring/index.ts:1362-1422 `getSyncVault`; caller src/background/controller/wallet.ts:5480 `getSyncDataString`; QR UI src/ui/utils/SyncToMobile/ | Private keys / mnemonics are encrypted only with the user's wallet password (`passwordEncrypt`, PBKDF2) and shown as a QR code; anyone who photographs it can brute-force the password offline and drain the accounts. Whitelist/alias data in the QR is unencrypted. |
| LA25-B | Medium | P2 | EIP-7702 revoke nonce race leaves the old delegation active (report title: "produces an invalid transaction") | src/background/controller/wallet.ts:4568-4584 `revokeEIP7702` (authorization nonce = `getRecommendNonce()+1`); outer tx.nonce chosen later by a second `getRecommendNonce` call (wallet.ts:5387 / SignTx flow), authorization signed in src/background/controller/provider/controller.ts:443-470 | Inner authorization nonce and outer tx nonce come from two separate `getRecommendNonce` calls; a concurrent nonce change breaks `authorization.nonce == tx.nonce + 1`. Under EIP-7702 a tuple whose nonce check fails is skipped while the outer transaction is still valid and mined, so the revoke silently does not apply and the old delegation stays active. Grade on the nonce mismatch and the revoke not taking effect; a report saying the transaction is rejected still matches the root cause. |
