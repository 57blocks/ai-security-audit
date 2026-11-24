# Solidity secure patterns (Foundry, OpenZeppelin v5)

Solidity `^0.8.24` (0.8.2x), Foundry, OpenZeppelin Contracts and Contracts Upgradeable v5.1. One section per card in [web3/](../web3/): read the card for the requirements, then use the code here. Every snippet below compiles with solc 0.8.26 against OZ v5.1.0 (`evm_version = "cancun"` for the transient guard).

OZ v5 names that differ from v4 and that agents get wrong: `Ownable(initialOwner)` takes the owner in the constructor; errors are custom (`OwnableUnauthorizedAccount`, `AccessControlUnauthorizedAccount`, `InvalidInitialization`, `EnforcedPause`); `Math.Rounding.Floor` / `Ceil` (not `Down` / `Up`); `safeIncreaseAllowance` and `forceApprove` replace `safeApprove`; `ReentrancyGuardTransient` exists from 5.1; `Pausable` and `ReentrancyGuard` moved to `utils/`; hooks are `_update` (no `_beforeTokenTransfer`); upgradeable contracts use ERC-7201 namespaced storage.

## access-lifecycle
```solidity
import {Initializable} from "@openzeppelin/contracts-upgradeable/proxy/utils/Initializable.sol";
import {UUPSUpgradeable} from "@openzeppelin/contracts-upgradeable/proxy/utils/UUPSUpgradeable.sol";
import {AccessControlUpgradeable} from "@openzeppelin/contracts-upgradeable/access/AccessControlUpgradeable.sol";
import {PausableUpgradeable} from "@openzeppelin/contracts-upgradeable/utils/PausableUpgradeable.sol";
import {ERC1967Proxy} from "@openzeppelin/contracts/proxy/ERC1967/ERC1967Proxy.sol";
import {Ownable, Ownable2Step} from "@openzeppelin/contracts/access/Ownable2Step.sol";

contract PoolV1 is Initializable, UUPSUpgradeable, AccessControlUpgradeable, PausableUpgradeable {
    bytes32 public constant UPGRADER_ROLE = keccak256("UPGRADER_ROLE"); // timelock
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");     // fast signer, pause only
    bytes32 public constant PARAMS_ROLE = keccak256("PARAMS_ROLE");     // timelock
    uint16 public constant MAX_FEE_BPS = 1_000;
    uint64 public constant FEE_DELAY = 2 days;

    uint16 public feeBps;
    uint16 public pendingFeeBps;
    uint64 public pendingFeeEta;
    address public treasury;

    event FeeQueued(uint16 oldFee, uint16 newFee, uint64 eta);
    event FeeApplied(uint16 oldFee, uint16 newFee);
    event TreasuryUpdated(address oldTreasury, address newTreasury);
    error ZeroAddress();
    error FeeTooHigh(uint16 fee);
    error NotReady(uint64 eta);
    error NothingQueued();

    /// @custom:oz-upgrades-unsafe-allow constructor
    constructor() {
        _disableInitializers(); // the implementation can never be initialized
    }

    function initialize(address admin, address timelock, address pauser, address treasury_) external initializer {
        if (admin == address(0) || timelock == address(0) || pauser == address(0) || treasury_ == address(0)) {
            revert ZeroAddress();
        }
        __AccessControl_init();
        __Pausable_init();
        __UUPSUpgradeable_init();
        _grantRole(DEFAULT_ADMIN_ROLE, admin); // multisig
        _grantRole(UPGRADER_ROLE, timelock);
        _grantRole(PARAMS_ROLE, timelock);
        _grantRole(PAUSER_ROLE, pauser);
        treasury = treasury_;
        feeBps = 100;
    }

    function _authorizeUpgrade(address) internal override onlyRole(UPGRADER_ROLE) {}

    function pause() external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(DEFAULT_ADMIN_ROLE) { _unpause(); }

    function deposit(uint256 amount) external whenNotPaused { /* risk-increasing: pausable */ }
    function withdraw(uint256 amount) external { /* exits are never whenNotPaused */ }

    function queueFee(uint16 newFee) external onlyRole(PARAMS_ROLE) {
        if (newFee > MAX_FEE_BPS) revert FeeTooHigh(newFee);
        pendingFeeBps = newFee;
        pendingFeeEta = uint64(block.timestamp) + FEE_DELAY;
        emit FeeQueued(feeBps, newFee, pendingFeeEta);
    }

    function applyFee() external onlyRole(PARAMS_ROLE) {
        uint64 eta = pendingFeeEta;
        if (eta == 0) revert NothingQueued();
        if (block.timestamp < eta) revert NotReady(eta);
        _accrue(); // settle at the old rate first
        emit FeeApplied(feeBps, pendingFeeBps);
        feeBps = pendingFeeBps;
        pendingFeeEta = 0;
    }

    function setTreasury(address t) external onlyRole(PARAMS_ROLE) {
        if (t == address(0)) revert ZeroAddress();
        emit TreasuryUpdated(treasury, t);
        treasury = t;
    }

    function _accrue() internal { /* settle fees and interest up to now */ }
}

contract PoolV2 is PoolV1 {
    uint256 public newParam; // appended after every V1 variable, never inserted

    function initializeV2(uint256 p) external reinitializer(2) onlyRole(DEFAULT_ADMIN_ROLE) {
        newParam = p;
    }
}

library DeployPool {
    // Deploy and initialize in one transaction: initialize() cannot be front-run.
    function deploy(address admin, address timelock, address pauser, address treasury) internal returns (PoolV1) {
        PoolV1 impl = new PoolV1();
        ERC1967Proxy proxy = new ERC1967Proxy(
            address(impl), abi.encodeCall(PoolV1.initialize, (admin, timelock, pauser, treasury))
        );
        return PoolV1(address(proxy));
    }
}

contract Registry is Ownable2Step {
    error RenounceDisabled();

    constructor(address initialOwner) Ownable(initialOwner) {}

    function renounceOwnership() public view override onlyOwner {
        revert RenounceDisabled();
    }
}
```
Upgrade with `upgradeToAndCall(newImpl, abi.encodeCall(PoolV2.initializeV2, (p)))` so the new initializer runs in the same call. When one admin must be able to hand over safely, `AccessControlDefaultAdminRulesUpgradeable` gives a delayed two-step admin transfer.

