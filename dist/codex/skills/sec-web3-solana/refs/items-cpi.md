# sec-web3-solana items: CPI

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOL-23 Arbitrary CPI (target program ID not validated) · default P0
- **What to look for**: `token_program: AccountInfo` / `UncheckedAccount` used directly in `invoke`; Anchor 1.0's untyped `Program<'info>` **only checks executable**; native code that builds the `Instruction` by hand (or with a wrapper that skips the check) and sets `program_id` to the passed-in key. The attacker passes their own program; the "transfer" does nothing but is treated as success. The `spl_token::instruction::*` builders reject any program ID other than SPL Token (`check_program_account`), and the `spl_token_2022` builders accept only the two token programs, so a call that uses them and propagates the error is not this issue.
- **How to confirm**: replace the token program with a no-op program and check whether the protocol records the deposit.
- **False positives**: `Program<'info, Token>`, `Interface<'info, TokenInterface>`, `address = spl_token::ID`; an SPL builder whose `Result` is propagated with `?` (it fails on a substituted program).
- **Fix**: native `if *token_program.key != spl_token::ID { return Err(ProgramError::IncorrectProgramId); }`; in Anchor use the concrete type.
- **Source**: slowmist@1efbc2e9 "Arbitrary cpi"; solana-foundation/anchor@d5b56d8d release-notes/1-0-0.mdx (Generic Program type); radar `arbitrary_cpi`, `unchecked_cpi_program_invoke`

### SOL-24 CPI signer privileges passed to an untrusted program · default P0
- **What to look for**: during a CPI the callee gets the signer / writable flags set in the inner instruction's `AccountMeta`s, capped at the caller's own privileges (passing an `AccountInfo` alone does not forward its flags). Builders and Anchor `CpiContext` set those metas from the accounts given, so in practice a signer or writable account placed in the call usually reaches the callee with that privilege; check the effective inner metas, not just which accounts are passed. Plugins, routers, aggregators, callbacks, transfer hooks, etc. call a **variable** program and pass: the user's `Signer` (the callee can directly `system_program::transfer` the user's SOL or move the user's tokens), or the program PDA's `invoke_signed` signature (the callee acts as your vault authority). `invoke_signed` seeds concatenate user input.
- **Also check**: arbitrary-invoke executors (multisig, DAO, governance, transaction executor) that run a stored instruction with their PDA signing: (a) self-calls: the runtime rejects indirect reentry (A→B→A) but allows a direct self-call (A→A), so a stored instruction can call the executor's own admin paths (members, threshold, timelock) with the executor's signature. This is a finding only when that path skips an approval, threshold or time lock that the normal config path enforces (for example a lower threshold or no delay for vault transactions); a self-call approved by the same quorum under the same delay as a config change is ordinary administration; (b) the stored account metas must not mark accounts writable or signer beyond what the callee needs, because every privilege set there reaches the callee, including the executor's vault PDA as signer; (c) nesting: the limit is 4 nested CPIs (stack height 5); SIMD-0268 raises it to 8 but is not active on mainnet as of 2026-11, so an executor that wraps a router that wraps a token program can fail by depth alone.
- **How to confirm**: use a malicious callee program to move the signer's assets during the CPI; for an executor, queue an instruction whose program ID is the executor and whose data is an admin instruction, and show it executes with fewer approvals or less delay than the config path requires.
- **False positives**: the callee is fixed and trusted (SPL Token, System). A missing CPI guard (`get_stack_height`, `check_stack_height`) on an instruction is a finding only when calling it through CPI gains something a top-level instruction signed by the same keys does not: a PDA signature, a skipped introspection check, a reentrancy window. When the user's own signer must be present either way, a malicious program could include the top-level instruction directly.
- **Fix**: only `invoke_signed` fixed programs; drop unnecessary signers before calling a variable program; allowlist program IDs; in executors route self-administration through the config path (or give self-calls the same threshold and time lock) and strip writable/signer flags not required by the callee; compare key account balances before and after the CPI.
- **Source**: radar `cpi_authority_bypass`, `invoke_signed_unvalidated_seeds`; Solana CPI privilege extension rules (Solana Docs "Cross Program Invocation"); Agave v4.4.1 program-runtime invoke_context.rs (`ReentrancyNotAllowed`, `CallDepth`), feature-set `raise_cpi_nesting_limit_to_8` (SIMD-0268)

### SOL-25 No `reload()` after CPI (stale data) · default P1
- **What to look for**: Anchor accounts are deserialized at the start of the handler; after a CPI (mint_to, transfer, swap) changes on-chain data, the in-memory copy is not updated; then `vault.amount` / `mint.supply` are used to compute shares. Reverse direction: this program's account is modified in memory before the CPI, the callee (including a self-CPI) reads the old value, and on exit Anchor overwrites the CPI's changes with the old struct.
- **How to confirm**: print `amount` before and after the CPI, or assert that the final shares differ from the expected value.
- **False positives**: the account is not read again after the CPI.
- **Fix**: `token::transfer_checked(..)?; ctx.accounts.vault.reload()?;` (since Anchor 1.0 `reload` re-validates owner).
- **Source**: slowmist@1efbc2e9 "Account Reloading"; solana-foundation/anchor@d5b56d8d release-notes/1-0-0.mdx (Owner check on account reload)

### SOL-26 No re-check of owner / lamports / key balances after CPI · default P1
- **What to look for**: after a writable account is handed to an external program, the callee can `assign` a new owner (if the account is also a signer), close the account, or change balances; the program still assumes the account state is unchanged after the CPI (e.g. the owner check was only done before the CPI).
- **How to confirm**: have a malicious callee change the owner / move lamports during the CPI, and see whether the caller notices.
- **False positives**: the callee is fixed and trusted.
- **Fix**: after the CPI re-check owner and the balance delta: `require!(vault_after >= vault_before + expected, ..)`.
- **Source**: radar `owner_check_after_cpi`; compiled for this pack

### SOL-27 Swallowed CPI / function errors, return data source not validated · default P1
- **What to look for**: `let _ = invoke(..)`, `.ok()`, building an SPL instruction but forgetting `?`; `get_return_data()` without checking that the returned program id is the expected program (it may come from some other, deeper program); `unwrap()` / `expect()` panicking on user-controlled input (DoS).
- **How to confirm**: make the callee fail and see whether the caller continues accounting.
- **False positives**: the error is handled explicitly and business state is rolled back.
- **Fix**: end every `invoke` / CPI with `?`; `let (pid, data) = get_return_data().ok_or(..)?; require_keys_eq!(pid, EXPECTED_ID);`; use `ok_or(ErrorCode::X)?` instead of `unwrap()`.
- **Source**: slowmist@1efbc2e9 "Error not handled"
