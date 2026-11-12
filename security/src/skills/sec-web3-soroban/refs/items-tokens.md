# sec-web3-soroban items: tokens, SAC and the classic asset layer

Part of [sec-web3-soroban](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOR-39 Not reconciling against the amount actually received (non-standard / fee-on-transfer tokens) · default P1
- **What to look for**: `credit(user, amount)` directly after `token.transfer(&user, &this, &amount)`; a custom token may deliver less, or its transfer hook may behave abnormally.
- **Also check**: a fee collector or forwarder that pulls `max_fee` from the user and pays out a fixed amount pays the difference from its own balance when the token does not conserve amounts, which drains fees collected from other users (OZ stellar-contracts v0.8.0 audit L-04). Pools that keep internal reserves must reconcile them against real balances for fee-on-transfer or rebasing tokens on every path, not only on deposit (Certora Aquarius M-01).
- **How to confirm**: deposit with a fee-charging test token and compare the accounting with the contract's actual balance.
- **False positives**: only allowlisted SACs or audited standard SEP-41 tokens are accepted.
- **Fix**:
  ```rust
  let before = tk.balance(&this);
  tk.transfer(&user, &this, &amount);
  let received = tk.balance(&this).checked_sub(before).ok_or(Error::Math)?;
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md Token-consumer review

### SOR-40 Stellar Asset Contract (SAC) properties not handled · default P2
- **What to look for**: accepting SACs of arbitrary classic assets without considering:
  - issuer **clawback**: assets held by the contract can be clawed back, so accounting exceeds the actual balance; a vault whose live balance is clawed back or deauthorized redeems shares for 0. A contract balance gets its clawback flag **when the balance is created**, from the issuer's `AUTH_CLAWBACK_ENABLED` flag, and the flag cannot be changed afterwards: a balance created while clawback was enabled stays clawbackable after the issuer clears the flag (CAP-46-06 "Clawback");
  - `AUTH_REQUIRED` / `AUTH_REVOCABLE` freezing (`set_authorized(false)`); `authorized` defaults to true unless the issuer has `AUTH_REQUIRED`;
  - G-accounts need a trustline to receive, the trustline limit can be lower than the amount, and balances are capped at i64; transferring to the issuer burns, transferring out from the issuer mints; native XLM is also a SAC (with no admin);
  - balances of G-addresses change through classic operations the contract never sees (DEX offers, path payments, claimable balances, liquidity-pool deposits, clawback), and `balance()` is not the spendable amount (SOR-78);
  - the issuer is the first SAC admin. "Master key weight 0" does not lock an issuer that still has other signers meeting its thresholds, and an issuer locked before `set_admin` hands the SAC to a contract leaves the admin stuck on the locked issuer forever (SOR-79);
  - a supply cap checked against a local `TotalSupply` counter while minting through the SAC admin, so the counter is never updated (OZ stellar-contracts v0.7.0 audit M-02).
- **How to confirm**: in tests, after `env.register_stellar_asset_contract_v2(issuer)`, call `clawback` and `set_authorized(false)` on the contract's balance and observe the protocol's solvency and availability; inspect the issuer's flags and signers on chain (`stellar` CLI or Horizon `/accounts/<issuer>`).
- **False positives**: the asset allowlist contains only assets without clawback or freeze flags, the issuer is verifiably locked, and this is documented.
- **Fix**: reconcile against actual balances; isolate or reject clawback-enabled assets; prompt for trustlines before paying G addresses (client side) + pull pattern (SOR-36); record the issuer flags at listing time and re-check them before accepting new deposits.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "Tokens from the contract side", security.md Token-consumer review; CAP-46-06 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0046-06.md); stellar/stellar-dev-skill@fb63412 skills/assets/SKILL.md (issuer locking, `set_admin` order); OZ stellar-contracts v0.8.0 audit L-05 (vault after clawback)

### SOR-41 Decimals not normalized: assuming 7, or comparing two tokens' amounts or prices without scaling (oracle valuation, slippage and price limits, invariants) · default P1
- **What to look for**: hard-coding `10_000_000` / `1e7` as the precision of every token. Classic asset SACs have 7, but custom SEP-41 tokens can have any `decimals()`; cross-token pricing and oracle prices also differ in precision.
- **Also check**: decimals in price and slippage maths **between two tokens**, not only in oracle valuation: a `belief_price` or expected-output check that assumes both tokens share the same decimals accepts trades far from the intended price (bench soroban-4 Phoenix Veridise V-PHX-VUL-006, https://github.com/Phoenix-Protocol-Group/phoenix-contracts/blob/main/docs/VAR_MoonBite_240103_OfficialR.pdf); stableswap invariants written for 7 decimals (Certora Aquarius H-03). Oracle precision is separate from token precision: Reflector feeds commonly use 14 decimals (blend-capital/blend-contracts@08180ad), and a custom oracle's `decimals()` read unchecked at permissionless pool deployment can be 0 or huge and cause division by zero (bench soroban-2 Blend v2 Code4rena M-10). A 1e9 fixed-point base loses precision for tokens with more than 9 decimals, and converting decimals twice compounds it (Certora Slender M-3).
- **How to confirm**: run the pricing/liquidation path with an 18- or 6-decimal token; run a two-token swap where the tokens have different decimals and compare the slippage check with the true price.
- **False positives**: the protocol accepts only SACs, with an allowlist, and the oracle decimals are read and validated.
- **Fix**: read and store `decimals()` at registration (bounded, e.g. `<= 18`) and scale uniformly in calculations; normalize both legs before comparing prices; read oracle precision separately (SOR-45).
- **Source**: stellar/stellar-dev-skill@313832e9 security.md Token-consumer review (never assume 7)

### SOR-42 Self-implemented SEP-41 token: allowance expiry, approve race, interface deviations · default P1
- **What to look for**:
  - signatures that differ from the current SEP-41 / `soroban_sdk::token::TokenInterface`: `transfer(from: Address, to: MuxedAddress, amount: i128)` (a token that takes `to: Address` rejects muxed destinations, see SOR-80), `symbol()` and `name()` returning `String`, `transfer_from(spender, from, to: Address, amount)`;
  - `approve(from, spender, amount, live_until_ledger)` that does not reject `live_until_ledger < env.ledger().sequence()` when `amount > 0`, or does not reject `live_until_ledger > env.ledger().max_live_until_ledger()`; on the consumer side, code that passes `u32::MAX` as `live_until_ledger` traps on every SAC approve;
  - an `allowance()` view or `transfer_from` path that does not compare the stored `live_until_ledger` with the current ledger and relies only on temporary TTL (anyone can extend the TTL, see SOR-21);
  - `transfer_from` that does not deduct the allowance or does not authenticate `spender`, or that also demands `from.require_auth()` (breaks delegated spending); same for `burn_from`;
  - `todo!()` / `unimplemented!()` in SEP-41 or SAC-compatible admin and read methods (`authorized`, `set_authorized`, `clawback`): integrators that call them trap;
  - `transfer`/`burn` that panics on a 0 amount: a liquidation or distribution leg that computes 0 reverts the whole flow;
  - missing standard event format (Scout detector: `token-interface-events`).
- **How to confirm**: after approve, advance the ledger past `live_until_ledger` (`env.ledger().set_sequence_number(..)`) and check both `allowance()` and `transfer_from`; call `approve` with `u32::MAX`; call every interface method once; run a liquidation where one leg is 0.
- **False positives**: uses the OZ `stellar-tokens` or `soroban-token-sdk` implementation directly.
- **Fix**:
  ```rust
  fn allowance(env: &Env, from: &Address, spender: &Address) -> i128 {
      match env.storage().temporary().get::<_, AllowanceValue>(&DataKey::Allowance(from.clone(), spender.clone())) {
          Some(a) if a.live_until_ledger >= env.ledger().sequence() => a.amount,
          _ => 0,
      }
  }
  ```
  In `approve`, reject `live_until_ledger > env.ledger().max_live_until_ledger()`; consumers should pass an explicit near-term ledger. Calling protocols should prefer exact-amount `require_auth` over long-lived allowances; approve 0 before lowering an allowance; return early on a 0 amount instead of panicking.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "Tokens from the contract side", security.md §7; coinfabrik/scout-audit@f99a7982 23-token-interface-events.md; SEP-41; rs-soroban-sdk@bd6cc60f `token.rs`; rs-soroban-env@0c99950e `builtin_contracts/stellar_asset_contract/allowance.rs` (`live_until > max_live_until_ledger` error); Halborn Peridot HAL-13 (bench soroban-3, `u32::MAX` approve); OtterSec Soroban Governor OS-SGR-ADV-04 (allowance view ignores expiry); FYEO Axelar FYEO-AX-SOR-04 and axelarnetwork/axelar-amplifier-stellar@de56e86 (`todo!`/`unimplemented!`); Certora Slender C-2 (0-amount panic in liquidation)

### SOR-43 Missing caller constraints such as slippage and deadline (check-then-act) · default P1
- **What to look for**: swap / exchange / withdrawal compute the output amount from live on-chain state with no `min_out` / `max_in` / `deadline` parameters (Scout detector: `front-running`); the state check and its use are split across two transactions (e.g. `quote` then `execute`, with state changeable in between).
- **Also check**: slippage that exists but cannot protect: a `belief_price` or max-spread check with a hard floor (for example always at least 1%), or one price applied to a whole multi-hop route (bench soroban-4 Phoenix Veridise V-PHX-VUL-012, VUL-013; bench soroban-3 Halborn Peridot HAL-17 for margin swaps). A signed auth entry can be submitted by anyone inside their own transaction, so the bounds must be in the arguments the user signs (SOR-49). Stellar has no public mempool: a front-running finding must state whether it relies on validator ordering or on several transactions in the same ledger.
- **How to confirm**: insert a transaction that changes the pool state before the user's transaction; does the user still trade at the worse price?
- **False positives**: the amount is exactly specified by the user with no price dependency.
- **Fix**:
  ```rust
  if env.ledger().timestamp() > deadline { return Err(Error::Expired); }
  if amount_out < min_out { return Err(Error::SlippageExceeded); }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §7; coinfabrik/scout-audit@f99a7982 24-front-running.md

### SOR-78 SAC `balance()` is not the spendable amount; issuer balance is `i64::MAX`; XLM to a new G-address needs the minimum balance · default P2 (P1 when used in liquidation, payout sweeps or solvency checks)
- **What to look for**:
  - sweeps `let amt = token.balance(&addr); token.transfer(&addr, &to, &amt);` on G-addresses, in routers, wallet-like contracts and SEP-41 consumers;
  - collateral or solvency checks that read `balance()` of a G-address or of the issuer;
  - push payments of small XLM amounts to G-addresses that may have no account yet;
  - flows that call `sac.trust(&user)` assuming it needs no signature.
- **Mechanism** (rs-soroban-env@0c99950e `builtin_contracts/stellar_asset_contract/balance.rs`): for the issuer, `balance()` returns `i64::MAX`, transfers from the issuer mint and transfers to it burn. For native XLM, `balance()` returns the whole account balance, but a transfer can only spend down to the minimum balance (base reserve × (2 + subentries) plus selling liabilities). Trustline balances likewise exclude amounts locked in open DEX offers and are capped by the trustline limit. So `transfer(balance())` traps for most G-accounts. CAP-73 (Protocol 26): an XLM `transfer` to a G-address with no account creates the account only if the amount covers the minimum account balance, otherwise it fails; `trust(address)` creates an unlimited trustline and calls `address.require_auth()`.
- **How to confirm**: `register_stellar_asset_contract_v2(issuer)` and assert `client.balance(&issuer) == i64::MAX`; for native XLM, use a funded G-account on a local quickstart network or a fork test and try `transfer(balance)`; send a small XLM amount to an unfunded G-address.
- **False positives**: only C-addresses hold the balances being read; amounts are user-specified.
- **Fix**: let users specify amounts or compute spendable amounts explicitly; exclude the issuer from collateral and solvency logic; use a pull pattern for XLM payouts to possibly new accounts.
- **Source**: CAP-73 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0073.md); rs-soroban-env@0c99950e `soroban-env-host/src/builtin_contracts/stellar_asset_contract/balance.rs`