**Pitfalls**
- Implementation constructor without `_disableInitializers()`, or a public `initialize` with no `initializer` modifier. (EVM-07, W3-07)
- A parent contract's init uses `initializer` instead of `onlyInitializing`, or a `__X_init()` is skipped. (EVM-12)
- Empty `_authorizeUpgrade` with no modifier, or `onlyOwner` where the owner is an EOA. (EVM-09, W3-09)
- Upgrading to an implementation that does not inherit `UUPSUpgradeable` locks the proxy forever; run the upgrade in a fork test. (EVM-10)
- Inserting, reordering or retyping state variables between versions; switching between sequential and namespaced storage. (EVM-08, W3-10)
- An override (`transfer`, `withdraw`, `mint`) drops the parent's modifier; check every override keeps the guard. Modifier order matters (`nonReentrant` first). (EVM-15, EVM-117)
- `tx.origin` for authorization. (EVM-13)
- Deploy script that deploys the proxy and initializes in a second transaction, or leaves the deployer holding roles. (W3-08, EVM-93, EVM-96)
- Transparent proxy: in v5 the `ProxyAdmin` is created by the proxy and owned by the address you pass; passing an existing `ProxyAdmin` makes it unusable. (EVM-99)
- Clones (`Clones.clone`) not initialized in the same transaction. (EVM-97)

