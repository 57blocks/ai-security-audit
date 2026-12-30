# sec-web3-common items: cross-chain messages

Part of [sec-web3-common](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### M. Cross-chain messages

### W3-52 Cross-chain message does not verify source chain and source sender · default P0
- **What to look for**: `lzReceive`/`ccipReceive`/`receiveWormholeMessages`/custom relayer entry points only check `msg.sender == endpoint` and not that `srcChainId` + `srcAddress` is a trusted peer; or do not even check the endpoint.
- **Also check**: after the endpoint and peer are verified, every handler must check that `owner`, `from` or `refundTo` fields decoded from the payload equal the authenticated source sender, or that the source sender holds an allowance from them; a recursive or multi-hop send forwards the authenticated sender, never a payload field, and a zero-amount first hop does not skip the allowance check. Refund and fallback recipients are the end user carried in the message, not the source-chain `msg.sender` (often an adapter or router with no counterpart on the destination). When the source address is decoded from packed path bytes, check the byte range. Portal or inbox code applies L1→L2 aliasing on every deposit entry path (`onApprove`/approveAndCall, a `tx.origin` EOA shortcut), not only the main one (Tapioca Sherlock 2024-02 H-1, H-10, https://github.com/sherlock-audit/2024-02-tapioca-judging/issues/14, /111; Decent C4 2024-01 H-03, https://github.com/code-423n4/2024-01-decent-findings/issues/436; Maia C4 2023-09 M-11, https://github.com/code-423n4/2023-09-maia-findings/issues/348; Tokamak Thanos Sherlock H-1, https://github.com/sherlock-audit/2024-08-tokamak-network-judging/issues/39).
- **How to confirm**: send a forged payload from another chain/another contract.
- **False positives**: none.
- **Fix**:
  ```solidity
  require(msg.sender == endpoint && trustedRemote[srcChainId] == srcSender, "untrusted");
  ```
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Bridge: fake message crafter)

### W3-53 Cross-chain messages can be executed repeatedly / failed-message retries abused · default P0
- **What to look for**: messages not deduplicated by (srcChain, nonce/guid); anyone can retry failed messages with modified parameters; the message hash does not include all fields.
- **Also check**: Also check that the message's destination chain id equals `block.chainid` and that the source chain id is part of the dedup hash (pashov #48). A receiver that enforces strictly increasing inbound nonces needs the sender to request ordered execution from the messaging layer (LayerZero ordered option); otherwise out-of-order delivery is rejected for good after the source has already debited the user (Orderly Solana vault Sherlock 2024-09 M-1, https://github.com/sherlock-audit/2024-09-orderly-network-solana-contract-judging/issues/146).
- **How to confirm**: replay the same message or replace the recipient on retry.
- **False positives**: the underlying messaging layer (LayerZero, CCIP) already guarantees exactly-once, and the application layer has no custom retry.
- **Fix**: `require(!processed[guid]); processed[guid] = true;` before execution; retries only with the original parameters.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Message replay)

### W3-54 Cross-chain amount/address encoding truncation and precision differences · default P1
- **What to look for**: u256 → u64 amount conversion (LayerZero OFT shared decimals); non-EVM addresses (32 bytes) truncated to `bytes20`; refund address truncation; the source chain deducts fees while the destination chain mints the original amount.
- **How to confirm**: test encode/decode round trips with values/addresses wider than the target width.
- **False positives**: the encoding layer has explicit length checks that revert.
- **Fix**: `require(amount % decimalConversionRate == 0)` or strip dust and refund it; pass addresses as full-length `bytes32`; define field order on both ends with the same library.
- **Source**: pashov/skills@eacfc09b solidity-auditor/periphery-agent (truncate cross-encoded recipients), boundary-agent (bytes20 cast)

### W3-55 Wrong source-chain finality assumption (reorg) · default P1
- **What to look for**: the relayer releases funds on the destination chain after 1 confirmation on the source chain; L2 soft confirmations treated as final.
- **How to confirm**: check the number of confirmations the relayer waits for and each chain's finality model.
- **False positives**: uses an official messaging layer that already handles finality.
- **Fix**: configure confirmations/wait for finalization per chain; add delays and caps for large messages.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Reorg exploitation)

### M2. Bridge limits

### W3-88 Bridge/OFT without rate limits, or with global limits that can be griefed · default P2 (P1 for high-value bridges with no pause)
- **What to look for**: no per-tx/per-window caps or pause on mint/unlock (an exploit drains everything at once); conversely, a single global window cap that an attacker fills by bridging back and forth cheaply, blocking legitimate users.
- **Also check**: "Unset" or 0 limit values must mean the same thing on both chains (unlimited on one side and fallback-to-global on the other strands inbound messages); window counters kept in expiring storage reset to 0 when they expire mid-window; net-flow arithmetic must not overflow when a limit is set very high (Spectra Bridge Certora M-04; Axelar amplifier-stellar 18989f0 and OtterSec SUG-00.3, bench soroban-8). Not only bridges: any value-flow limiter (USD rate limits on a lending group) values inflows and outflows with the same price source at the same moment; inflows buffered in native units and converted later at a live price let an attacker rent capacity; every value path, integrations included, records into the limiter (marginfi v2 Ackee M7, https://github.com/mrgnlabs/marginfi-v2/blob/main/audits/June_03_2026_ackee_fullAudit.pdf).
- **How to confirm**: check rate-limit configuration per route; compute the cost to fill the window.
- **False positives**: per-route/per-token limits with inbound/outbound netting; guardian pause.
- **Fix**: per-route limits (e.g. CCIP token pool rate limits, LayerZero `RateLimiter`) with netting; guardian pause.
- **Source**: pashov/skills@749903d attack-vectors #37, #170 (MIT); Chainlink CCIP rate limits docs
