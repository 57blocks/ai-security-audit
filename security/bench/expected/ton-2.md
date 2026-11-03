# Expected findings — ton-2: TON multisig-contract-v2 (FunC; Trail of Bits 2024-03)

- Repo: https://github.com/ton-blockchain/multisig-contract-v2
- Commit: `1a5005cd32a27ff4e4180fa2d80400b34ac0081e` (version stated in report; fixes in fd34ee5)
- Report: https://github.com/trailofbits/publications/blob/master/reviews/2024-03-tonfoundation-multisignaturewallet-securityreview.pdf
- Totals: 3 High, 2 Medium, 1 Undetermined, 3 Informational. Line numbers located by me at the audited commit; paths relative to `contracts/`.
- Disputed: TOB-TON-MSIG-6 and -7 — client asked to downgrade to Informational ("signers approved a malicious order"); ToB kept High and marked Unresolved. Included as valid; a tool rating them P2/P3 is still a match.
- Excluded from table: TOB-2 and TOB-3 (Informational, documentation/assumption issues) and TOB-9 (Informational, order invalidation not permanent). TOB-8 is "Undetermined" severity — listed with expected P3.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| TOB-TON-MSIG-1 | High | P1 | Wallet bricked if threshold set to 0 | multisig.func:21 `execute_order` (`actions::update_multisig_params` branch at :39) | `update_multisig_params` validates all new parameters except `threshold`, which can be set to 0, after which no new order can ever execute. |
| TOB-TON-MSIG-4 | Medium | P2 | Non-executed order can be marked executed | order.func:109 `try_execute` (flag set at :124) | The order sets `executed?` when it sends the bounceable `op::execute` message, so if the multisig rejects it (e.g. threshold/signers changed) the order is still flagged executed and its funds stay locked. |
| TOB-TON-MSIG-5 | Medium | P2 | TON in non-executable/expired orders is unrecoverable | order.func approve path (expiry check :130), multisig.func:107 `op::new_order` (value forwarded to order) | Order contracts receive the full creation value, but invalidated, re-thresholded or expired orders have no path to return their balance. |
| TOB-TON-MSIG-6 | High (disputed) | P1 | Malicious order can approve other orders on behalf of any signer | multisig.func:21 `execute_order` (send_message action); order.func:212 re-init-as-approval branch | An order action can send an `init` message to another order; because re-initialising an order is counted as a signer approval, a hidden action can approve arbitrary orders for any signer. |
| TOB-TON-MSIG-7 | High (disputed) | P1 | Malicious order can create and execute new orders | multisig.func:21 `execute_order` (actions run sequentially; `update_multisig_params` + `send_message` to self) | Actions can temporarily make the multisig itself a signer/proposer and send it new_order/approve messages, executing unapproved orders and restoring parameters afterwards. |
| TOB-TON-MSIG-8 | Undetermined | P3 | No upper bound on order expiration date | multisig.func:107 `op::new_order` (check at :126) | Only `expiration_date >= now()` is checked, so very long-lived orders allow `order_seqno`/address reuse surprises for off-chain components. |