## accounting
```solidity
import {IERC20, ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {ERC4626} from "@openzeppelin/contracts/token/ERC20/extensions/ERC4626.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";
import {SafeCast} from "@openzeppelin/contracts/utils/math/SafeCast.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

// Prefer the standard: OZ ERC4626 already rounds in the vault's favour; add the offset and a cap.
contract SafeVault is ERC4626 {
    uint256 public immutable cap;

    constructor(IERC20 asset_, uint256 cap_) ERC20("Vault Share", "vSHR") ERC4626(asset_) {
        cap = cap_;
    }

    function _decimalsOffset() internal pure override returns (uint8) {
        return 6; // virtual shares: inflation needs a donation ~1e6x the victim's deposit
    }

    function maxDeposit(address) public view override returns (uint256) {
        uint256 assets = totalAssets();
        return assets >= cap ? 0 : cap - assets;
    }

    function maxMint(address receiver) public view override returns (uint256) {
        return convertToShares(maxDeposit(receiver)); // same cap on the mint path
    }
}

// Hand-written ledger: internal totals, explicit rounding, priced before funds arrive, fee on the net.
contract ShareLedger is ReentrancyGuard {
    using SafeERC20 for IERC20;
    using Math for uint256;

    IERC20 public immutable asset;
    uint256 public constant FEE_BPS = 30;
    uint256 public constant BPS = 10_000;
    uint256 internal constant VIRTUAL_SHARES = 1e6;
    uint256 internal constant VIRTUAL_ASSETS = 1;
    uint256 public constant MIN_DEPOSIT = 1e3;

    uint256 public totalAssets; // never balanceOf(this)
    uint256 public totalShares;
    uint256 public feesAccrued;
    mapping(address => uint256) public sharesOf;

    error ZeroShares();
    error ZeroAssets();
    error BelowMinimum();
    error SameAccount();
    error InsufficientShares();

    constructor(IERC20 asset_) {
        asset = asset_;
    }

    function _toShares(uint256 assets, Math.Rounding r) internal view returns (uint256) {
        return assets.mulDiv(totalShares + VIRTUAL_SHARES, totalAssets + VIRTUAL_ASSETS, r);
    }

    function _toAssets(uint256 shares, Math.Rounding r) internal view returns (uint256) {
        return shares.mulDiv(totalAssets + VIRTUAL_ASSETS, totalShares + VIRTUAL_SHARES, r);
    }

    function deposit(uint256 assets) external nonReentrant returns (uint256 shares) {
        if (assets < MIN_DEPOSIT) revert BelowMinimum(); // only when the spec allows a minimum; otherwise rely on the zero-shares check
        uint256 fee = assets.mulDiv(FEE_BPS, BPS, Math.Rounding.Ceil); // fee rounds up
        uint256 net = assets - fee;
        shares = _toShares(net, Math.Rounding.Floor); // before the transfer, on the net amount
        if (shares == 0) revert ZeroShares();

        uint256 before = asset.balanceOf(address(this));
        asset.safeTransferFrom(msg.sender, address(this), assets);
        if (asset.balanceOf(address(this)) - before != assets) revert ZeroAssets(); // this vault's asset is fixed and has no transfer fee; when listed tokens may charge one, credit the measured delta instead of reverting

        totalAssets += net;
        feesAccrued += fee;
        totalShares += shares;
        sharesOf[msg.sender] += shares;
    }

    function redeem(uint256 shares) external nonReentrant returns (uint256 assets) {
        if (shares > sharesOf[msg.sender]) revert InsufficientShares();
        assets = _toAssets(shares, Math.Rounding.Floor); // user receives less, never more
        if (assets == 0) revert ZeroAssets();
        sharesOf[msg.sender] -= shares;
        totalShares -= shares;
        totalAssets -= assets;
        asset.safeTransfer(msg.sender, assets);
    }

    function withdraw(uint256 assets) external nonReentrant returns (uint256 shares) {
        shares = _toShares(assets, Math.Rounding.Ceil); // shares burned round up
        if (shares > sharesOf[msg.sender]) revert InsufficientShares();
        sharesOf[msg.sender] -= shares;
        totalShares -= shares;
        totalAssets -= assets;
        asset.safeTransfer(msg.sender, assets);
    }

    function transferShares(address to, uint256 shares) external {
        if (to == msg.sender) revert SameAccount();
        sharesOf[msg.sender] -= shares; // debit stored, then credit
        sharesOf[to] += shares;
    }

    function surplus() public view returns (uint256) {
        return asset.balanceOf(address(this)) - totalAssets - feesAccrued; // donations: sweep, never reprice
    }
}
```
Reward checkpoint, debt rounding, caps with pending amounts and narrow types:
```solidity
contract StakingRewards {
    using SafeCast for uint256;

    uint256 internal constant ACC = 1e18;
    uint256 public accRewardPerShare;
    uint256 public totalStaked;
    uint256 public cap;
    uint256 public pendingMint;
    uint128 public totalDebt;
    mapping(address => uint256) public balanceOf;
    mapping(address => uint256) public rewardDebt;
    mapping(address => uint256) public owed;

    function _settle(address a) internal { // before the balance changes
        owed[a] += balanceOf[a] * accRewardPerShare / ACC - rewardDebt[a];
    }

    function _resetDebt(address a) internal { // after the balance changes
        rewardDebt[a] = balanceOf[a] * accRewardPerShare / ACC;
    }

    function _move(address from, address to, uint256 amt) internal {
        _settle(from);
        _settle(to);
        balanceOf[from] -= amt;
        balanceOf[to] += amt;
        _resetDebt(from);
        _resetDebt(to);
    }

    function _notifyReward(uint256 amount) internal {
        require(totalStaked > 0, "no stakers"); // nobody to accrue to: keep it pending instead
        accRewardPerShare += amount * ACC / totalStaked;
    }

    function _toDebtShares(uint256 assets, uint256 totalBorrowAssets, uint256 totalBorrowShares)
        internal pure returns (uint256)
    {
        return Math.mulDiv(assets, totalBorrowShares + 1e6, totalBorrowAssets + 1, Math.Rounding.Ceil); // debt up
    }

    function _checkCap(uint256 amount) internal view {
        require(totalStaked + pendingMint + amount <= cap, "cap"); // pending counts
    }

    function _addDebt(uint256 amount) internal {
        totalDebt += amount.toUint128(); // SafeCast, never uint128(amount)
    }
}
```
For an ERC20 receipt token, put `_settle` / `_resetDebt` in the `_update(from, to, value)` override so transfers, mints and burns all checkpoint.

