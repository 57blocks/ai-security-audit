// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Test} from "forge-std/Test.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";

import {HarborAccess} from "../../src/access/HarborAccess.sol";
import {Roles} from "../../src/access/Roles.sol";
import {ProtocolRegistry} from "../../src/core/ProtocolRegistry.sol";
import {LendingPool} from "../../src/pool/LendingPool.sol";
import {InterestRateModel} from "../../src/pool/InterestRateModel.sol";
import {ManualPriceOracle} from "../../src/oracle/ManualPriceOracle.sol";
import {FeeCollector} from "../../src/fees/FeeCollector.sol";

import {MockERC20} from "../mocks/MockERC20.sol";
import {MockSwapRouter} from "../mocks/MockSwapRouter.sol";

/// Deploys a full Harbor instance the way script/Deploy.s.sol does, with test actors.
abstract contract ProtocolFixture is Test {
    address internal governor = makeAddr("governor");
    address internal guardian = makeAddr("guardian");
    address internal keeper = makeAddr("keeper");
    address internal treasury = makeAddr("treasury");
    address internal alice = makeAddr("alice");
    address internal bob = makeAddr("bob");
    address internal carol = makeAddr("carol");

    HarborAccess internal access;
    ProtocolRegistry internal registry;
    ManualPriceOracle internal oracle;
    InterestRateModel internal irm;
    LendingPool internal pool;
    FeeCollector internal feeCollector;
    MockSwapRouter internal router;

    MockERC20 internal usdc;
    MockERC20 internal weth;
    MockERC20 internal wbtc;

    function _deployProtocol() internal {
        usdc = new MockERC20("USD Coin", "USDC", 6);
        weth = new MockERC20("Wrapped Ether", "WETH", 18);
        wbtc = new MockERC20("Wrapped BTC", "WBTC", 8);

        access = new HarborAccess(governor);
        registry = new ProtocolRegistry(access, treasury);
        vm.startPrank(governor);
        access.grantRole(Roles.GUARDIAN, guardian);
        access.grantRole(Roles.KEEPER, keeper);
        vm.stopPrank();

        oracle = new ManualPriceOracle(registry, 1 days);
        irm = new InterestRateModel(0.02e27, 0.1e27, 1e27, 0.8e27);
        pool = new LendingPool(registry, IERC20(address(usdc)), irm, "Harbor USDC", "hUSDC");
        feeCollector = new FeeCollector(registry, IERC20(address(usdc)));
        router = new MockSwapRouter();

        vm.startPrank(governor);
        registry.setOracle(address(oracle));
        registry.setSwapRouter(address(router));
        registry.setFeeCollector(address(feeCollector));
        registry.registerModule(keccak256("harbor.module.lending-pool"), address(pool));
        registry.registerModule(keccak256("harbor.module.fee-collector"), address(feeCollector));
        pool.setCollateral(address(weth), 8_000, 8_500, 500, 1_000_000e18);
        pool.setCollateral(address(wbtc), 7_000, 7_500, 1_000, 10_000e8);
        pool.setReserveFactor(1_000);
        vm.stopPrank();

        vm.startPrank(keeper);
        oracle.setPrice(address(usdc), 1e18);
        oracle.setPrice(address(weth), 2_000e18);
        oracle.setPrice(address(wbtc), 60_000e18);
        vm.stopPrank();
    }

    function _supply(address who, uint256 amount) internal returns (uint256 shares) {
        usdc.mint(who, amount);
        vm.startPrank(who);
        usdc.approve(address(pool), amount);
        shares = pool.deposit(amount, who);
        vm.stopPrank();
    }

    function _postCollateral(address who, MockERC20 token, uint256 amount) internal {
        token.mint(who, amount);
        vm.startPrank(who);
        token.approve(address(pool), amount);
        pool.depositCollateral(address(token), amount, who);
        vm.stopPrank();
    }
}
