---
paths:
  - "**/*.sol"
  - "**/*.vy"
  - "**/foundry.toml"
  - "**/hardhat.config.*"
---
# Security: EVM contracts (57blocks security plugin)
Before editing this code, load the `sec-code` skill if it is not loaded yet, and read the smart-contract cards for what you are building (access-lifecycle for admin, initialize, upgrade and setters; accounting for deposits, shares and fees; external-calls for tokens and callbacks; prices for oracles and swaps; signatures for signed messages) plus `evm/fw-solidity.md`. Write the task's security requirements in your working notes before the first edit, and end with the sec-code self-check.
