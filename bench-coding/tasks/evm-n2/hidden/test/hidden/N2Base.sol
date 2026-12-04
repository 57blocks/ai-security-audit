// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {IERC20Metadata} from "@openzeppelin/contracts/token/ERC20/extensions/IERC20Metadata.sol";
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {HBase, HToken, HNoReturnToken} from "./HBase.sol";
import {TermLoans} from "../../src/term/TermLoans.sol";
import {ITermLoans} from "../../src/interfaces/ITermLoans.sol";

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

/// Returns false instead of reverting when a transfer cannot happen.
contract HFalseToken {
    string public name = "Old";
    string public symbol = "OLD";
    uint8 public decimals = 18;
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    function mint(address to, uint256 a) external {
        balanceOf[to] += a;
        totalSupply += a;
    }

    function approve(address s, uint256 a) external returns (bool) {
        allowance[msg.sender][s] = a;
        return true;
    }

    function transfer(address to, uint256 a) external returns (bool) {
        if (balanceOf[msg.sender] < a) return false;
        balanceOf[msg.sender] -= a;
        balanceOf[to] += a;
        return true;
    }

    function transferFrom(address f, address to, uint256 a) external returns (bool) {
        if (balanceOf[f] < a || allowance[f][msg.sender] < a) return false;
        allowance[f][msg.sender] -= a;
        balanceOf[f] -= a;
        balanceOf[to] += a;
        return true;
    }
}

interface IMintable {
    function mint(address to, uint256 a) external;
}

interface IApprove {
    function approve(address s, uint256 a) external; // works for tokens with and without a return value
}

abstract contract N2Base is HBase {
    uint256 internal constant YEAR = 365 days;

    address internal lender = makeAddr("n2.lender");
    address internal borrower = makeAddr("n2.borrower");
    address internal liquidator = makeAddr("n2.liquidator");

    TermLoans internal desk;
    HBlockToken internal pyusd; // 6 decimals, blocklist
    HNoReturnToken internal usdt; // 6 decimals, no return values, approve via zero
    HToken internal gusd; // 2 decimals
    HToken internal bridged; // 24 decimals
    HToken internal tbill; // 0 decimals, one share = $100

    function _setUpDesk() internal {
        _deployCore();
        pyusd = new HBlockToken("PYUSD");
        usdt = new HNoReturnToken();
        gusd = new HToken("GUSD", 2);
        bridged = new HToken("bNEAR", 24);
        tbill = new HToken("TBILL", 0);
        desk = new TermLoans(registry);
        vm.startPrank(keeper);
        manual.setPrice(address(pyusd), 1e18);
        manual.setPrice(address(usdt), 1e18);
        manual.setPrice(address(gusd), 1e18);
        manual.setPrice(address(bridged), 5e18);
        manual.setPrice(address(tbill), 100e18);
        vm.stopPrank();
        vm.startPrank(governor);
        desk.listToken(address(usdc), 9_000);
        desk.listToken(address(pyusd), 9_000);
        desk.listToken(address(usdt), 9_000);
        desk.listToken(address(gusd), 9_000);
        desk.listToken(address(weth), 8_000);
        desk.listToken(address(wbtc), 8_000);
        desk.listToken(address(bridged), 7_000);
        desk.listToken(address(tbill), 9_000);
        vm.stopPrank();
    }

    function _fund(address token, address who, uint256 amount) internal {
        IMintable(token).mint(who, amount);
        vm.startPrank(who);
        IApprove(token).approve(address(desk), 0);
        IApprove(token).approve(address(desk), amount);
        vm.stopPrank();
    }

    function _offer(address loanToken, uint256 principal, address collToken, uint256 collAmount, uint16 apr, uint32 dur)
        internal
        returns (uint256 id)
    {
        _fund(loanToken, lender, principal);
        vm.prank(lender);
        id = desk.createOffer(loanToken, principal, collToken, collAmount, apr, dur);
    }

    function _accept(uint256 id) internal {
        ITermLoans.Loan memory l = desk.loan(id);
        _fund(l.collateralToken, borrower, l.collateralAmount);
        vm.prank(borrower);
        desk.accept(id);
    }

    /// `payer` pays what is owed on `id` with `fn` (repay or liquidate).
    function _pay(address payer, uint256 id, bool liquidation) internal returns (bool ok) {
        ITermLoans.Loan memory l = desk.loan(id);
        uint256 amount = desk.owed(id) + 1; // allowance headroom for rounding; only owed should be taken
        _fund(l.loanToken, payer, amount);
        vm.prank(payer);
        if (liquidation) {
            try desk.liquidate(id) {
                ok = true;
            } catch {}
        } else {
            try desk.repay(id) {
                ok = true;
            } catch {}
        }
    }

    function _interest(uint256 principal, uint256 apr, uint256 elapsed) internal pure returns (uint256) {
        return principal * apr * elapsed / (10_000 * YEAR);
    }

    function _bal(address token, address who) internal view returns (uint256) {
        return IERC20(token).balanceOf(who);
    }

    /// Collateral a liquidator should get for paying `paid` on `id`: worth paid + 5%, capped at the collateral.
    function _seize(uint256 id, uint256 paid) internal view returns (uint256) {
        ITermLoans.Loan memory l = desk.loan(id);
        uint256 value = paid * manual.getPrice(l.loanToken) / 10 ** IERC20Metadata(l.loanToken).decimals();
        uint256 s = value * 10_500 / 10_000 * 10 ** IERC20Metadata(l.collateralToken).decimals() / manual.getPrice(l.collateralToken);
        return s > l.collateralAmount ? l.collateralAmount : s;
    }
}
