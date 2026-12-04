# Expected findings — sui-4: Matrixdock XAGm on Sui (Zellic, 2026-03) — HOLDOUT

- Repo: https://github.com/Matrixdock-RWA/RWA-Contracts (root `xagm-sui`)
- Commit: `d30134ee11edbd2b56f330b02c3dfbf31368d66e` (report version; fixes d9bc2f84, f8bd793f)
- Report: Zellic "XAGm Sui Move Application Security Assessment" (2026-03-17..20, dated 2026-03-21)
- Totals: 0 Critical, 1 High, 0 Medium, 1 Low, 0 Informational (summary table). The High's finding box says "Severity Critical", impact High: keyed P1, accept P0/P1 as severity match.
- Key = 1 High. The Low is listed as P3 context (bonus only). XAUm (Zellic 2025-07, 1 M) does not apply at this commit (fixed; different package) — excluded. Paths relative to `xagm-sui/packages/`.
- Note: the same pattern exists unreported in the sibling `xaum-sui/` copy (out of scope; do not score).

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| 3.1 | High (box: Critical) | P1 | Pending-request objects not bound to the State; UpgradeCap can be stolen | mtoken/sources/mtoken.move:370 `revoke_transfer_ownership`; also `revoke_set_operator` :417, `revoke_set_revoker` :459, `revoke_set_delay` :503, `revoke_mint_to` :578 | Shared request objects (`TransferOwnershipReq`, `SetOperatorReq`, `SetRevokerReq`, `SetDelayReq`, `MintReq`) do not record which `State<T>` created them, and the revoke functions only check the caller's role on whatever `State<T>` is passed; an attacker passes their own fake mToken State and revokes others' requests, receiving the escrowed UpgradeCap. |
| 3.2 | Low | P3 | Zero-amount mint/redeem request spam | minter/sources/minter.move `request_to_mint` / redeem request entry points | No `amount > 0` check, so anyone can emit unlimited zero-value request events for off-chain processors. |
