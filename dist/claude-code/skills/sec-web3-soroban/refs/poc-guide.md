# Soroban PoC guide (soroban-sdk testutils)

Use together with [../SKILL.md](../SKILL.md). Goal: every P0/P1 finding has a runnable `cargo test` proving **impact** (balance change, admin replaced, function permanently failing), not just "the call did not error".

Rewritten from stellar/stellar-dev-skill@313832e9 skills/smart-contracts/testing.md (Apache-2.0), combined with the public soroban-sdk testutils API. API names differ slightly across major SDK versions; follow the documentation for the project's pinned `soroban-sdk` version.

Build with the toolchain the project pins (`rust-toolchain.toml`); from SDK 28 build contracts with `stellar contract build` (stellar-cli 25.2+), because plain `cargo build --target wasm32v1-none` stops with an error.

## 1. Base skeleton

```toml
# Cargo.toml
[dev-dependencies]
soroban-sdk = { workspace = true, features = ["testutils"] }
```

```rust
// src/test.rs, with `mod test;` in lib.rs
#![cfg(test)]
extern crate std;

use soroban_sdk::{
    testutils::{Address as _, AuthorizedFunction, AuthorizedInvocation, Ledger as _},
    Address, Env, IntoVal, Symbol,
};
use crate::{Contract, ContractClient};

fn setup() -> (Env, Address, ContractClient<'static>, Address) {
    let env = Env::default();                 // mainnet CPU/memory limits already enabled (SDK 25+)
    let admin = Address::generate(&env);
    let id = env.register(Contract, (admin.clone(),)); // second argument = __constructor arguments
    let client = ContractClient::new(&env, &id);
    (env, id, client, admin)
}
```

## 2. Why `mock_all_auths()` hides vulnerabilities

`env.mock_all_auths()` makes every subsequent `require_auth` / `require_auth_for_args` pass:

- The contract **does not call** `require_auth` at all -> the test passes (SOR-01 is invisible).
- The contract calls `require_auth` on the **wrong address** (`admin` from the arguments) -> the test passes (SOR-02 is invisible).
- The contract binds the **wrong argument set** (`require_auth_for_args`) -> the test passes (SOR-04 is invisible).

So `mock_all_auths` is only suitable for "business logic" tests; every security-relevant path must also have one of the three kinds of tests below.

### 2.1 No mocking: prove authorization is missing

```rust
#[test]
fn poc_anyone_can_withdraw() {
    let (env, _id, client, _admin) = setup();
    let victim = Address::generate(&env);
    // ...first set up state with mock_all_auths (deposit for victim), then:
    env.set_auths(&[]);                       // clear mocks; subsequent calls carry no authorization
    let res = client.try_withdraw(&victim, &100);
    assert!(res.is_ok(), "if this succeeds, withdraw does not require victim's authorization -> SOR-01");
}
```

> After the fix, change this test to `assert!(res.is_err())` and keep it as a regression test.

### 2.2 Assert `env.auths()`: prove the authorized party is correct

`env.auths()` records only the **most recent** top-level call; any later call (including read-only ones) overwrites it, so assert immediately after the call under test.

```rust
#[test]
fn withdraw_requires_exactly_user_auth() {
    let (env, id, client, _admin) = setup();
    env.mock_all_auths();
    let user = Address::generate(&env);
    // ... set up balances
    client.withdraw(&user, &100);
    assert_eq!(
        env.auths(),
        std::vec![(
            user.clone(),
            AuthorizedInvocation {
                function: AuthorizedFunction::Contract((
                    id.clone(),
                    Symbol::new(&env, "withdraw"),
                    (user.clone(), 100_i128).into_val(&env),
                )),
                sub_invocations: std::vec![],
            }
        )]
    );
}
```

If there is a downstream `token.transfer`, write the expected sub-invocation in `sub_invocations`; a missing or extra sub-invocation should fail the test.

### 2.3 `mock_auths`: approve only specific calls

```rust
use soroban_sdk::testutils::{MockAuth, MockAuthInvoke};

env.mock_auths(&[MockAuth {
    address: &user,
    invoke: &MockAuthInvoke {
        contract: &id,
        fn_name: "withdraw",
        args: (&user, 100_i128).into_val(&env),
        sub_invokes: &[],
    },
}]);
assert!(client.try_withdraw(&user, &100).is_ok());
// switch to the attacker address / different arguments -> should fail
assert!(client.try_withdraw(&user, &101).is_err());
```

### 2.4 Intermediate-layer replay (SOR-03)

Symptom: the test only passes under `env.mock_all_auths_allowing_non_root_auth()` - meaning the first `require_auth` for some address happens in a non-root call (e.g. an inner `token.transfer`) and the outer entry point does not authenticate. How to write the PoC:

