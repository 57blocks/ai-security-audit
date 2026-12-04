# Card web3/access-lifecycle: who may change the contract, and how it is born, upgraded and paused

**Use when** adding or changing any function that writes state other than the caller's own position: admin and role functions, mint and burn, `set*` parameter setters, rescue and sweep, initialize and reinitialize, upgrade entry points, pause and unpause, ownership and role transfer; and when writing the deploy script.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Every state-changing function has an explicit guard, or an explicit reason it has none.** List each new external entry point: either it is gated by a named role, or it acts only on the caller's own assets and checks their balance. A public function without a guard carries a comment saying why. (W3-01)
2. **One guarded write path per critical variable.** Fee, oracle, treasury, cap, role and implementation are written through one internal setter that holds the check; no second function (batch, migrate, override, helper made public) writes the same variable with a weaker guard. (W3-02)
3. **Separate roles by power, and keep the role graph acyclic.** Upgrade, parameters, pause, keeper and minter are distinct roles; an operational role never administers itself; every grant has a revoke path held by a higher role; the admin role belongs to a multisig, the upgrade and parameter roles to a timelock. (W3-03, W3-117, W3-09)
4. **Ownership and admin transfer in two steps, never to zero, never renounced by accident.** New owner must accept; critical address setters reject the zero address; renounce is disabled or cannot remove the last admin. (W3-04, W3-05)
5. **Initialize exactly once, and only through the deployer's transaction.** The initializer has a one-time flag; the bare implementation is locked so nobody can initialize it; the proxy (or program, or contract instance) is created and initialized in the same transaction; every parent initializer is called. A version-2 initializer runs once, behind the admin role. (W3-07, W3-08, W3-10)
6. **Upgrades are authorized and keep state compatible.** The upgrade entry point checks the upgrade role (not "any caller" and not an empty check); storage is only appended, never reordered or retyped; the new version's initializer runs in the same upgrade call. (W3-09, W3-10)
7. **Pause stops risk-increasing actions only.** Deposit, borrow, mint and open are pausable; withdraw, repay, collateral top-up, close and claim stay available (or have their own separately justified switch). A fast pauser role can pause; unpause needs the admin. (W3-49, W3-50)
8. **Parameter setters are bounded, evented, settled and delayed.** Each setter enforces a hard-coded upper and lower bound, emits old and new value, settles accruals at the old value before switching, writes every field it validated, and goes through a delay when it changes what users pay or receive on funds already in the contract. (W3-27, W3-47, W3-51, W3-64)
9. **Privileged parties cannot take user funds.** Rescue and sweep exclude the assets users deposited; minting is capped; no admin function moves a user's balance. (W3-46)
10. **The deploy script ends in the intended state.** Roles are handed to the multisig and timelock and the deployer's roles revoked in the script; the deploy key is not a plaintext key in the repo or env file; an old version being replaced is paused and its roles revoked. (W3-48, W3-93)

## Template
```text
roles: ADMIN (multisig), UPGRADER (timelock), PARAMS (timelock), PAUSER (single signer, pause only)

constructor / implementation:  lock_initializers()                # 5  implementation can never be initialized
deploy:                        create_proxy(impl, encode(initialize, args))   # 5  one transaction
initialize(args) once:                                            # 5
  require(all addresses != zero)                                  # 4
  init_parents(); grant(ADMIN, multisig); grant(UPGRADER, timelock); grant(PAUSER, pauser)
authorize_upgrade(new_impl): require(has(UPGRADER, caller))       # 6

deposit(...)  when_not_paused      withdraw(...)  # no pause check # 7
pause()  requires PAUSER           unpause()  requires ADMIN        # 7

queue_fee(new) requires PARAMS:                                   # 8
  require(MIN_FEE <= new <= MAX_FEE)
  pending = new; eta = now + DELAY; emit FeeQueued(old, new, eta)
apply_fee() requires PARAMS:
  require(eta != 0 and now >= eta)
  accrue()                          # settle at the old rate first
  emit FeeApplied(old, pending); fee = pending; eta = 0

rescue(token, amount) requires ADMIN:
  require(token not in user_assets) or require(amount <= balance - total_user_liabilities)   # 9
```

## Wrong vs right
```solidity
// Wrong: anyone initializes the implementation or front-runs the proxy; anyone upgrades; pause traps users
constructor() {}
function initialize(address owner_) external { owner = owner_; }
function _authorizeUpgrade(address) internal override {}
function withdraw(uint256 a) external whenNotPaused { ... }
function setFee(uint256 f) external onlyOwner { fee = f; }

// Right
constructor() { _disableInitializers(); }
function initialize(address admin) external initializer { __AccessControl_init(); _grantRole(DEFAULT_ADMIN_ROLE, admin); }
function _authorizeUpgrade(address) internal override onlyRole(UPGRADER_ROLE) {}
function withdraw(uint256 a) external { ... }                      // exits never pause
function queueFee(uint16 f) external onlyRole(PARAMS_ROLE) {
    if (f > MAX_FEE_BPS) revert FeeTooHigh(f);
    pendingFee = f; feeEta = uint64(block.timestamp) + FEE_DELAY; emit FeeQueued(fee, f, feeEta);
}
// deploy: new ERC1967Proxy(address(impl), abi.encodeCall(Pool.initialize, (admin)))
```

## Negative tests to write
- A stranger calls every new privileged function (setters, mint, rescue, pause, unpause, upgrade) → reverts with the role error; state unchanged.
- `initialize` a second time on the proxy → reverts. `initialize` on the bare implementation → reverts.
- Upgrade from a non-upgrader → reverts; upgrade from the upgrader → new initializer has run, old state reads back unchanged.
- Pause, then withdraw, repay and claim → succeed; deposit and borrow → revert. The pauser calls unpause → reverts.
- Setter with `max + 1`, with zero address, and an apply before the delay → revert; a valid set emits the event and every field reads back.
- `transferOwnership` alone does not change the owner until `acceptOwnership` by the new owner; `renounceOwnership` reverts.
- Rescue of the deposit token beyond the surplus → reverts.

Chain specifics (OpenZeppelin `AccessControl`, `Ownable2Step`, `Initializable`, UUPS, `Pausable`): [evm/fw-solidity.md](../evm/fw-solidity.md), section "access-lifecycle".