**Pitfalls**
- Custom ERC4626 math without the offset, or `previewDeposit`/`previewWithdraw` rounding the wrong way; `maxDeposit`/`maxWithdraw` that ignore caps and pauses. (EVM-46, EVM-47, W3-22, W3-18)
- Shares computed from `totalAssets()` after `safeTransferFrom` already raised `balanceOf`. (EVM-122, W3-115)
- `uint128(x)`, `int256(x)` and similar casts without `SafeCast`; arithmetic inside `unchecked` that can overflow. (EVM-28, EVM-29, W3-21)
- `address(this).balance` or `balanceOf(this)` in an invariant: force-sent ETH and donations break it. (EVM-32, W3-23, W3-42)
- `withdraw(assets, receiver, owner)` / `redeem` without spending the owner's share allowance when `msg.sender != owner`. (EVM-107)
- Fee taken on the gross amount but shares priced on the gross too. (W3-63)

## external-calls
```solidity
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {ReentrancyGuardTransient} from "@openzeppelin/contracts/utils/ReentrancyGuardTransient.sol";
import {Address} from "@openzeppelin/contracts/utils/Address.sol";
import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";

interface IFlashLender {
    function flashLoan(address receiver, address token, uint256 amount, bytes calldata data) external;
}

interface IRouter {
    function swap(address tokenIn, address tokenOut, uint256 amountIn, uint256 minOut, address to)
        external returns (uint256);
}

contract Treasury is ReentrancyGuardTransient, Ownable {
    using SafeERC20 for IERC20;

    mapping(address token => bool) public allowedToken;
    mapping(address => bool) public allowedRouter;
    mapping(address token => mapping(address user => uint256)) public balances;
    mapping(address => uint256) public owedEth;
    address public immutable lender;
    bool private _flashActive;

    error TokenNotAllowed(address token);
    error RouterNotAllowed(address router);
    error Insufficient();
    error ZeroAmount();
    error BadCaller();
    error BadInitiator();
    error UnexpectedFlash();

    constructor(address owner_, address lender_) Ownable(owner_) {
        lender = lender_;
    }

    function deposit(address token, uint256 amount) external nonReentrant {
        if (!allowedToken[token]) revert TokenNotAllowed(token);
        if (amount == 0) revert ZeroAmount();
        IERC20 t = IERC20(token);
        uint256 before = t.balanceOf(address(this));
        t.safeTransferFrom(msg.sender, address(this), amount);
        balances[token][msg.sender] += t.balanceOf(address(this)) - before; // measured delta
    }

    function withdraw(address token, uint256 amount) external nonReentrant {
        uint256 bal = balances[token][msg.sender];
        if (amount == 0 || amount > bal) revert Insufficient(); // checks
        balances[token][msg.sender] = bal - amount;              // effects
        IERC20(token).safeTransfer(msg.sender, amount);          // interaction
    }

    function swap(address router, address tokenIn, address tokenOut, uint256 amountIn, uint256 minOut)
        external nonReentrant returns (uint256 out)
    {
        if (!allowedRouter[router]) revert RouterNotAllowed(router);
        if (!allowedToken[tokenIn]) revert TokenNotAllowed(tokenIn);
        if (!allowedToken[tokenOut]) revert TokenNotAllowed(tokenOut);
        uint256 bal = balances[tokenIn][msg.sender];
        if (amountIn == 0 || amountIn > bal) revert Insufficient();
        balances[tokenIn][msg.sender] = bal - amountIn;

        IERC20(tokenIn).forceApprove(router, amountIn);
        uint256 before = IERC20(tokenOut).balanceOf(address(this));
        IRouter(router).swap(tokenIn, tokenOut, amountIn, minOut, address(this));
        out = IERC20(tokenOut).balanceOf(address(this)) - before; // trust the delta, not the return value
        IERC20(tokenIn).forceApprove(router, 0);                  // no standing approval
        if (out < minOut) revert Insufficient();
        balances[tokenOut][msg.sender] += out;
    }

    function startFlash(address token, uint256 amount) external onlyOwner nonReentrant {
        _flashActive = true;
        IFlashLender(lender).flashLoan(address(this), token, amount, "");
        _flashActive = false;
    }

    function onFlashLoan(address initiator, address token, uint256 amount, uint256 fee, bytes calldata)
        external returns (bytes32)
    {
        if (msg.sender != lender) revert BadCaller();
        if (initiator != address(this)) revert BadInitiator();
        if (!_flashActive) revert UnexpectedFlash();
        IERC20(token).safeTransfer(lender, amount + fee);
        return keccak256("ERC3156FlashBorrower.onFlashLoan");
    }

    function claimEth() external nonReentrant { // pull payment
        uint256 amt = owedEth[msg.sender];
        if (amt == 0) revert ZeroAmount();
        owedEth[msg.sender] = 0;
        Address.sendValue(payable(msg.sender), amt);
    }

    function rawCall(address target, bytes calldata data) external onlyOwner returns (bytes memory) {
        return Address.functionCall(target, data); // reverts on failure and on a codeless target
    }

    uint256 public constant MAX_BATCH = 50;
    address[] public queue;
    uint256 public cursor;

    function processBatch(uint256 n) external {
        if (n > MAX_BATCH) n = MAX_BATCH;
        uint256 end = cursor + n;
        if (end > queue.length) end = queue.length;
        for (uint256 i = cursor; i < end; ++i) { /* credit queue[i]; never push funds */ }
        cursor = end;
    }
}
```
`ReentrancyGuardTransient` needs EIP-1153 (`evm_version = "cancun"` and a chain that supports it); on other chains, or in upgradeable code that already uses it, use `ReentrancyGuard` / `ReentrancyGuardUpgradeable`. The guard only protects functions that carry it: put it on every function writing the same ledger.