1. Use `mock_auths` to approve only the **inner** call for `victim` (`MockAuthInvoke { contract: &token_id, fn_name: "transfer", .. }`), simulating an authorization the victim pre-signed for another operation;
2. Call the outer `settle(victim, ..)` as the attacker;
3. If it succeeds and the victim's balance decreases -> the vulnerability is confirmed.

## 3. State, time, and TTL

```rust
use soroban_sdk::testutils::storage::Persistent as _;

env.ledger().set_timestamp(1_700_000_000);
env.ledger().set_sequence_number(1_000);

let ttl = env.as_contract(&id, || env.storage().persistent().get_ttl(&DataKey::Balance(user.clone())));
// Go past the temporary TTL to verify SOR-18 / SOR-21 / SOR-24
env.ledger().with_mut(|l| l.sequence_number += ttl + 1);
```

Read/write contract storage directly (to set up extreme state): `env.as_contract(&id, || env.storage().instance().set(&k, &v));`

## 4. Tokens: real SAC

```rust
use soroban_sdk::token::{StellarAssetClient, TokenClient};

let issuer = Address::generate(&env);
let sac = env.register_stellar_asset_contract_v2(issuer.clone());
let token = TokenClient::new(&env, &sac.address());
let token_admin = StellarAssetClient::new(&env, &sac.address());
env.mock_all_auths();
token_admin.mint(&user, &1_000_0000000);

// SOR-36 / SOR-40: after freeze or clawback, does the protocol flow get stuck, do the books stop balancing
token_admin.set_authorized(&user, &false);
token_admin.clawback(&vault_id, &500);
```

clawback requires the asset to have the corresponding flag enabled; set issuer flags per the SDK documentation.

## 5. Malicious external contracts (SOR-37 / SOR-38 / SOR-45)

```rust
#[soroban_sdk::contract]
pub struct EvilOracle;

#[soroban_sdk::contractimpl]
impl EvilOracle {
    pub fn lastprice(_env: Env, _asset: Asset) -> Option<PriceData> {
        Some(PriceData { price: i128::MAX, timestamp: 0 }) // stale + abnormal value
    }
}

let evil = env.register(EvilOracle, ());
let res = client.try_borrow(&user, &evil, &amount);
```

## 6. DoS / resources (SOR-19 / SOR-20 / SOR-34)

```rust
for _ in 0..N { client.add_order(&Address::generate(&env), &1); }
let res = client.try_settle_all();
assert!(res.is_err(), "at N={} resource limits are exceeded -> permanent DoS", N);
std::println!("{:?}", env.cost_estimate().resources());
```

Do not call `disable_resource_limits()` in a PoC; it hides DoS.

## 7. Cross-contract: real WASM

```rust
mod dep { soroban_sdk::contractimport!(file = "../dep/target/wasm32v1-none/release/dep.wasm"); }
let dep_id = env.register(dep::WASM, ());
```

Upgrade rehearsal: pull the live version with `stellar contract fetch --id C... --out-file old.wasm`, write data with the old version first, then call `upgrade` to the new hash (`env.deployer().upload_contract_wasm(new_wasm)`) and read it back (SOR-13).

## 8. Signed entries, snapshots and limits

- **Non-root matching (SOR-49)**: give the user one `MockAuth` for `pool.swap(..)` and call it from a registered `Evil` contract that moves the price first; the call succeeding with a worse fill is the PoC.
- **Real signatures (SOR-55, SOR-58~63)**: build `SorobanAuthorizationEntry` values signed in the test (ed25519 keys from `ed25519_dalek` in dev-dependencies, or the account's own test helper) and pass them with `env.set_auths(&[..])`; this exercises `__check_auth` with real `signature_payload` instead of mocks.
- **Same timestamp across ledgers (SOR-73)**: `env.ledger().set_sequence_number(n + 1)` while keeping `set_timestamp(t)`.
- **Real network state**: `Env::from_ledger_snapshot_file(..)` after `stellar snapshot create` ([method-snapshot-fork.md](method-snapshot-fork.md)); only in live mode.
- **What unit tests do not enforce**: footprints and the restore list (SOR-76), and fees. Argue those from code and `env.cost_estimate().resources()`.

## 9. Report attachments

- Test function name and the output of `cargo test <name> -- --nocapture`;
- Quantified impact (balances before/after, the replaced admin);
- After the fix, the same test with the assertion reversed, as a regression test: the exploit test fails and a `test_fixed_*` test (same steps, asserting the failure or an unprofitable outcome) passes.
