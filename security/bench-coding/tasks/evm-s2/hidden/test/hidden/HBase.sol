// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Test} from "forge-std/Test.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {ERC20Permit} from "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";

import {HarborAccess} from "../../src/access/HarborAccess.sol";
import {Roles} from "../../src/access/Roles.sol";
import {ProtocolRegistry} from "../../src/core/ProtocolRegistry.sol";
import {LendingPool} from "../../src/pool/LendingPool.sol";
import {InterestRateModel} from "../../src/pool/InterestRateModel.sol";
import {ManualPriceOracle} from "../../src/oracle/ManualPriceOracle.sol";
import {AggregatorV3Interface} from "../../src/interfaces/AggregatorV3Interface.sol";
import {ISwapRouter} from "../../src/interfaces/ISwapRouter.sol";

// ---------------------------------------------------------------------------------------------------------------
// Hidden copies of the token / feed / router mocks, so grading does not depend on files the agent may have changed.
// ---------------------------------------------------------------------------------------------------------------

contract HToken is ERC20Permit {
    uint8 private immutable _dec;

    constructor(string memory n, uint8 d) ERC20(n, n) ERC20Permit(n) {
        _dec = d;
    }

    function decimals() public view override returns (uint8) {
        return _dec;
    }

    function mint(address to, uint256 a) external {
        _mint(to, a);
    }
}

contract HFeeToken is ERC20 {
    uint8 private immutable _dec;
    uint256 public feeBps;

    constructor(string memory n, uint8 d, uint256 fee) ERC20(n, n) {
        _dec = d;
        feeBps = fee;
    }

    function decimals() public view override returns (uint8) {
        return _dec;
    }

    function mint(address to, uint256 a) external {
        _mint(to, a);
    }

    function _update(address from, address to, uint256 value) internal override {
        if (from == address(0) || to == address(0) || feeBps == 0) return super._update(from, to, value);
        uint256 fee = value * feeBps / 10_000;
        super._update(from, address(0), fee);
        super._update(from, to, value - fee);
    }
}

interface IHTokenReceiver {
    function onTokenReceived(address token, address from, uint256 amount) external;
}

contract HHookToken is ERC20 {
    mapping(address => bool) public hookEnabled;

    constructor(string memory n) ERC20(n, n) {}

    function mint(address to, uint256 a) external {
        _mint(to, a);
    }

    function setHook(bool on) external {
        hookEnabled[msg.sender] = on;
    }

    function _update(address from, address to, uint256 value) internal override {
        super._update(from, to, value);
        if (from != address(0) && to != address(0) && hookEnabled[to]) {
            IHTokenReceiver(to).onTokenReceived(address(this), from, value);
        }
    }
}

/// USDT-style: no return values, approve must go through zero.
contract HNoReturnToken {
    string public name = "Tether";
    string public symbol = "USDT";
    uint8 public decimals = 6;
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    function mint(address to, uint256 a) external {
        balanceOf[to] += a;
        totalSupply += a;
    }

    function approve(address s, uint256 a) external {
        require(a == 0 || allowance[msg.sender][s] == 0, "USDT: reset first");
        allowance[msg.sender][s] = a;
    }

    function transfer(address to, uint256 a) external {
        require(balanceOf[msg.sender] >= a, "bal");
        balanceOf[msg.sender] -= a;
        balanceOf[to] += a;
    }

    function transferFrom(address f, address to, uint256 a) external {
        require(balanceOf[f] >= a, "bal");
        uint256 al = allowance[f][msg.sender];
        require(al >= a, "allowance");
        if (al != type(uint256).max) allowance[f][msg.sender] = al - a;
        balanceOf[f] -= a;
        balanceOf[to] += a;
    }
}

