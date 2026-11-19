# sec-web3-solana protocol page: launchpad / bonding curve

Part of [sec-web3-solana](../SKILL.md). Chain-agnostic principles (curve symmetry, empty-supply edge cases, graduation pricing from net amounts, claim and vesting rules, rug vectors) live in [sec-web3-common proto-airdrop-launchpad](../../sec-web3-common/refs/proto-airdrop-launchpad.md); this page adds what is specific to token launchpads on Solana: SOL reserves held as lamports, migration into an AMM through CPI, PDA pre-creation, Token-2022 mints and bundle-based sniping.

## Classify the variant first
- **Curve shape**: constant-product over virtual reserves (most common), linear or piecewise price, or a fixed-price sale. Note where virtual vs real reserves are stored and which one prices trades.
- **Quote asset**: native SOL held as lamports on a curve PDA, or wSOL / a stablecoin in a token vault. Lamport reserves mix with rent (SOL-20, SOL-64); token vaults bring SOL-33 and SOL-35.
- **Who creates the mint**: the launchpad creates it inside `create` (it controls extensions and authorities) or accepts a creator-supplied mint (then every SOL-38 extension is a rug vector).
- **Graduation**: automatic inside the buy that crosses the threshold, a separate permissionless `migrate`, or an admin-only `migrate`. Target AMM, whether LP is locked or burned, and whether migration is one instruction or several (create pool, add liquidity, lock).
- **Fees**: protocol fee, creator fee, referral, time- or slot-decaying anti-snipe fee; where each fee lands and whether it is pushed or claimed.

## Key invariants
1. Real quote reserves on the curve account equal `Σ buys − Σ sells − fees paid out`, measured without the account's rent-exempt minimum (bench solana-1 M-02).
2. Tokens sold from the curve never exceed the sale allocation; the last buy is clamped to the remaining allocation and its cost and fee are recomputed on the clamped amount (bench solana-1 M-01).
3. After `complete == true` no buy or sell can execute, and migration runs at most once and is resumable if it spans several transactions (SOL-67).
4. The AMM pool is seeded at the curve's final price, from real (net-of-fee) reserves (W3-63), and no one can create that pool or its escrow first (SOL-15).
5. Mint authority is the program PDA or `None` after the sale; freeze authority is `None`; metadata cannot be changed by the creator in a way that affects listing or pricing (SOL-39, SOL-54).
6. Every config field accepted by the setter is persisted and used by the next trade and the migration (W3-64).

## Main attack patterns
1. **Migration DoS by pre-creation**: the migration CPI creates a deterministic account (AMM pool, LP mint, lock escrow, creator ATA) with `create_account` or an `init` the attacker can front-run, or pre-funds the address with lamports so `create_account` fails; graduation is blocked forever and funds stay on the curve. Default P1 (SOL-15; bench solana-1 H-01).
2. **Graduation pool squatting**: the AMM pool for `(config, mint, quote)` is a public PDA; an attacker creates it first at a bad price, or the program accepts any pre-existing pool and adds liquidity at its ratio (W3-08, W3-68, SOL-12).
3. **Graduation sandwich**: migration as a separate transaction after the threshold, or permissionless `migrate` with no price bound, lets a bundle buy just before and dump just after; a keeper `migrate` can be sandwiched by the keeper itself (W3-37, SOL-43).
4. **Fee on the wrong amount**: fee computed on the user's requested amount before the last-buy clamp or before the curve output is known; fee rounded toward the user; piecewise anti-snipe fee discontinuous at the phase boundary (bench solana-1 M-01, M-03; W3-18, W3-65).
5. **Rent counted as reserve**: invariant or payout compares `curve.lamports()` with `real_sol_reserves`, so rent hides a shortfall; or a sell pays out down to below rent-exempt and fails (bench solana-1 M-02; SOL-64, W3-42).
6. **Config setter drops a field**: `set_params` copies most fields but not one (migration allocation, fee receiver), so the stale value is used at graduation (bench solana-1 H-02; W3-64).
7. **Creator or fee receiver as a push target**: a fee receiver chosen by the creator is a closed account, a Token-2022 account that requires memos, or an executable/off-curve address, so every buy that pushes the fee reverts (SOL-53, SOL-64, W3-39). Prefer accrual plus claim.
8. **Creator-controlled Token-2022 extensions**: if the creator supplies the mint or the extension list, a permanent delegate, transfer-fee authority, transfer hook, pausable or mint-close authority survives graduation and can drain or freeze the AMM pool (SOL-38, SOL-51, SOL-56; see [proto-token2022-policy.md](proto-token2022-policy.md)).
9. **Sniping and bundles**: the creator's dev-buy, or a bundle that lands `create` and many buys in the same slot, takes the cheapest part of the curve; anti-snipe windows measured in slots shrink as slot time drops (SOL-68). Report only when the project claims fair launch or anti-snipe protection.
10. **Admin drain of curve funds**: an authority can withdraw curve reserves or change curve parameters mid-sale; Pump.fun 2024 shows how an insider with a privileged account can abuse it (W3-46, SOL-66).
11. **Metadata authority kept**: the creator or a server key keeps the update authority, so name, symbol or URI can be changed after graduation to impersonate another token (SOL-54).

## Per-instruction worksheet
| Instruction | Check |
|---|---|
| `create` | Mint created by the program (or extension allowlist enforced); mint authority = curve PDA, freeze = `None`; metadata update authority; curve PDA seeds include the mint; creator fee receiver stored, not re-read from args later. |
| `buy` | `complete == false`; amount clamped to remaining allocation and cost recomputed; fee on the final amount, rounded up for the protocol; slippage `max_quote_in` and `min_tokens_out` applied after clamping (SOL-43); lamports moved with System CPI from the signer, not from an unchecked account; graduation flag set atomically when the allocation hits zero. |
| `sell` | `complete == false`; output computed from real reserves and capped by them minus rent; `min_quote_out`; payout target is the signer or a validated account (SOL-19). |
| `migrate` | Callable only once (`complete && !migrated`); every account created in CPIs either uses idempotent creation or is checked for prior existence (SOL-15); pool PDA re-derived and checked against the AMM program id (SOL-23); liquidity = real reserves net of fees (W3-63); LP lock/burn verified after the CPI (SOL-25, SOL-26); price bound or atomic with the last buy. |
| `set_params` / `withdraw_fees` | Each field persisted; bounds on fee rates (SOL-66); fee withdrawal limited to accrued fees, never curve reserves (W3-46). |

## What to audit first
1. The full migration path: every account it creates or initializes, who can create each address first, and what happens if one step fails.
2. The last-buy branch of `buy`: clamp, recomputed cost, fee and graduation flag in the same instruction.
3. Lamport vs reserve accounting on the curve PDA, including rent.
4. Mint creation: extensions, mint/freeze/metadata authorities, who chooses them.
5. Admin and config instructions: persisted fields, fee caps, any path that moves curve reserves.
6. Push payments to creator, referrer and protocol fee accounts.

## Sources
- Bench solana-1 (Pump Science, Code4rena 2025-01): H-01, H-02, M-01, M-02, M-03.
- sec-web3-common proto-airdrop-launchpad (Pump.fun 2024 insider incident).
- SPL Token-2022 extensions: solana-program/token-2022@58ac991 `interface/src/extension/`.
