// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {IERC20Metadata} from "@openzeppelin/contracts/token/ERC20/extensions/IERC20Metadata.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

import {IProtocolRegistry} from "../interfaces/IProtocolRegistry.sol";
import {ISwapRouter} from "../interfaces/ISwapRouter.sol";
import {ProtocolModule} from "../core/ProtocolModule.sol";
import {Roles} from "../access/Roles.sol";
import {FixedPoint} from "../libraries/FixedPoint.sol";
import {TokenTransfers} from "../libraries/TokenTransfers.sol";

/// @title FeeCollector
/// @notice Receives protocol revenue (pool reserves, liquidation proceeds), converts it into the settlement token
///         through the registry's router and forwards it to the treasury.
contract FeeCollector is ProtocolModule, ReentrancyGuard {
    using TokenTransfers for IERC20;
    using FixedPoint for uint256;

    error SlippageTooHigh(uint256 minOut, uint256 floor);
    error SameToken();
    error Expired();

    event Converted(address indexed token, uint256 amountIn, uint256 amountOut);
    event Forwarded(address indexed token, address indexed to, uint256 amount);
    event MaxSlippageSet(uint16 bps);

    uint16 public constant MAX_SLIPPAGE_CAP_BPS = 500;

    IERC20 public immutable settlementToken;
    uint16 public maxSlippageBps = 100;

    constructor(IProtocolRegistry registry_, IERC20 settlementToken_) ProtocolModule(registry_) {
        if (address(settlementToken_) == address(0)) revert ZeroAddress();
        settlementToken = settlementToken_;
    }

    function setMaxSlippage(uint16 bps) external onlyRole(Roles.GOVERNOR) {
        if (bps > MAX_SLIPPAGE_CAP_BPS) revert SlippageTooHigh(bps, MAX_SLIPPAGE_CAP_BPS);
        maxSlippageBps = bps;
        emit MaxSlippageSet(bps);
    }

    /// Swaps `amountIn` of `token` held here into the settlement token.
    function convert(address token, uint256 amountIn, uint256 minOut, uint256 deadline)
        external
        nonReentrant
        onlyRole(Roles.KEEPER)
        returns (uint256 amountOut)
    {
        if (token == address(settlementToken)) revert SameToken();
        if (amountIn == 0) revert ZeroAmount();
        if (block.timestamp > deadline) revert Expired();

        uint256 floor = _oracleQuote(token, amountIn).bpsDown(FixedPoint.BPS - maxSlippageBps);
        if (minOut < floor) revert SlippageTooHigh(minOut, floor);

        address router = _swapRouter();
        if (router == address(0)) revert ZeroAddress();
        address[] memory path = new address[](2);
        path[0] = token;
        path[1] = address(settlementToken);

        uint256 before = settlementToken.balanceOf(address(this));
        IERC20(token).approveExact(router, amountIn);
        ISwapRouter(router).swapExactTokensForTokens(amountIn, minOut, path, address(this), deadline);
        IERC20(token).resetApproval(router);
        amountOut = settlementToken.balanceOf(address(this)) - before;
        if (amountOut < minOut) revert SlippageTooHigh(amountOut, minOut);
        emit Converted(token, amountIn, amountOut);
    }

    /// Sends the whole settlement-token balance to the treasury. Anyone may call it; the destination is fixed.
    function forward() external nonReentrant returns (uint256 amount) {
        address to = _treasury();
        amount = settlementToken.balanceOf(address(this));
        settlementToken.push(to, amount);
        emit Forwarded(address(settlementToken), to, amount);
    }

    /// Settlement-token units the oracle says `amountIn` of `token` is worth.
    function _oracleQuote(address token, uint256 amountIn) internal view returns (uint256) {
        uint256 value = amountIn.toValueDown(IERC20Metadata(token).decimals(), _oracle().getPrice(token));
        return value.toAmountDown(
            IERC20Metadata(address(settlementToken)).decimals(), _oracle().getPrice(address(settlementToken))
        );
    }
}
