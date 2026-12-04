# Expected findings — soroban-8: Axelar amplifier-stellar ITS + upgrader (OtterSec 2025-03)

- Repo: https://github.com/axelarnetwork/axelar-amplifier-stellar (scope: `contracts/stellar-interchain-token-service/src`, `contracts/stellar-interchain-token/src`, `contracts/stellar-token-manager/src`, `contracts/stellar-upgrader/src`)
- Commit: `458c97d65b6e62ea0be2595f1d1ff792f75f747d` (report: "performed against commit 458c97d")
- Report: https://github.com/axelarnetwork/audits/blob/main/audits/2025-04%20axelar_cgp_soroban_stellar_audit_final.pdf (OtterSec, dated 2025-04-09)
- Tuning target (key may be read). Totals: 0 Critical, 0 High, 2 Medium, 1 Low, 2 Informational. Both Mediums are in scope; nothing excluded. Line numbers refer to this commit.
- Not keyed (below Medium): OS-AXT-ADV-02 (Low: `execute_transfer_message` emits an event carrying the raw `data` payload, which can exceed Soroban's event size limit and make the inbound transfer fail / funds stuck; contracts/stellar-interchain-token-service/src/contract.rs:549 and event.rs), OS-AXT-SUG-00 (missing validation), OS-AXT-SUG-01 (code maturity). A P0/P1 report of ADV-02 counts as a TRUE extra, not a key hit.
- Both keyed items resolved; none disputed.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| OS-AXT-ADV-00 | Medium | P2 | Upgrader `upgrade` lacks caller authorization, so upgrade can be split from migrate | contracts/stellar-upgrader/src/contract.rs:22-47 `upgrade` (`contract_client.upgrade` :36, `invoke_contract::<()>(.., MIGRATE, ..)` :40); packages/stellar-axelar-std-derive/src/upgradable.rs:40 (target's owner-auth `upgrade`) | The upgrader is permissionless and relies on the owner's auth entry for the target's `upgrade` sub-invocation; an attacker can front-run, lift that signed auth entry and submit it in a separate transaction that calls the target's `upgrade` directly, upgrading the contract without running `migrate` (and without the version check). |
| OS-AXT-ADV-01 | Medium | P2 | `execute_contract_with_token` forces the call result to `()` | contracts/stellar-interchain-token-service/src/contract.rs:599-625 `execute_contract_with_token` (`env.invoke_contract::<()>` :612) | The destination's `execute_with_interchain_token` is invoked with return type `()`; if the destination returns any value, the host conversion panics and the inbound interchain transfer-with-data reverts, leaving funds stuck. |
