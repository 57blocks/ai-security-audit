# Protocol type: Multisig / Wallet contracts / Proposal executors

> Back to [SKILL.md](../SKILL.md). This page is compiled by 57blocks from bench comparison results (bench ton-2 TOB-1, TOB-4, TOB-5, TOB-6, TOB-7, TOB-8) and the general checklist (W3-xx). It is chain-agnostic and applies to TON's message model, EVM `call`, and Move/Solana CPI alike.

## Key invariants
- `1 <= threshold <= signers_num`, and the signer list has no duplicates (W3-05, W3-66). This must hold after initialization, parameter changes, and batched actions.
- Every state change (executing an action, changing signers, changing the threshold) requires approval from `threshold` **distinct** signers, each approving personally; a signer counts only once.
- The executor does not hold its own privileged role: a contract that can send arbitrary messages/calls cannot use that to call privileged entry points (init, approve, self-called admin functions) on itself or on its child contracts (order/proposal).
- In a batch, an action that changes signers/threshold can only be the last one.
- Each order/proposal seqno (or nonce) is used once and cannot be reused or rolled back.
- The balance held in a child contract (order) can be recovered in every terminal state (executed, expired, cancelled, message bounced) and is never stuck forever.
- Expiry has an upper bound (W3-27); after a parameter change, old orders either become invalid or are handled by an explicit rule.

## Main attack patterns
1. **Missing threshold lower bound**: a parameter change validates other fields but misses `threshold`; once `threshold = 0` (or `> signers`) is accepted, no order can ever execute and the wallet is bricked; in "approvals >= threshold" implementations, 0 means no signatures are needed. The same applies when removing signers drops the count below the threshold. Default P1: the parameter change itself requires quorum, but signers cannot foresee the consequence and there is no recovery path (W3-05 multisig/threshold variant; bench ton-2 TOB-1).
2. **Voting on behalf of others**: a "send arbitrary message" action in an order can send init/approve to other orders, and the child contract counts such messages as a signer's approval, so a hidden action votes for any signer (W3-06; bench ton-2 TOB-6).
3. **Self-create, self-approve / executor holding its own privileges**: an action in the batch first temporarily adds the multisig itself as a signer/proposer, then sends new_order/approve to itself, executes an unapproved order, and finally restores the parameters; at root, an executor that can send arbitrary messages can reach privileged entry points on itself or its child contracts (bench ton-2 TOB-7). Fix: reject actions targeting itself/child contracts; parameter changes can only be the last action in a batch.
4. **Terminal state flagged too early**: the order is flagged `executed` when it sends the bounceable execution message; after the multisig rejects it (threshold/signers have changed) the order still shows as executed and funds are locked (bench ton-2 TOB-4).
5. **Stuck funds**: the balance attached when creating an order is transferred entirely to the child contract, and there is no recovery path when the order becomes invalid, becomes unexecutable after a threshold change, expires, or bounces (bench ton-2 TOB-5).
6. **Unbounded expiry / seqno and address reuse**: only `expiration >= now` is checked; very long-lived orders make seqnos/child contract addresses appear "reused" to off-chain components, and the semantics of old orders after a parameter change are unclear (W3-27; bench ton-2 TOB-8).

## Audit first
1. Threshold/signer validation at initialization and parameter changes (upper and lower bounds, dedup). 2. Source of identity for approve: whether only the signer personally can initiate it. 3. Whether the executor's callable targets exclude itself and child contracts. 4. Position of parameter-change actions in a batch. 5. Where the child contract balance goes in each terminal state. 6. Expiry upper bound and seqno monotonicity. 7. Rules for handling old orders after parameter changes.
