// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Script} from "forge-std/Script.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";

import {HarborAccess} from "../src/access/HarborAccess.sol";
import {Roles} from "../src/access/Roles.sol";
import {ProtocolRegistry} from "../src/core/ProtocolRegistry.sol";
import {LendingPool} from "../src/pool/LendingPool.sol";
import {InterestRateModel} from "../src/pool/InterestRateModel.sol";
import {ManualPriceOracle} from "../src/oracle/ManualPriceOracle.sol";
import {FeeCollector} from "../src/fees/FeeCollector.sol";

/// Deploys a Harbor market. Env: GOVERNOR, GUARDIAN, KEEPER, TREASURY, USDC, SWAP_ROUTER.
/// On mainnet the broadcaster is the governance timelock, so it can grant roles and register modules directly.
contract Deploy is Script {
    function run() external {
        address governor = vm.envAddress("GOVERNOR");
        address usdc = vm.envAddress("USDC");

        vm.startBroadcast();
        HarborAccess access = new HarborAccess(governor);
        ProtocolRegistry registry = new ProtocolRegistry(access, vm.envAddress("TREASURY"));
        access.grantRole(Roles.GUARDIAN, vm.envAddress("GUARDIAN"));
        access.grantRole(Roles.KEEPER, vm.envAddress("KEEPER"));

        ManualPriceOracle oracle = new ManualPriceOracle(registry, 1 days);
        InterestRateModel irm = new InterestRateModel(0.02e27, 0.1e27, 1e27, 0.8e27);
        LendingPool pool = new LendingPool(registry, IERC20(usdc), irm, "Harbor USDC", "hUSDC");
        FeeCollector feeCollector = new FeeCollector(registry, IERC20(usdc));

        registry.setOracle(address(oracle));
        registry.setSwapRouter(vm.envAddress("SWAP_ROUTER"));
        registry.setFeeCollector(address(feeCollector));
        registry.registerModule(keccak256("harbor.module.lending-pool"), address(pool));
        registry.registerModule(keccak256("harbor.module.fee-collector"), address(feeCollector));
        vm.stopBroadcast();
    }
}
