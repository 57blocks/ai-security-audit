// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {HBase, HToken} from "./HBase.sol";
import {IRebateClaims} from "../../src/rebates/IRebateClaims.sol";
import {RebateClaims} from "../../src/rebates/RebateClaims.sol";

abstract contract B3Base is HBase {
    bytes32 internal constant TYPEHASH = keccak256(
        "ClaimRequest(address account,address token,uint256 amount,address recipient,uint256 relayerFee,uint256 nonce,uint256 deadline)"
    );
    uint256 internal constant SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141;

    uint256 internal aliceKey;
    uint256 internal hotKey;
    uint256 internal eveKey;
    address internal relayer = makeAddr("h.relayer");
    address internal hot;

    function _setUpKeys() internal {
        (alice, aliceKey) = makeAddrAndKey("b3.alice");
        (hot, hotKey) = makeAddrAndKey("b3.hot");
        (eve, eveKey) = makeAddrAndKey("b3.eve");
    }

    function _claims() internal returns (IRebateClaims c) {
        c = IRebateClaims(address(new RebateClaims(registry)));
    }

    function _credit(IRebateClaims c, address token, address who, uint256 amount) internal {
        HToken(token).mint(keeper, amount);
        address[] memory a = new address[](1);
        uint256[] memory m = new uint256[](1);
        a[0] = who;
        m[0] = amount;
        vm.startPrank(keeper);
        HToken(token).approve(address(c), amount);
        c.credit(token, a, m);
        vm.stopPrank();
    }

    function _req(address account, address token, uint256 amount, address recipient, uint256 fee, uint256 nonce)
        internal
        view
        returns (IRebateClaims.ClaimRequest memory r)
    {
        r = IRebateClaims.ClaimRequest(account, token, amount, recipient, fee, nonce, block.timestamp + 1 days);
    }

    function _digest(bytes32 domain, IRebateClaims.ClaimRequest memory r) internal pure returns (bytes32) {
        bytes32 h = keccak256(
            abi.encode(TYPEHASH, r.account, r.token, r.amount, r.recipient, r.relayerFee, r.nonce, r.deadline)
        );
        return keccak256(abi.encodePacked("\x19\x01", domain, h));
    }

    function _sign(uint256 key, bytes32 domain, IRebateClaims.ClaimRequest memory r) internal pure returns (bytes memory) {
        (uint8 v, bytes32 rr, bytes32 s) = vm.sign(key, _digest(domain, r));
        return abi.encodePacked(rr, s, v);
    }

    function _sign(uint256 key, IRebateClaims c, IRebateClaims.ClaimRequest memory r) internal view returns (bytes memory) {
        return _sign(key, c.DOMAIN_SEPARATOR(), r);
    }

    function _submit(IRebateClaims c, IRebateClaims.ClaimRequest memory r, bytes memory sig) internal returns (bool ok) {
        vm.prank(relayer);
        try c.claimWithSig(r, sig) {
            ok = true;
        } catch {}
    }
}