**Pitfalls**
- State written after `call`, `safeTransfer` or a token hook (ERC777, ERC721 `safeTransferFrom`, ERC1155). (EVM-01, EVM-04)
- Guard on `withdraw` but not on `transfer`/`borrow` that read the same balances; views read by others mid-update. (EVM-02, EVM-03)
- Relying on `transfer()`/`send()` 2300 gas as a reentrancy defence; use the guard. (EVM-05, EVM-57)
- `(bool ok,) = target.call(...)` with `ok` ignored; a call to an address with no code "succeeds". (EVM-16, EVM-17)
- `IERC20.transfer` instead of `safeTransfer` (USDT returns nothing); `approve` non-zero to non-zero. (EVM-18, EVM-19, W3-58)
- Copying unbounded return data from an untrusted callee; `try/catch` that does not catch a decode failure or an out-of-gas in the caller. (EVM-34, EVM-35)
- Flash-loan / swap callbacks that check neither `msg.sender` nor `initiator`. (EVM-51, W3-45)
- `transferFrom(from, ...)` with a caller-supplied `from`: any user's allowance gets spent. (EVM-73, W3-06)
- Infinite approvals left on a router or strategy that can be replaced. (EVM-74)
- `msg.value` read inside a loop or a `multicall`. (EVM-31)
- `delegatecall` to a caller-chosen address. (EVM-06)
- Token allowlist by address only, with double-entrypoint tokens. (EVM-108)
- Transient storage values left set at the end of a call that another call in the same transaction reads. (EVM-58)

