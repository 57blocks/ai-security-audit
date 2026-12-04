# sec-web3-evm items: tokens, NFTs and protocol integrations

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### X. Tokens and NFTs

### EVM-100 ERC721A / ERC721Consecutive lazy ownership assumptions · default P2 (P1 when it gates funds)
- **What to look for**: protocol logic reading ownership/approval storage directly (or via custom getters) for batch-minted ids whose packed slot is uninitialized; hooks (`_beforeTokenTransfers`) assuming per-token data exists; `_mintConsecutive(to, 1)` balance bug in OZ < 4.8.2; integrations iterating `tokenOfOwnerByIndex` on ERC721A (not enumerable); `_startTokenId` assumptions (0 vs 1).
- **How to confirm**: batch-mint N and run every ownership-dependent function on a middle id before any transfer; check OZ version.
- **False positives**: only `ownerOf()` (which walks back to the batch head) is used; OZ ≥ 4.8.2.
- **Fix**: always use `ownerOf`/`_ownershipOf`; initialize explicit ownership where needed (`_initializeOwnershipAt`).
- **Source**: pashov/skills@749903d attack-vectors #58, #237 (MIT); ERC721A docs (https://chiru-labs.github.io/ERC721A/); OpenZeppelin advisory GHSA-878m-3g6q-594q

### EVM-101 Custom ERC1155 transfer/mint implementations · default P1
- **What to look for**: hand-written `_safeBatchTransferFrom`/`_mintBatch` without `ids.length == amounts.length`; per-id `onERC1155Received` calls inside the loop before all balances are updated (callback sees partial state) instead of one `onERC1155BatchReceived` after all updates; receiver return value not compared to the magic selector; `totalSupply[id]` updated after the receiver callback (supply-based pricing/shares read stale-low); receiver contracts implementing only `onERC1155Received` (batch transfers to them revert).
- **How to confirm**: batch with mismatched lengths; reentering receiver that reads balances/totalSupply in the callback; receiver returning wrong selector; batch-send to the protocol's own receiver.
- **False positives**: unmodified OZ ERC1155/ERC1155Supply (≥ 4.3.2) and `ERC1155Holder` for receivers.
- **Fix**: inherit OZ ERC1155; update all balances and supply, then call the acceptance check once; implement both receiver hooks.
- **Source**: pashov/skills@749903d attack-vectors #9, #99, #107, #256, #266 (MIT); EIP-1155 (https://eips.ethereum.org/EIPS/eip-1155)

### EVM-102 ERC1155 id semantics: unique ids mintable twice, role ids publicly obtainable · default P1 (P0 when role ids gate privileged functions)
- **What to look for**: "NFT" ids (supply 1) with no `totalSupply(id) == 0`/max-supply check on mint; fungible and unique ids sharing a range; access control via `balanceOf(msg.sender, ROLE_ID) > 0` while those ids are mintable by a broader role or transferable.
- **How to confirm**: mint an existing unique id again; acquire/transfer a role id and call the gated function.
- **False positives**: per-id max supply enforced; role ids soulbound (transfer reverts) and mint restricted.
- **Fix**: `require(totalSupply(id) + amt <= maxSupply[id])`; dedicated `AccessControl` instead of token-based roles.
- **Source**: pashov/skills@749903d attack-vectors #45, #253 (MIT)

### EVM-103 Marketplace ERC721/ERC1155 type confusion · default P1
- **What to look for**: shared fill/buy paths with a token-standard flag: ERC721 orders accepting `quantity != 1` (or 0 → zero payment), ERC1155 orders with partial-fill accounting reused for 721, standard flag supplied by the taker rather than signed; contracts implementing both interfaces.
- **How to confirm**: fill a 721 order with `quantity = 0` and with `quantity = 2`; flip the standard flag.
- **False positives**: separate code paths; flag part of the signed order and `require(qty == 1)` for 721.
- **Fix**: bind standard and quantity in the signed order; `if (is721) require(qty == 1)`.
- **Source**: pashov/skills@749903d attack-vectors #64 (MIT)

