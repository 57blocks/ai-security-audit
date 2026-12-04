// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {HBase, HToken, HHookToken, IHTokenReceiver} from "./HBase.sol";
import {RevenueSplitter} from "../../src/fees/RevenueSplitter.sol";
import {FeeCollector} from "../../src/fees/FeeCollector.sol";
import {IProtocolRegistry} from "../../src/interfaces/IProtocolRegistry.sol";

/// USDC/USDT-style blocklist: transfers from or to a blocked address revert.
contract HBlockToken is ERC20 {
    mapping(address => bool) public blocked;

    constructor(string memory n) ERC20(n, n) {}

    function decimals() public pure override returns (uint8) {
        return 6;
    }

    function mint(address to, uint256 a) external {
        _mint(to, a);
    }

    function setBlocked(address a, bool b) external {
        blocked[a] = b;
    }

    function _update(address from, address to, uint256 value) internal override {
        require(!blocked[from] && !blocked[to], "blocklisted");
        super._update(from, to, value);
    }
}

/// A partner contract that opts in to the hook token's callbacks and either reverts or re-enters the splitter.
contract HPartner is IHTokenReceiver {
    enum Mode {
        Accept,
        Revert,
        Reenter
    }

    Mode public mode;
    RevenueSplitter internal splitter;

    constructor(HHookToken token, RevenueSplitter s) {
        splitter = s;
        token.setHook(true);
    }

    function setMode(Mode m) external {
        mode = m;
    }

    function onTokenReceived(address token, address, uint256) external {
        if (mode == Mode.Revert) revert("partner: not accepting");
        if (mode == Mode.Reenter) {
            mode = Mode.Accept;
            splitter.distribute(token);
        }
    }
}

abstract contract S2Base is HBase {
    RevenueSplitter internal split;
    FeeCollector internal collector;
    HBlockToken internal busd; // 6 decimals, blocklist
    HHookToken internal hook; // 18 decimals, ERC777-like callbacks
    HToken internal gusd; // 2 decimals

    function _setUpSplitter() internal {
        _deployCore();
        busd = new HBlockToken("bUSD");
        hook = new HHookToken("HOOK");
        gusd = new HToken("GUSD", 2);
        split = new RevenueSplitter(IProtocolRegistry(address(registry)));
        collector = new FeeCollector(IProtocolRegistry(address(registry)), IERC20(address(usdc)));
        vm.startPrank(governor);
        registry.setFeeCollector(address(collector));
        registry.registerModule(keccak256("harbor.module.fee-collector"), address(collector));
        registry.registerModule(keccak256("harbor.module.revenue-splitter"), address(split));
        registry.setTreasury(address(split));
        split.addRevenueToken(address(usdc));
        split.addRevenueToken(address(weth));
        split.addRevenueToken(address(busd));
        split.addRevenueToken(address(hook));
        split.addRevenueToken(address(gusd));
        vm.stopPrank();
    }

    function _set3(address a, uint16 sa, address b, uint16 sb, address c, uint16 sc) internal {
        address[] memory p = new address[](3);
        uint16[] memory s = new uint16[](3);
        (p[0], p[1], p[2]) = (a, b, c);
        (s[0], s[1], s[2]) = (sa, sb, sc);
        vm.prank(governor);
        split.setPayees(p, s);
    }

    function _set2(address a, uint16 sa, address b, uint16 sb) internal {
        address[] memory p = new address[](2);
        uint16[] memory s = new uint16[](2);
        (p[0], p[1]) = (a, b);
        (s[0], s[1]) = (sa, sb);
        vm.prank(governor);
        split.setPayees(p, s);
    }

    /// Revenue arriving by a plain transfer (as FeeCollector.forward and partners do).
    function _revenue(address token, uint256 amount) internal {
        HToken(token).mint(address(split), amount);
    }

    function _distribute(address token) internal returns (bool ok) {
        try split.distribute(token) {
            ok = true;
        } catch {}
    }

    function _bal(address token, address who) internal view returns (uint256) {
        return IERC20(token).balanceOf(who);
    }
}
