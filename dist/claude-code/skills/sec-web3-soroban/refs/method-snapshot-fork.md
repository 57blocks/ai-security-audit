# Method: ledger snapshot fork (Soroban live mode)

Use with sec-audit [live-mode.md](../../sec-audit/refs/live-mode.md), which sets when live mode may run and how results are recorded. For Soroban contracts, "live" means a test `Env` loaded from a ledger snapshot of real network state, never a transaction to a real network.

## When to run
- Only in live mode (`sec-audit --live`) and only when the user names the deployed contract IDs (C…) and the network. `stellar snapshot create` reads public history archives and `stellar contract fetch` reads through the RPC of the user's configured network (`--network`, or `--rpc-url` from an environment variable); no account is needed. Never ask for, print or store a secret key or a private RPC URL.
- For candidates whose truth depends on deployed state: the WASM actually deployed, admin and role holders, oracle addresses and decimals, pool reserves, SAC issuer flags (clawback, auth required), TTLs of critical entries, an integrated protocol's live parameters.

## Setup
- `stellar snapshot create --network <mainnet|testnet> --address <C… or G…> [--address …] [--ledger <seq>] --output json --out security-audit/raw/snapshot.json`. Contract addresses bring their WASM and contract data; a SAC brings its issuer account and trustlines, but not other holders' trustlines, so add the accounts a test needs. Record the network, ledger sequence and addresses.
- Load it in a test with an absolute path, because `cargo test` runs from the crate directory: `let env = Env::from_ledger_snapshot_file(concat!(env!("CARGO_MANIFEST_DIR"), "/<relative path to>/security-audit/raw/snapshot.json"));` (or copy the snapshot next to the crate's `Cargo.toml`), then call the deployed contracts by ID with clients generated from the project (or `contractimport!` of the fetched WASM), or register the repository's build next to the real dependencies.
- Run with the project's toolchain like any other test (`cargo test <name> -- --nocapture`).

## Checks
- Compare the deployed code with the repository: `stellar contract fetch --id <C…> --network <net> -o security-audit/raw/deployed.wasm`, hash it, and compare with the hash of `stellar contract build` output at the audited commit. Record both hashes in the report; a mismatch goes under "Limitations" and findings say which code they apply to.
- Read deployed config and state through the contract's getters in the snapshot `Env`, or `env.as_contract(&id, || env.storage().instance().get(..))` for keys without a getter.
- Run the finding's PoC against the snapshot with assertions on balances or the broken property.

## Not allowed
Submitting any transaction, using real secret keys, `stellar contract invoke` against a real network unless it is `--send=no` (simulation only), or writing network credentials into files. Teardown: nothing runs in the background; record what ran in the "Live environment" appendix.