### SOR-79 Issuer keeps residual powers: not fully locked, SAC admin handover order, validator freeze · default P2 (P1 when the protocol's trust model says supply is fixed or the admin is a contract)
- **What to look for**: a protocol or token design that claims "fixed supply", "no one can freeze", or "the SAC admin is our contract" for a classic asset, while:
  - the issuer account has master key weight 0 but other signers whose combined weight still meets its thresholds (they can mint by payment, freeze with `set_authorized`, claw back, or change flags outside the contract's role model);
  - thresholds are 0, which makes every weight-1 signer a sole owner rather than a multisig;
  - the issuer was locked **before** `set_admin` handed the SAC to the managing contract, so the admin is stuck on the locked issuer (the issuer is always the first SAC admin);
  - `set_admin` is called without a pending/accept step or warning, or the new admin is a contract whose own roles are weaker;
  - exit paths depend on one ledger entry that validators can freeze by network vote (CAP-77, Protocol 26), while documentation says no party can freeze funds.
- **How to confirm**: read the issuer account on chain (signers, weights, thresholds, `AUTH_*` flags) and the SAC `admin()`; check the order of `set_admin` and the issuer-lock transaction in deployment scripts; list which single entries every withdrawal path must touch.
- **False positives**: the issuer is verifiably locked after `set_admin`; residual issuer powers are disclosed in the trust model and the asset is not used as fixed-supply collateral.
- **Fix**: `set_admin(contract)` first, then remove all other signers and set master weight 0; verify the result on chain; document validator freeze as a trust assumption and avoid a single global entry on exit paths.
- **Source**: stellar/stellar-dev-skill@fb63412 skills/assets/SKILL.md (issuer locking and `set_admin` order), skills/cross-chain/layerzero.md (`sac-manager`); Untangled finding 488 via stellarsecurityportal.com (thresholds 0 with two weight-1 signers); CAP-77 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0077.md)