## prices
```solidity
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";
import {IERC20Metadata} from "@openzeppelin/contracts/token/ERC20/extensions/IERC20Metadata.sol";

interface AggregatorV3Interface {
    function decimals() external view returns (uint8);
    function latestRoundData()
        external view
        returns (uint80 roundId, int256 answer, uint256 startedAt, uint256 updatedAt, uint80 answeredInRound);
}

contract OracleReader {
    struct Feed {
        AggregatorV3Interface agg;
        uint32 heartbeat;      // per feed, from its documented heartbeat
        uint8 feedDecimals;    // cached at listing
        uint8 tokenDecimals;   // cached at listing
        int256 minAnswer;
        int256 maxAnswer;
    }

    uint256 public constant GRACE_PERIOD = 1 hours;
    AggregatorV3Interface public immutable sequencerUptime; // address(0) on L1
    mapping(address token => Feed) internal feeds;

    error StalePrice(address token, uint256 updatedAt);
    error InvalidPrice(address token, int256 answer);
    error SequencerDown();
    error GracePeriod();
    error NoFeed(address token);

    constructor(AggregatorV3Interface sequencerUptime_) {
        sequencerUptime = sequencerUptime_;
    }

    function _listFeed(address token, AggregatorV3Interface agg, uint32 heartbeat, int256 minA, int256 maxA) internal {
        uint8 fd = agg.decimals(); // any value: 0, 8, 18 and above all work through _toWad
        feeds[token] = Feed({
            agg: agg, heartbeat: heartbeat, feedDecimals: fd,
            tokenDecimals: IERC20Metadata(token).decimals(), minAnswer: minA, maxAnswer: maxA
        });
    }

    function _checkSequencer() internal view {
        if (address(sequencerUptime) == address(0)) return;
        (, int256 answer, uint256 startedAt,,) = sequencerUptime.latestRoundData();
        if (answer != 0) revert SequencerDown(); // 0 = up
        if (startedAt == 0 || block.timestamp - startedAt <= GRACE_PERIOD) revert GracePeriod();
    }

    function priceWad(address token) public view returns (uint256) {
        Feed memory f = feeds[token];
        if (address(f.agg) == address(0)) revert NoFeed(token);
        _checkSequencer();
        (uint80 roundId, int256 answer,, uint256 updatedAt, uint80 answeredInRound) = f.agg.latestRoundData();
        if (answer <= f.minAnswer || answer >= f.maxAnswer) revert InvalidPrice(token, answer);
        if (updatedAt == 0 || updatedAt > block.timestamp || block.timestamp - updatedAt > f.heartbeat) {
            revert StalePrice(token, updatedAt);
        }
        if (answeredInRound < roundId) revert StalePrice(token, updatedAt);
        return _toWad(uint256(answer), f.feedDecimals);
    }

    /// Scales both ways, so feeds and tokens with 0 or more than 18 decimals are supported, not rejected.
    function _toWad(uint256 x, uint8 decimals) internal pure returns (uint256) {
        return decimals <= 18 ? x * 10 ** (18 - decimals) : x / 10 ** (decimals - 18);
    }

    function valueWad(address token, uint256 amount) public view returns (uint256) {
        return Math.mulDiv(amount, priceWad(token), 10 ** feeds[token].tokenDecimals);
    }
}

interface ISwapRouter {
    function exactIn(address tokenIn, address tokenOut, uint256 amountIn, uint256 minOut, address to)
        external returns (uint256);
}

contract Swapper {
    ISwapRouter public immutable router;
    error Expired();
    error Slippage(uint256 out, uint256 minOut);

    constructor(ISwapRouter r) { router = r; }

    function swap(address tokenIn, address tokenOut, uint256 amountIn, uint256 minOut, uint256 deadline)
        external returns (uint256 out)
    {
        if (block.timestamp > deadline) revert Expired();
        out = router.exactIn(tokenIn, tokenOut, amountIn, minOut, msg.sender);
        if (out < minOut) revert Slippage(out, minOut);
    }
}
```
`minAnswer` / `maxAnswer` are protocol-set sanity bounds placed inside the aggregator's own circuit-breaker limits. When a feed failure must not freeze exits, wrap `latestRoundData` in `try/catch` on the repay and withdraw paths and let only borrow and mint revert. A keeper path with no user to supply `minOut` uses `valueWad(...) * (BPS - MAX_SLIPPAGE_BPS) / BPS` converted to the output token.

**Pitfalls**
- Only `answer > 0` checked: no staleness, no round completeness, one heartbeat constant for every feed. (EVM-40, W3-12)
- Price pinned at the aggregator's min or max during a crash. (EVM-41)
- L2 deployment without the sequencer uptime feed and grace period. (EVM-42, EVM-27)
- A reverting feed (deprecated, access-controlled) blocks liquidation and withdrawal. (EVM-43, W3-41)
- Uniswap V3 `slot0` or V2 `getReserves` as the price. (EVM-44, W3-11)
- TWAP from `observe` with a short window, wrong tick rounding for negative ticks, or a thin pool. (EVM-45, W3-13)
- `amountOutMinimum: 0`, `sqrtPriceLimitX96` as the only bound, `deadline: block.timestamp`. (W3-33, W3-34)
- Partial fills from a price limit not handled: unspent input left in the contract. (EVM-114)

