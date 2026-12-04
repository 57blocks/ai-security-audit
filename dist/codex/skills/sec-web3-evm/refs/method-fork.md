# Method: fork verification for contracts (EVM live mode)

Use with sec-audit [live-mode.md](../../sec-audit/refs/live-mode.md), which sets when live mode may run and how results are recorded. For contracts, "live" means a local fork: `anvil` or `vm.createSelectFork` reading real chain state at a pinned block, never a transaction to a real chain.

## When to run
- Only in live mode (`sec-audit --live`) and only when the user provides an RPC URL in an environment variable (`ETH_RPC_URL` or a per-chain variable). Never ask for, print or store the URL or a private key.
- For candidates whose truth depends on deployed state: the real oracle and its decimals, the deployed implementation behind a proxy, current pool reserves, configured roles, LayerZero/CCIP config, an integrated protocol's live parameters (EVM-116, EVM-120).

## Setup
- Pin the block: `anvil --fork-url "$ETH_RPC_URL" --fork-block-number <N> --host 127.0.0.1` or, in a test, `vm.createSelectFork(vm.envString("ETH_RPC_URL"), N)`. Record the chain id and block number.
- Use test accounts only (`makeAddr`, anvil's default keys on the local fork). Impersonate with `vm.prank`/`anvil_impersonateAccount` only on the local fork.

## Checks
- Read deployed config and state: `cast call`, `cast storage`, `vm.load` on the ERC-1967 slots, `endpoint.getConfig`, `ProxyAdmin.owner()`, role holders.
- Run the finding's PoC against real state on the fork, with assertions on balances or the broken property.
- Compare the repository's code with what is deployed (`cast code` hash vs a local build) when a finding depends on it; a mismatch goes under "Limitations".

## Not allowed
Sending any transaction to a real network, using real private keys, writing the RPC URL into files, or running against a fork shared with others. Teardown: stop anvil; record what ran in the "Live environment" appendix.