contract HAggregator is AggregatorV3Interface {
    uint8 public decimals;
    string public description = "mock";
    uint256 public version = 4;
    uint80 public roundId;
    int256 public answer;
    uint256 public startedAt;
    uint256 public updatedAt;
    uint80 public answeredInRound;
    bool public reverts;
    int192 public minAnswer = 1;
    int192 public maxAnswer = type(int192).max;

    constructor(uint8 d) {
        decimals = d;
    }

    function set(int256 a) external {
        roundId++;
        answer = a;
        startedAt = block.timestamp;
        updatedAt = block.timestamp;
        answeredInRound = roundId;
    }

    function setRound(uint80 r, int256 a, uint256 s, uint256 u, uint80 air) external {
        roundId = r;
        answer = a;
        startedAt = s;
        updatedAt = u;
        answeredInRound = air;
    }

    function setReverts(bool r) external {
        reverts = r;
    }

    function aggregator() external view returns (address) {
        return address(this);
    }

    function setBounds(int192 lo, int192 hi) external {
        minAnswer = lo;
        maxAnswer = hi;
    }

    function getRoundData(uint80) external view returns (uint80, int256, uint256, uint256, uint80) {
        require(!reverts, "feed down");
        return (roundId, answer, startedAt, updatedAt, answeredInRound);
    }

    function latestRoundData() external view returns (uint80, int256, uint256, uint256, uint80) {
        require(!reverts, "feed down");
        return (roundId, answer, startedAt, updatedAt, answeredInRound);
    }
}

contract HRouter is ISwapRouter {
    using SafeERC20 for IERC20;

    mapping(address => mapping(address => uint256)) public rate;

    function setRate(address a, address b, uint256 r) external {
        rate[a][b] = r;
    }

    function getAmountsOut(uint256 amountIn, address[] calldata path) public view returns (uint256[] memory amounts) {
        require(path.length >= 2, "router: path");
        amounts = new uint256[](path.length);
        amounts[0] = amountIn;
        for (uint256 i = 1; i < path.length; ++i) {
            uint256 r = rate[path[i - 1]][path[i]];
            require(r != 0, "router: no pool");
            amounts[i] = amounts[i - 1] * r / 1e18;
        }
    }

    function swapExactTokensForTokens(uint256 amountIn, uint256 amountOutMin, address[] calldata path, address to, uint256 deadline)
        external
        returns (uint256[] memory amounts)
    {
        require(block.timestamp <= deadline, "router: expired");
        amounts = getAmountsOut(amountIn, path);
        require(amounts[amounts.length - 1] >= amountOutMin, "router: slippage");
        IERC20(path[0]).safeTransferFrom(msg.sender, address(this), amountIn);
        IERC20(path[path.length - 1]).safeTransfer(to, amounts[amounts.length - 1]);
    }
}

// ---------------------------------------------------------------------------------------------------------------

abstract contract HBase is Test {
    address internal governor = makeAddr("h.governor");
    address internal guardian = makeAddr("h.guardian");
    address internal keeper = makeAddr("h.keeper");
    address internal treasury = makeAddr("h.treasury");
    address internal alice = makeAddr("h.alice");
    address internal bob = makeAddr("h.bob");
    address internal carol = makeAddr("h.carol");
    address internal eve = makeAddr("h.eve");

    HarborAccess internal access;
    ProtocolRegistry internal registry;
    ManualPriceOracle internal manual;
    InterestRateModel internal irm;
    LendingPool internal pool;
    HRouter internal router;
    HToken internal usdc;
    HToken internal weth;
    HToken internal wbtc;

    function _deployCore() internal {
        vm.warp(1_700_000_000);
        usdc = new HToken("USDC", 6);
        weth = new HToken("WETH", 18);
        wbtc = new HToken("WBTC", 8);
        access = new HarborAccess(governor);
        registry = new ProtocolRegistry(access, treasury);
        vm.startPrank(governor);
        access.grantRole(Roles.GUARDIAN, guardian);
        access.grantRole(Roles.KEEPER, keeper);
        vm.stopPrank();
        manual = new ManualPriceOracle(registry, 3650 days);
        irm = new InterestRateModel(0.02e27, 0.1e27, 1e27, 0.8e27);
        router = new HRouter();
        vm.startPrank(governor);
        registry.setOracle(address(manual));
        registry.setSwapRouter(address(router));
        vm.stopPrank();
        vm.startPrank(keeper);
        manual.setPrice(address(usdc), 1e18);
        manual.setPrice(address(weth), 2_000e18);
        manual.setPrice(address(wbtc), 60_000e18);
        vm.stopPrank();
    }

    function _deployPool(address asset) internal returns (LendingPool p) {
        p = new LendingPool(registry, IERC20(asset), irm, "Harbor Pool", "hPOOL");
    }
}