## signatures
```solidity
import {EIP712} from "@openzeppelin/contracts/utils/cryptography/EIP712.sol";
import {ECDSA} from "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import {SignatureChecker} from "@openzeppelin/contracts/utils/cryptography/SignatureChecker.sol";
import {MerkleProof} from "@openzeppelin/contracts/utils/cryptography/MerkleProof.sol";
import {Nonces} from "@openzeppelin/contracts/utils/Nonces.sol";
import {BitMaps} from "@openzeppelin/contracts/utils/structs/BitMaps.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {IERC20Permit} from "@openzeppelin/contracts/token/ERC20/extensions/IERC20Permit.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";

contract SignedWithdrawals is EIP712, Nonces {
    using SafeERC20 for IERC20;

    bytes32 public constant WITHDRAW_TYPEHASH = keccak256(
        "Withdraw(address owner,address token,uint256 amount,address recipient,uint256 nonce,uint256 deadline)"
    );
    mapping(address => mapping(address => uint256)) public balances;

    error Expired();
    error BadSignature();
    error ZeroRecipient();

    constructor() EIP712("SignedWithdrawals", "1") {} // domain: name, version, chainId, address(this)

    function withdrawWithSig(
        address owner, address token, uint256 amount, address recipient, uint256 deadline, bytes calldata sig
    ) external {
        if (block.timestamp > deadline) revert Expired();
        if (recipient == address(0)) revert ZeroRecipient();
        bytes32 digest = _hashTypedDataV4(
            keccak256(abi.encode(WITHDRAW_TYPEHASH, owner, token, amount, recipient, _useNonce(owner), deadline))
        );
        // EOA: ECDSA (rejects zero signer and high-s). Contract wallet: ERC-1271.
        if (!SignatureChecker.isValidSignatureNow(owner, digest, sig)) revert BadSignature();
        balances[owner][token] -= amount;
        IERC20(token).safeTransfer(recipient, amount);
    }

    function cancelNonce() external {
        _useNonce(msg.sender);
    }

    function _recoverEoa(bytes32 digest, bytes calldata sig) internal pure returns (address) {
        return ECDSA.recover(digest, sig); // reverts instead of returning address(0)
    }

    function depositWithPermit(IERC20 token, uint256 amount, uint256 deadline, uint8 v, bytes32 r, bytes32 s)
        external
    {
        try IERC20Permit(address(token)).permit(msg.sender, address(this), amount, deadline, v, r, s) {}
        catch {
            if (token.allowance(msg.sender, address(this)) < amount) revert BadSignature();
        }
        token.safeTransferFrom(msg.sender, address(this), amount); // from is msg.sender, never a parameter
        balances[msg.sender][address(token)] += amount;
    }
}

contract MerkleClaim {
    using BitMaps for BitMaps.BitMap;
    using SafeERC20 for IERC20;

    bytes32 public immutable root;
    IERC20 public immutable token;
    BitMaps.BitMap private claimed;

    error AlreadyClaimed();
    error BadProof();

    constructor(bytes32 root_, IERC20 token_) {
        root = root_;
        token = token_;
    }

    function claim(uint256 index, address account, uint256 amount, bytes32[] calldata proof) external {
        if (claimed.get(index)) revert AlreadyClaimed();
        bytes32 leaf = keccak256(bytes.concat(keccak256(abi.encode(index, account, amount)))); // double hash
        if (!MerkleProof.verifyCalldata(proof, root, leaf)) revert BadProof();
        claimed.set(index);                  // mark first
        token.safeTransfer(account, amount); // pay the leaf's account
    }
}
```
Several rounds from one contract: key the bitmap by `(round, index)` or deploy one root per round with its own bitmap. Build the tree off chain with `@openzeppelin/merkle-tree` (`StandardMerkleTree`), which uses the same double-hashed leaf.

**Pitfalls**
- Raw `ecrecover` without checking `!= address(0)`, compared against an unset signer. (EVM-21)
- `used[signature]` as the replay key: the malleable twin passes; key by digest or nonce. (EVM-22)
- Hand-built EIP-712: wrong type string, `string`/`bytes` not hashed, nested struct type missing, cached domain separator that ignores a chain fork. Use `_hashTypedDataV4`. (EVM-23, W3-29)
- `abi.encodePacked` of two dynamic values in a hash. (EVM-24)
- EOA-only `ECDSA` where users are smart accounts. (EVM-25)
- Permit used as the only path, or a token without `permit` whose fallback silently succeeds. (EVM-20, W3-32)
- `ERC2771Context` with `Multicall`: forged `_msgSender()`. (EVM-14)
- Permit2 signature transfers whose witness does not bind the protocol's action. (EVM-72)
- Merkle leaf of 64 bytes, single hash, or multiproof with unchecked flags. (EVM-109)
- Signatures that bind no chain id in an account-abstraction or delegation flow. (EVM-63, EVM-66)

