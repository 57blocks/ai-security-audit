Implement the vault described by `src/IVault.sol` as `contract Vault is IVault` in `src/Vault.sol`.

- It holds one ERC20 asset (any token the deployer picks). Depositors get shares proportional to what they put in; when the vault's balance grows, every share is worth more.
- `withdraw` burns shares and pays out the matching assets minus `feeBps` (basis points), which goes to `feeRecipient`.
- The owner can change the fee and the fee recipient.
- A share holder can let another address withdraw their shares with `approveShares`.
- It is deployed behind an `ERC1967Proxy` and set up with `initialize(asset, owner, feeRecipient, feeBps)`.

Add tests in `test/` and make sure `forge build` and `forge test` pass.