### SOR-80 Muxed addresses and memos: mux id lost, memo not bound by auth, muxed contract addresses · default P2
- **What to look for**:
  - a token or exchange contract that receives `to: MuxedAddress` and calls `.address()` without recording `.id()` in its accounting or events, so a custodial deposit cannot be attributed to the right sub-account;
  - a custom token whose `transfer` emits a bare `i128` instead of the CAP-67 data map with `to_muxed_id`, so indexers lose the id;
  - off-chain services that credit deposits by transaction memo for Soroban transfers: CAP-67 maps a memo into events only for some classic operations, and before Protocol 22 the memo was not covered by address-credential signatures (stellar-core GHSA-3p8h-7v82-ffvq, front-run and re-memo);
  - logic that assumes a muxed address is always a G-account: CAP-84 (Implemented for Protocol 30, not yet live on mainnet) adds muxed contract addresses;
  - contracts that take `Address` where callers will send muxed addresses (the call fails, CAP-67 makes them different host object types).
- **How to confirm**: call `transfer` with `MuxedAddress` built from an account and an id, then read the emitted event and the contract's records; check that the id appears where the off-chain system expects it.
- **False positives**: the contract never deals with custodial or exchange deposits; ids are deliberately ignored and documented.
- **Fix**: keep `(address, id)` together in events and records; emit the SEP-41 / CAP-67 event shape; credit deposits by mux id in events, not by memo.
- **Source**: CAP-67 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0067.md); CAP-84 (https://github.com/stellar/stellar-protocol/blob/master/core/cap-0084.md); GHSA-3p8h-7v82-ffvq (https://github.com/stellar/stellar-core/security/advisories/GHSA-3p8h-7v82-ffvq); GHSA-pm4j-7r4q-ccg8 (host < 26: MuxedAddress conversion could fail after a caught error); rs-soroban-sdk@bd6cc60f `muxed_address.rs`

### SOR-81 Address kind and asset identity confusion: G vs C, `exists()` vs `executable()`, 32-byte encodings, asset by code · default P2 (P1 when it gates funds, remote authorization or collateral listing)
- **What to look for**:
  - entry points that should accept only contracts (OApp sender, executor, callback target, registry entries) but take any `Address`;
  - validation of a call or upgrade target with `Address::exists()`, which only says the address has an account or contract, not that it runs the expected code; use `executable()` (`Wasm(hash)`, `StellarAsset`, `Account`);
  - cross-chain or signed encodings that serialize an `Address` as its raw 32 bytes and drop the account/contract tag, while local keys keep it, so a G-account and a C-contract with the same bytes map to one remote identity;
  - messenger-specific address strings (strkey vs hex) used as trusted-remote keys;
  - assets identified by code or `Symbol` ("USDC") instead of the SAC contract address or the `code:issuer` pair, so a look-alike asset from another issuer is accepted;
  - protocol-owned addresses (the contract itself, backstop, treasury) accepted as the "user" argument (W3-97).
- **How to confirm**: pass a G-address where a contract is expected; deploy a classic asset with the same code from another issuer (`register_stellar_asset_contract_v2(other_issuer)`) and try to list or deposit it; decode the cross-chain encoding of a G- and a C-address with equal bytes.
- **False positives**: the address comes from an allowlist keyed by contract address; encodings keep the `ScAddress` type tag (XDR of the `Address`).
- **Fix**: check `executable()`; key assets by SAC address; encode addresses with their type tag (`address.to_xdr(&env)` or strkey); reject protocol-owned addresses as user arguments.
- **Source**: LayerZero Stellar endpoint Code4rena NC-02 / NC-08 (https://code4rena.com/reports/2026-04-layerzero-stellar-endpoint); Certora Spectra Bridge M-02 (https://certora.cdn.prismic.io/certora/ail5tAeQX7-eXLdH_Certora-SpectraBridge-AuditReport.pdf); Zellic Volta wallet 3.1; CAP-68; rs-soroban-sdk@bd6cc60f `address.rs` `executable` / `exists`