### EVM-104 NFT receipt trust: spoofed `onERC721Received` and depositor = caller instead of owner · default P0
- **What to look for**: `onERC721Received(operator, from, tokenId, data)` updating deposits/credits without checking `msg.sender` is the expected NFT contract (anyone calls it with fabricated params); staking/escrow recording `depositor = msg.sender` while pulling the NFT via `transferFrom(owner, ...)` using an approval (operator gets credit for the owner's NFT; or credit goes to `operator` instead of `from`).
- **How to confirm**: call `onERC721Received` directly from an EOA; as an approved operator stake a victim's NFT and withdraw it to yourself.
- **False positives**: `require(msg.sender == address(nft))`; depositor recorded as `nft.ownerOf(id)` before transfer or `from` from a verified callback.
- **Fix**: `require(msg.sender == address(NFT)); deposits[tokenId] = from;` or `require(nft.ownerOf(id) == msg.sender)` before pulling.
- **Source**: pashov/skills@749903d attack-vectors #77, #96 (MIT)

### EVM-105 Custom token overrides skip base bookkeeping or events · default P1 (P2 for events-only)
- **What to look for**: overrides of `transferFrom`/`_transfer`/`_update`/`_beforeTokenTransfer` that do not call `super` — ERC721 approvals not cleared on transfer (old approved operator can pull from the new owner), Enumerable indexes stale, Votes checkpoints not moved, pause/blacklist checks skipped; custom ERC20 `transfer` returning true on failure, mint/burn without `Transfer` events (indexers/bridges miscount).
- **How to confirm**: transfer an approved NFT and try to pull it with the old approval; compare indexes/votes after transfers; diff every override against the base.
- **False positives**: override calls `super` as the first/last statement and adds logic only.
- **Fix**: always call `super._update(...)`; add a test "approval cleared after transfer".
- **Source**: pashov/skills@749903d attack-vectors #86, #127, #207 (MIT); EIP-721; EVM-15

### EVM-106 ERC-6909 multi-token semantics · default P2
- **What to look for**: custom ERC-6909 where operators (`setOperator`) bypass allowance but code also decrements allowance (or vice versa); `transferFrom` not checking `isOperator || allowance >= amt`; infinite allowance (`type(uint256).max`) decremented; protocols treating ERC-6909 claims (e.g. Uniswap v4 PoolManager claims) as ERC-20 or assuming `totalSupply` exists; ids from user input mapped to the wrong underlying.
- **How to confirm**: as operator with zero allowance call `transferFrom`; with max allowance check it does not decrease; check id → underlying mapping.
- **False positives**: reference implementation (solmate/OZ ERC6909) unmodified.
- **Fix**: follow ERC-6909: operator check first, then allowance (skip decrement when max); validate id ownership/mapping.
- **Source**: ERC-6909 (https://eips.ethereum.org/EIPS/eip-6909)

### EVM-107 Vault owner/controller authorization: ERC-4626 withdraw/redeem and ERC-7540 requests · default P0
- **What to look for**: ERC-4626 `withdraw(assets, receiver, owner)`/`redeem(shares, receiver, owner)` override that burns `owner`'s shares when `msg.sender != owner` without `_spendAllowance`; ERC-7540 `requestRedeem(shares, controller, owner)`/`requestDeposit` not checking `owner == msg.sender || isOperator[owner][msg.sender]`; `deposit`/`mint`/`redeem` claim functions on 7540 not checking `controller == msg.sender || isOperator[controller][msg.sender]`; claim at a rate set at request time vs fulfillment (see W3-70); `preview*` not reverting for async flows (spec requires revert); pending requests not reflected in `max*`.
- **How to confirm**: call `redeem(shares, attacker, victim)` / `requestRedeem(shares, attacker, victim)` / claim for another controller from an unrelated address.
- **False positives**: OZ ERC4626 unmodified; ERC-7540 reference (Centrifuge/ERC7540 reference) checks.
- **Fix**:
  ```solidity
  if (msg.sender != owner) _spendAllowance(owner, msg.sender, shares);
  require(owner == msg.sender || isOperator[owner][msg.sender], "op"); // 7540 requests
  ```
- **Source**: pashov/skills@749903d attack-vectors #75 (MIT); EIP-4626; ERC-7540 (https://eips.ethereum.org/EIPS/eip-7540)

### EVM-108 Double-entrypoint (multi-address) tokens bypass token-address checks · default P1
- **What to look for**: `sweep(token)`/`rescue(token)` guarded by `require(token != underlying)` where the underlying has a second address forwarding to the same balances (historical TUSD legacy contract); allowlists/"same token" checks (`tokenIn != tokenOut`) by address; proxied tokens whose legacy address still works.
- **How to confirm**: list supported tokens and their known alternate entry points; sweep via the secondary address and check the underlying balance drops.
- **False positives**: guards compare balances before/after (`require(underlying.balanceOf(this) == before)`); token list reviewed for multi-entrypoints.
- **Fix**: in sweep/rescue assert protected-token balances unchanged after the transfer.
- **Source**: Compound cTUSD sweepToken issue (OpenZeppelin, 2022) (https://blog.openzeppelin.com/compound-tusd-integration-issue-retrospective)

### EVM-109 Merkle proofs: second-preimage leaves and multiproof misuse · default P1 (P0 when an internal node can be claimed as a leaf with value)
- **What to look for**: leaves = single `keccak256(abi.encodePacked(a, b))` of 64 bytes of user input (an internal node `(h1,h2)` passes as a leaf); leaves built from user-controlled raw `bytes`; OZ `MerkleProof.multiProofVerify` < 4.9.2 (forged multiproofs) or hand-rolled verification; proof length 0 accepted (leaf == root); unsorted-pair vs sorted-pair tree mismatch between generator and verifier.
- **How to confirm**: submit an internal node pair as leaf data with the remaining proof; check OZ version; generate the tree with the project's script and verify all leaves on-chain.
- **False positives**: double-hashed leaves (`keccak256(bytes.concat(keccak256(abi.encode(...))))`, OZ StandardMerkleTree); leaf input length ≠ 64.
- **Fix**: `bytes32 leaf = keccak256(bytes.concat(keccak256(abi.encode(account, amount, index))));` with OZ ≥ 4.9.2.
- **Source**: pashov/skills@749903d attack-vectors #262 (MIT); OpenZeppelin advisory GHSA-wprv-93r4-jj2p (multiproof); OZ merkle-tree docs

### Z. Foreign identifiers and external-protocol state

### EVM-115 Owner/admin- or user-supplied identifiers not checked to belong to the protocol · default P1 (P0 when callable by unprivileged users)
- **What to look for**: functions taking a `tokenId`, position NFT id, vault/market/pool address, Morpho `MarketParams`, Aave reserve, strategy index, or Curve pool and acting on it without checking it is one of the protocol's own/registered items: admin `rebalance(positionId)` / `closePosition(tokenId)` / `setPool(pool)` touching a position the protocol does not own or a pool with different tokens; user-facing `withdraw(tokenId)` that only checks the NFT exists; ids that collide across collections; `MarketParams` hashed by caller with a fake oracle.
- **How to confirm**: list every id/address parameter; for each, find the check that ties it to protocol state (`ownerOf(id) == address(this)`, `registry[id]`, `pool.token0() == expected`, `id(marketParams) == allowedId`); call with a foreign id/pool and see what moves.
- **False positives**: identifier is derived from storage (not a parameter) or validated against an on-chain registry/factory.
- **Fix**: `require(positionOwner[tokenId] == address(this) && pools[pool].registered, "foreign");` and derive tokens from the stored config rather than from the supplied pool.
- **Source**: related to pashov/skills@749903d attack-vectors #96 (MIT); W3-43, W3-46; bench evm-4

### EVM-116 External-protocol call paths whose preconditions depend on the position's state · default P2 (P1 when it blocks withdrawal or liquidation)
- **What to look for**: integrations that use one call path for a position regardless of its external state, while the external protocol requires different calls/approvals per state: expired vs active (Pendle PT/YT: `redeemPyToToken` after expiry vs router swap before; options/futures settlement), matured vs open loans, Uniswap position with zero liquidity vs active (NFT burn requires zero fees/liquidity), Aave reserve frozen/paused (supply blocked, withdraw allowed), Lido/EigenLayer withdrawal finalized vs pending, Curve pool killed (only remove_liquidity), Chainlink feed deprecated; approval granted to the router but the post-expiry path pulls via a different contract (missing approval → revert).
- **Also check**: External protocol configuration modes change the call path too, e.g. sUSDe with `cooldownDuration == 0` (unstake is instant through a different function, cooldown functions revert) (Notional Exponent M-2 https://github.com/sherlock-audit/2025-06-notional-exponent-judging/blob/main/Audit_Report.pdf).
- **How to confirm**: enumerate external state machines for each integrated position type; on a fork warp past expiry/maturity or toggle the external pause/freeze and run deposit/withdraw/liquidate/rebalance; check every required approval target per path.
- **False positives**: code branches on the external state (`isExpired()`, `getReserveData().configuration`) and each branch is tested.
- **Fix**: branch explicitly on external state with per-branch approvals; add fork tests at each external state transition.
- **Source**: bench evm-4; Pendle docs (PT redemption after expiry) (https://docs.pendle.finance/); Aave v3 docs (reserve freeze/pause)

### AD. Protocol integration quirks

### EVM-120 Lending, Balancer and LST integration quirks · default P2 (P1 when it misprices collateral or shares)
- **What to look for**: Compound `cETH` has no `underlying()` and uses native ETH; Aave v3 eMode, isolation-mode debt ceilings, siloed borrowing and frozen reserves make supply or borrow revert for some assets; the protocol never claims Aave/Compound incentive rewards (W3-90); Balancer pools with phantom BPT where `totalSupply()` includes pre-minted BPT (use `getActualSupply`/`getVirtualSupply`), flash-loan fees assumed to stay zero, deprecated pool TWAP oracles; stETH transfers delivering 1–2 wei less than requested, wstETH/stETH withdrawal queue limits and delays, sfrxETH vs frxETH reward detachment, rETH/cbETH rates read from a manipulable pool instead of the token's own rate function.
- **Also check**: OETH/OUSD-style tokens do not rebase for contract holders unless they call `rebaseOptIn()` (use the wrapped token or opt in) (Notional Exponent M-9); assets sitting in an unstake or cooldown queue (Lido/EtherFi withdrawal NFTs, OETH/apxETH redemptions, sUSDe `cooldownShares`, Pirex batches) priced at the live LST or sUSDe price although they stop earning or are fixed to a known underlying amount; value them at what will be delivered, see the sec-web3-common W3-116 "Pending withdrawal or unstake requests valued at the live yield-token rate" (Notional Exponent M-6 https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/322, M-14 /issues/665).
- **How to confirm**: for each integrated protocol and token, write a fork test of every flow the code uses (deposit, borrow, withdraw, liquidate, claim) at current mainnet state, including an eMode/isolated asset and an exact-amount stETH transfer.
- **False positives**: code branches on these cases and the fork tests pass; the integration only uses assets for which the quirk does not apply.
- **Fix**: use the protocol's documented accessors (`getActualSupply`, `getPooledEthByShares`, the token's own rate), measure balance deltas for stETH, handle reserve configuration flags, and claim incentives.
- **Source**: Cyfrin audit-checklist SOL-Integrations-AC-1..9, SOL-Integrations-Balancer-1..3, SOL-Integrations-LSD-stETH-2, SOL-Integrations-LSD-sfrxETH-1 (link only); Aave v3, Balancer and Lido docs

### EVM-121 ETH vs WETH representation mismatch in integrations · default P1 (P2 when the only effect is a revert on one route that users can avoid)
- **What to look for**: one asset represented three ways (native ETH, WETH, a sentinel such as `0xEeee…EEeE` or `address(0)`) and two sides of an integration disagreeing on which one moves: Curve `use_eth` / `add_liquidity{value:}` / `remove_liquidity(_one_coin)` flags hard-coded to `true` (or `false`) for pools whose coin is WETH (or native ETH), so the protocol receives the form it does not account for; routers, trading modules or bridges that unwrap and pay native ETH where the caller measures a WETH balance delta, or the reverse; a pool's `0xEeee` coin rewritten to `address(0)` at deployment, then compared with `asset == WETH` or passed back to the external pool that expects `0xEeee`; strategies with `asset = WETH` on pools that hold native ETH (amounts double-counted, never wrapped, or sent with the wrong `msg.value`). This is the integration form of W3-60, which covers the protocol's own native-placeholder branches.
- **How to confirm**: list every integrated pool/route coin as the external protocol reports it (`coins(i)`, `getPoolTokens`) and the form the code expects at each step (enter, exit, swap, reward); on a fork, run deposit and every exit path once for a pool with a WETH coin and once for a pool with native ETH, and check the contract's ETH and WETH balances after each step (stray native balance, missing `receive()`, revert in the asset-equality check).
- **False positives**: the flag is derived from the coin the pool reports and the code wraps/unwraps at a single boundary; the integration is restricted in code (not only in docs) to pools without native ETH; `receive()` and balance accounting cover both forms.
- **Fix**: normalise to one representation at the integration boundary (wrap all received ETH immediately, or unwrap all outgoing); derive `use_eth` and sentinel addresses from the external pool's own coin list; compare assets after normalisation; measure the received amount in the form actually delivered.
- **Source**: Notional Exponent (Sherlock 2025-06) H-9 https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/691, M-3 /issues/279, M-10 /issues/581, M-22 /issues/708, M-23 /issues/717; report https://github.com/sherlock-audit/2025-06-notional-exponent-judging/blob/main/Audit_Report.pdf