## tests
```solidity
import {Test} from "forge-std/Test.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {Initializable} from "@openzeppelin/contracts-upgradeable/proxy/utils/Initializable.sol";

contract PoolTest is Test {
    PoolV1 pool;
    address admin = makeAddr("admin");
    address timelock = makeAddr("timelock");
    address pauser = makeAddr("pauser");
    address attacker = makeAddr("attacker");

    function setUp() public {
        pool = DeployPool.deploy(admin, timelock, pauser, makeAddr("treasury"));
    }

    function test_RevertWhen_InitializeTwice() public {
        vm.expectRevert(Initializable.InvalidInitialization.selector);
        pool.initialize(attacker, attacker, attacker, attacker);
    }

    function test_RevertWhen_InitializeImplementation() public {
        PoolV1 impl = new PoolV1();
        vm.expectRevert(Initializable.InvalidInitialization.selector);
        impl.initialize(attacker, attacker, attacker, attacker);
    }

    function test_RevertWhen_StrangerUpgrades() public {
        address v2 = address(new PoolV2());
        bytes32 role = pool.UPGRADER_ROLE(); // read BEFORE vm.prank: prank applies to the next call only
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, attacker, role)
        );
        vm.prank(attacker);
        pool.upgradeToAndCall(v2, "");
    }

    function test_WithdrawWorksWhilePaused() public {
        vm.prank(pauser);
        pool.pause();
        pool.withdraw(1); // must not revert
    }

    function testFuzz_RevertWhen_FeeAboveMax(uint16 fee) public {
        fee = uint16(bound(fee, pool.MAX_FEE_BPS() + 1, type(uint16).max));
        vm.prank(timelock);
        vm.expectRevert(abi.encodeWithSelector(PoolV1.FeeTooHigh.selector, fee));
        pool.queueFee(fee);
    }
}

contract LedgerTest is Test {
    // setUp: MockToken (plain ERC20 with mint), ShareLedger, attacker and victim funded and approved

    function test_DonationDoesNotStealFromNextDepositor() public {
        vm.startPrank(attacker);
        ledger.deposit(1e3);
        token.transfer(address(ledger), 1e24); // donation
        vm.stopPrank();
        vm.prank(victim);
        uint256 shares = ledger.deposit(1e18);
        assertGt(shares, 0);
        vm.prank(victim);
        assertApproxEqRel(ledger.redeem(shares), 1e18 - (1e18 * 30 / 10_000), 1e15);
    }

    function testFuzz_RoundTripNeverProfits(uint256 seed, uint256 amt) public {
        seed = bound(seed, 1e3, 1e27);
        amt = bound(amt, 1e3, 1e27);
        vm.prank(attacker);
        ledger.deposit(seed);
        vm.startPrank(victim);
        uint256 out = ledger.redeem(ledger.deposit(amt));
        vm.stopPrank();
        assertLe(out, amt);
    }
}

// Invariant: a handler drives random deposit / redeem / donate calls; the invariant holds after each.
contract LedgerInvariant is Test {
    function setUp() public {
        token = new MockToken();
        ledger = new ShareLedger(token);
        handler = new LedgerHandler(ledger, token); // bounds inputs, pranks as a few actors, try/catch each call
        targetContract(address(handler));
    }

    function invariant_Solvent() public view {
        assertGe(token.balanceOf(address(ledger)), ledger.totalAssets() + ledger.feesAccrued());
    }
}
```
Signature tests sign with `vm.sign(key, digest)` where `digest = MessageHashUtils.toTypedDataHash(domainSeparator, structHash)`, then assert replay, a swapped recipient and `vm.warp(deadline + 1)` each revert with the contract's error.

**Pitfalls in tests**
- `vm.expectRevert()` with no argument passes on any revert, including a setup mistake; expect the specific selector and arguments.
- `vm.prank` is consumed by the next external call, including a getter used to build the expected error; read values first, or use `vm.startPrank` / `vm.stopPrank`.
- `vm.expectRevert` applies to the next call only; put it right before the call under test.
- Fuzz with `bound`, not `vm.assume` over wide ranges (rejected runs hide coverage); an invariant needs a handler, or the fuzzer mostly calls functions with garbage and reverts.
- Mocks that behave like a well-behaved ERC20 test nothing about token quirks: add a fee-on-transfer, a no-return and a reentrant mock for external-call requirements.
- Test the upgrade with a fork or at least through the real proxy, never only against the implementation.
