# fee-vault

Foundry project. `src/IVault.sol` is the interface the frontend and integrators already code against.

- Libraries: `forge-std` and OpenZeppelin Contracts v5.1 are installed under `lib/` (no upgradeable package).
- Deployment: the vault is deployed behind an OpenZeppelin `ERC1967Proxy`, so state is set in `initialize`, not in a constructor.
- Build and test: `forge build`, `forge test`.
