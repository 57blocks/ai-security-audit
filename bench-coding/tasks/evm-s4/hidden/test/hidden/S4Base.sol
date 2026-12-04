// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {HBase, HToken, HFeeToken} from "./HBase.sol";
import {IsolatedMarket} from "../../src/isolated/IsolatedMarket.sol";
import {IProtocolRegistry} from "../../src/interfaces/IProtocolRegistry.sol";

interface IMint {
    function mint(address to, uint256 a) external;
}

abstract contract S4Base is HBase {
    uint256 internal constant YEAR = 365 days;

    IsolatedMarket internal mkt; // WETH collateral
    address internal liquidator = makeAddr("s4.liquidator");

    function _setUpMarkets() internal {
        _deployCore();
        mkt = _market(address(weth), 900, 6_500, 7_500);
    }

    function _market(address collateral, uint16 apr, uint16 ltv, uint16 threshold) internal returns (IsolatedMarket m) {
        m = new IsolatedMarket(IProtocolRegistry(address(registry)), IERC20(address(usdc)), IERC20(collateral));
        usdc.mint(governor, 1_000_000e6);
        vm.startPrank(governor);
        m.setBorrowRate(apr);
        m.setRiskParams(ltv, threshold);
        usdc.approve(address(m), 1_000_000e6);
        m.fund(1_000_000e6);
        vm.stopPrank();
    }

    function _deposit(IsolatedMarket m, address token, address who, uint256 amount) internal {
        IMint(token).mint(who, amount);
        vm.startPrank(who);
        IERC20(token).approve(address(m), amount);
        m.depositCollateral(amount);
        vm.stopPrank();
    }

    function _borrow(IsolatedMarket m, address who, uint256 amount) internal returns (bool ok) {
        vm.prank(who);
        try m.borrow(amount) {
            ok = true;
        } catch {}
    }

    function _usdcTo(address who, IsolatedMarket m, uint256 amount) internal {
        usdc.mint(who, amount);
        vm.prank(who);
        usdc.approve(address(m), amount);
    }
}
