# Card web3/external-calls: calling tokens and other contracts without handing them control

**Use when** the code transfers tokens or native coin, calls another contract or program (router, pool, lending market, oracle adapter, bridge), receives a callback (flash loan, swap, hook, token receiver), takes an address or account from the caller, or loops over a list that users can grow.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Checks, effects, then interactions.** Validate, write every state change (balances, claimed flags, debt), then make the external call last. Nothing that a re-entrant call could read is left stale across the call. (W3-25, W3-24; EVM: EVM-01)
2. **One reentrancy guard across every function that shares state.** Deposit, withdraw, borrow, repay, claim, liquidate and transfer of the same ledger all carry the same lock, not just the function that makes the call. View functions other protocols read are not exposed in an intermediate state. (W3-24; EVM: EVM-02, EVM-03, EVM-04)
3. **Use the safe token wrapper for every transfer and approve.** Handle tokens that return no value or `false`, require approve-to-zero first, revert on zero-value transfers, or blacklist recipients. (W3-58, W3-59)
4. **Credit what arrived, not what was asked.** Measure the balance before and after an incoming transfer and credit the delta, or reject tokens whose delta differs; after a swap or withdrawal from another protocol, forward the measured delta, never the whole balance. Rebasing tokens are not supported, or are accounted in shares or through their wrapped form. (W3-56, W3-57, W3-100, W3-44)
5. **Addresses that the caller supplies are checked against a list you control.** Token, pool, router, market, vault and strategy addresses come from an allowlist or a trusted factory lookup; a contract that holds approvals never executes caller-chosen target plus calldata. (W3-43, W3-06, W3-68)
6. **Callbacks verify who called and who started it.** A flash-loan, swap or hook callback checks that the caller is the expected pool or lender and that the initiator is this contract, and only runs while this contract's own operation is in progress. (W3-45)
7. **Check every low-level call.** Check the success flag, and check that the target has code when you expect a contract; decode return data only after checking its length. (W3-44; EVM: EVM-16, EVM-17)
8. **Pay by pull, not push.** Record what each recipient is owed and let them withdraw; a reverting or blacklisted recipient must not block other users or the main flow. (W3-39, W3-59)
9. **No loop over a collection users can grow.** Cap the length, paginate with a cursor, or let each user settle their own entry. (W3-38)
10. **External dependencies cannot freeze exits.** A failing or paused external market, oracle or reward contract does not block withdraw or repay; isolate optional calls and handle each market's failure on its own. (W3-41)
11. **No standing approvals.** Approve the exact amount just before the call and reset it afterwards (or use a pull pattern the callee implements). (W3-59)
12. **Native coin and wrapped coin take one path.** When a placeholder address stands for the native coin, every branch (value check, transfer, accounting) handles it the same way, and `msg.value`-style amounts are matched to the stated amount. (W3-60)

## Template
```text
lock = reentrancy_guard shared by every function writing ledger L

deposit(token, amount) locked:
  require(allowed_token[token]); require(amount > 0)           # 5, 11
  before = balance_of(token, self)
  safe_transfer_from(token, caller, self, amount)               # 3
  received = balance_of(token, self) - before                   # 4
  ledger[token][caller] += received

withdraw(token, amount) locked:
  require(0 < amount <= ledger[token][caller])                  # checks
  ledger[token][caller] -= amount                               # effects
  safe_transfer(token, caller, amount)                          # interaction last

swap(router, in, out, amount, min_out) locked:
  require(allowed_router[router] and allowed_token[in] and allowed_token[out])  # 5
  debit ledger; approve_exact(in, router, amount)               # 11
  before = balance_of(out, self); router.swap(...); got = balance_of(out, self) - before   # 4
  approve(in, router, 0); require(got >= min_out); credit ledger with got

on_flash_loan(initiator, ...):
  require(caller == LENDER and initiator == self and in_progress)   # 6

owed[recipient] += amount          claim(): amt = owed[caller]; owed[caller] = 0; send(caller, amt)   # 8
process(n): for i in cursor .. min(cursor + min(n, MAX), len): settle(i); cursor = ...                # 9
```

## Wrong vs right
```solidity
// Wrong: interaction before effect, raw transfer, credits the requested amount, caller-chosen pool trusted
(bool ok,) = msg.sender.call{value: bal[msg.sender]}("");
bal[msg.sender] = 0;
IERC20(token).transferFrom(msg.sender, address(this), amount);   // ignores false / no return value
credited[msg.sender] += amount;                                   // fee-on-transfer over-credits
IPool(userPool).swap(...);

// Right
function withdraw(uint256 amt) external nonReentrant {
    if (amt == 0 || amt > bal[msg.sender]) revert Insufficient();
    bal[msg.sender] -= amt;
    token.safeTransfer(msg.sender, amt);
}
uint256 before = token.balanceOf(address(this));
token.safeTransferFrom(msg.sender, address(this), amount);
credited[msg.sender] += token.balanceOf(address(this)) - before;
if (!allowedPool[pool]) revert PoolNotAllowed(pool);
```

## Negative tests to write
- A malicious token or receiver re-enters withdraw, deposit and a second function on the same ledger during the callback → reverts; balances unchanged.
- A token that returns `false`, one that returns nothing, and a fee-on-transfer token → the transfer reverts or the credited amount equals what arrived.
- A pool, router or token address not on the allowlist → reverts.
- The flash-loan callback called directly by a stranger, and by the real lender with a foreign initiator → reverts.
- A low-level call to an address with no code → reverts.
- One recipient that always reverts → other recipients can still claim; the main flow still completes.
- A list grown past the cap → the add reverts, or processing in pages finishes every entry.
- The external market reverts or is paused → users can still withdraw their internal balance.

Chain specifics (`SafeERC20`, `forceApprove`, `ReentrancyGuard` / `ReentrancyGuardTransient`, `Address.functionCall`, ERC-3156 callbacks): [evm/fw-solidity.md](../evm/fw-solidity.md), section "external-calls".
