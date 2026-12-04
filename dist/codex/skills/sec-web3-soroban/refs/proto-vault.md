# sec-web3-soroban protocol page: vault

Chain-agnostic principles (share inflation, rounding direction, `max_*`/`preview_*` consistency, strategy reporting, exit rates) live in [sec-web3-common proto-vault-yield](../../sec-web3-common/refs/proto-vault-yield.md) and W3-22, W3-70..72, W3-89. This page covers vaults built on Soroban, based on the OpenZeppelin `stellar-contracts` fungible vault and other public material. Back to [SKILL.md](../SKILL.md).

## Typical architecture on Soroban
- **OZ fungible vault** (`packages/tokens/src/vault`): an ERC-4626 port where the vault is itself a SEP-41 share token. `deposit(assets, receiver, from, operator)`, `mint`, `withdraw(assets, receiver, owner, operator)` and `redeem` all call `operator.require_auth()`; when `operator != from` the asset is pulled with `transfer_from(operator, from, vault, assets)`, so `from` must have approved the operator on the underlying token.
- `total_assets()` is the vault's live balance of the underlying token (`token.balance(current_contract_address())`), so donations change the share price. Inflation is mitigated by a virtual decimals offset (`get_decimals_offset`, conversions use `total_supply + 10^offset` and `total_assets + 1`), not by dead shares.
- Rounding follows ERC-4626: `preview_deposit` and `preview_redeem` floor, `preview_mint` and `preview_withdraw` ceil; `deposit` rejects 0 shares for non-zero assets and `redeem` rejects 0 assets.
- **Strategy vaults** add an allocator that moves funds to lending pools or AMMs through adapter contracts and a keeper or manager that reports gains and losses; fee vaults wrap a lending position (Blend fee-vault) and take a share of interest.
- The underlying is often a SAC (classic asset) whose issuer can claw back or deauthorize the vault's balance.

## Invariants to write down
1. `convert_to_assets(total_supply) <= total_assets()` after every operation; round-trip deposit → redeem never returns more than was paid.
2. `max_deposit`, `max_mint`, `max_withdraw` and `max_redeem` equal what the corresponding call actually accepts (caps, pause, per-user limits included).
3. Every path that mints shares (deposit, mint, fee shares, compounding, migration) enforces the same cap and pause checks.
4. Reported strategy value moves only by realized gains or losses and cannot be set by an unauthenticated caller.
5. `total_supply + 10^offset` stays below `i128::MAX` for every reachable state.

## Checks
- **Zero shares and zero assets**: custom deposit or redeem paths (not the OZ functions) must reject 0 shares minted and 0 assets returned; check fee-share mints too. (SOR-30; W3-19, W3-22)
- **Donations**: anything that derives price from `token.balance(vault)` is donation-sensitive; confirm the decimals offset is non-zero where the asset is cheap to inflate, or that the vault seeds an unredeemable deposit. (W3-22, W3-23)
- **`max_*` consistency**: overriding `max_deposit` or adding a cap in `deposit` without changing `max_mint`, or the reverse, makes integrators revert or bypass the cap; `i64::MAX` or other narrow sentinels are not "unlimited" for i128 amounts. (W3-86, W3-61; SOR-28)
- **Cap on every mint path**: combining a capped token with the vault, or minting through a SAC admin, can skip the cap; list every function that increases supply. (W3-86; SOR-40)
- **Operator and `from`**: a custom deposit that pulls from a caller-chosen `from` without allowance or `from.require_auth()` lets anyone spend another user's allowance to the vault. (SOR-05, SOR-01)
- **Residual approvals**: a vault or zap that approves the strategy for more than it spends, then calls a caller-chosen target, leaves an allowance to steal. (SOR-56)
- **SAC clawback**: issuer clawback of the vault's balance lowers a balance-based `total_assets`; share price drops for everyone at once, and redeem must not burn shares for 0 assets. (SOR-40, SOR-78)
- **SAC freeze**: `set_authorized(false)` on the vault's balance leaves the balance, and so a balance-based `total_assets`, unchanged while every transfer out fails: redemptions revert although assets are reported, and share price keeps counting assets nobody can withdraw. Check that redeem fails cleanly (no burn before the transfer), that previews and `max_withdraw` reflect the freeze or document it, and that deposits from a deauthorized account fail. (SOR-40, SOR-36)
- **Fee-on-transfer and non-standard tokens**: the amount credited must be the balance delta, and eager fee collection must not use the vault's own balance. (SOR-39)
- **Strategy reporting**: who may report, whether a loss is booked before exits, rate caching by ledger timestamp (several txs share one timestamp), and APR caps that round to 0 for short intervals. (W3-70, W3-72; SOR-73, SOR-30)
- **Adapters**: allocator calls to user-supplied markets or adapters, return values trusted without balance checks, and adapter upgrades under a non-upgradeable vault. (SOR-37, SOR-38)
- **Exits under stress**: withdraw must work when a strategy is paused or a market is frozen, or users must have a documented queue. (W3-41, W3-49, W3-71)
- **Decimals**: share decimals = asset decimals + offset; consumers must read `decimals()` from the vault. (SOR-41)
- **Events**: deposit and withdraw events must carry operator, `from`/owner, receiver, assets and shares, so indexers can tell allowance-based deposits apart. (SOR-46)
- **Testing**: use `register_stellar_asset_contract_v2` for the underlying so clawback, `set_authorized(false)` and trustline behaviour are real, then fuzz deposit → donate → redeem with `supply ∈ {0, 1}`. (SOR-40; W3-22)

## Known findings
- OZ stellar-contracts v0.5 M-10/M-14 (`max_deposit` capped at `i64::MAX`), v0.8 M-01 (capped vault composition never checked the cap), v0.8 L-04 (eager fee collection with non-conserving tokens), v0.8 L-05 (clawback drains vault, redeem returns 0): https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits ; vault implementation and offset notes: https://github.com/OpenZeppelin/stellar-contracts/tree/main/packages/tokens/src/vault
- OZ stellar-contracts 7b44552 (fee abstraction consumes the whole eager approval): https://github.com/OpenZeppelin/stellar-contracts/commit/7b44552
- Blend fee-vault in Blend v2 C4 (bench soroban-2): M-11 (rate cached per timestamp, same-ledger default makes the vault insolvent), M-15 (APR cap rounds to 0): https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification
- OctoLend Runtime Verification A1 (negative allocation and user-supplied market address drain the vault): https://github.com/runtimeverification/publications/blob/main/reports/smart-contracts/OctoLend.pdf
- soroban-invariant-fuzzer demo (vault self-transfer stale read): https://github.com/robustfengbin/soroban-invariant-fuzzer
