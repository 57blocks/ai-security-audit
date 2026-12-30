# sec-web3-evm items: cross-chain messaging on EVM

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### S. Cross-chain messaging on EVM

### EVM-75 `lzCompose` (and other composed/second-hop receivers) not validating endpoint and origin OApp · default P0
- **What to look for**: `lzCompose(address _from, bytes32 _guid, bytes calldata _message, address, bytes calldata)` missing either `msg.sender == endpoint` or `_from == trustedOFT`; composer decodes the original sender/amount from `_message` (via `OFTComposeMsgCodec`) and acts on it without both checks; nested compose where `_from` becomes `address(this)`.
- **Also check**: identity fields decoded from the composed message (`owner`, `refundTo`) must still match the authenticated sender (W3-52).
- **How to confirm**: call `lzCompose` directly; send a compose message from a different OApp on the same endpoint (anyone can `sendCompose` to your composer).
- **False positives**: both checks present.
- **Fix**: `require(msg.sender == address(endpoint) && _from == address(oft), "compose");`
- **Source**: pashov/skills@749903d attack-vectors #5 (MIT); LayerZero V2 docs, Composer (https://docs.layerzero.network/v2/developers/evm/composer/overview)

### EVM-76 LayerZero OApp security config: delegate, DVNs, libraries, peers · default P1 (P0 when the config can be changed by a non-owner)
- **What to look for**: `setDelegate` to an EOA or address different from governance (delegate can change DVNs/executor/libraries and `skip`/`clear`/`nilify` payloads); `requiredDVNCount = 1` or several DVNs operated by one party; send/receive libraries and ULN config not set explicitly (inherit mutable endpoint defaults); `setPeer` callable by a weaker role or without timelock; config differs per chain pair (one weak pathway).
- **How to confirm**: read on-chain `endpoint.getConfig(oapp, lib, eid, CONFIG_TYPE_ULN)`, `getSendLibrary`/`getReceiveLibrary` (`isDefault`), `delegates(oapp)`; review deploy/config scripts per pathway.
- **False positives**: delegate = owner = multisig+timelock; ≥2 independent required DVNs; libraries and config pinned for every eid.
- **Fix**: pin `setSendLibrary`/`setReceiveLibrary` and ULN config per eid in deployment; `setDelegate(timelock)`; multi-DVN with independent verifiers.
- **Source**: pashov/skills@749903d attack-vectors #148, #177, #212, #263 (MIT); LayerZero V2 docs, Security Stack / Configure DVNs (https://docs.layerzero.network/v2/developers/evm/configuration/dvn-executor-config)

### EVM-77 Destination execution can fail permanently: gas options, ordered channels, failed-message recovery · default P1 (P2 when funds are recoverable by admin)
- **What to look for**: no `setEnforcedOptions` (user-supplied `_options` can give `lzReceive` too little gas → source debited, destination never credited); ordered execution (`nextNonce` override / V1 blocking `LzApp`) where one reverting message blocks all later ones; `_lzReceive` that can revert on user-controlled conditions (blacklisted recipient, paused token, cap) with no non-reverting fallback/escrow; CCIP receivers that revert in `ccipReceive` (message and tokens stuck until manual execution) and hard-coded `extraArgs`/gasLimit; no retry/refund path.
- **Also check**: inbound and failure legs must mirror the outbound ones: every inbound route reaches the accounting hook (Stargate `swapETH` and other native routes without a payload deliver raw ETH and never call `sgReceive`); the refund for a dropped message inverts that gateway's own source action (re-mint for burn-based gateways, unlock for lock-based ones); the path that stores a failed payload must not need gas proportional to an attacker-sized payload, so bound it or store only its hash (Tapioca Sherlock 2024-02 H-6, https://github.com/sherlock-audit/2024-02-tapioca-judging/issues/69; Morph L2 Sherlock H-1, https://github.com/sherlock-audit/2024-08-morphl2-judging/issues/66; Tapioca C4 2023-07 H-16, https://github.com/code-423n4/2023-07-tapioca-findings/issues/1220).
- **How to confirm**: send with `options` gas = minimal and check destination; make the destination recipient revert and check whether later messages and the funds are recoverable.
- **False positives**: enforced options tested per message type; unordered delivery; receiver stores failed messages for retry and credits/escrows tokens without reverting.
- **Fix**: `setEnforcedOptions` with measured gas + buffer; keep unordered execution; in `_lzReceive`/`ccipReceive` catch business failures and escrow (CCIP "defensive receiver" pattern); expose `retry`/`recover` with original params.
- **Source**: pashov/skills@749903d attack-vectors #217, #229 (MIT); LayerZero V2 docs (Message options, Message execution); Chainlink CCIP docs, defensive example (https://docs.chain.link/ccip/tutorials/programmable-token-transfers-defensive)

### EVM-78 Custom OFT/ONFT `_debit`/`_credit` overrides break authorization or supply · default P0
- **What to look for**: overridden `_debit(from, ...)` burning/locking from `from` without checking `msg.sender == from` or allowance; `_credit` reachable outside `_lzReceive`; adapter (lockbox) where `_credit` transfers more than `_debit` locked (fee-on-transfer underlying, fees applied before `_removeDust`); multiple adapters for one token across chains (only one lockbox allowed, otherwise supply double-counts); mint/burn OFTs whose minter role is also held by other bridges.
- **How to confirm**: call `send` with `SendParam` whose source balance belongs to a victim if the override takes `from` from params; sum `amountSentLD` vs `amountReceivedLD` with a FoT token; count adapters per token.
- **False positives**: unmodified LayerZero `OFT`/`OFTAdapter`; FoT tokens excluded.
- **Fix**: keep `_debit(msg.sender, ...)`; for adapters measure balance deltas and compute fees after `_removeDust`; one `OFTAdapter` per token globally.
- **Source**: pashov/skills@749903d attack-vectors #150, #252, #260 (MIT); LayerZero V2 OFT docs (https://docs.layerzero.network/v2/developers/evm/oft/quickstart)

### EVM-79 Cross-chain reads and address equivalence assumptions · default P2 (P1 when rights or funds are granted on the read)
- **What to look for**: `lzRead`/CCIP-read-style results (balances, `ownerOf`, prices) acted on irreversibly after a delivery delay, without re-validation; logic assuming address X on chain A is controlled by the same party as X on chain B (EOA keys not used on all chains, CREATE-deployed contracts, multisigs deployed on only some chains), e.g. granting rights to the same address locally.
- **How to confirm**: model state change between read request and `lzReceive`; for every cross-chain address check how ownership on the other chain is proven.
- **False positives**: read targets immutable data; authorization proven by a message from the remote contract (not address equality); CREATE2 via the same factory and salt.
- **Fix**: treat reads as hints with on-chain recheck or bound by block number/timestamp; bind identities by (chainId, address) via messages.
- **Source**: pashov/skills@749903d attack-vectors #187, #255 (MIT); LayerZero lzRead docs (https://docs.layerzero.network/v2/developers/evm/lzread/overview)

### EVM-80 Arbitrum retryables and replayable failed L1→L2/L2→L1 messages · default P1
- **What to look for**: L1 code that creates retryable tickets assuming auto-redeem succeeds (insufficient `gasLimit`/`maxFeePerGas`, or the L2 call reverts) — anyone can redeem the ticket later at a time of their choosing within the 7-day window, or it expires and funds are lost; `excessFeeRefundAddress`/`callValueRefundAddress` set to an L1 contract address (refund lands on the unusable L2 alias); OP Stack `relayMessage` failed messages that anyone can replay later when state is favourable; protocols assuming L1→L2 messages execute in order or promptly.
- **How to confirm**: simulate with too little L2 gas and check who can redeem/when; check refund addresses for contracts; on OP check `failedMessages` replay path and whether the target is safe to execute at an arbitrary later time.
- **False positives**: target function is idempotent and order/time-insensitive; refund addresses are EOAs/L2-controlled; tickets redeemed by a keeper with monitoring.
- **Fix**: compute gas/fees with `NodeInterface.estimateRetryableTicket` + buffer; make L2 targets time/order-insensitive (include expiry and nonce in the payload); set refund addresses to addresses controllable on L2.
- **Source**: Arbitrum docs, L1-to-L2 messaging / retryable tickets (https://docs.arbitrum.io/how-arbitrum-works/l1-to-l2-messaging); OP Stack docs, sending data between L1 and L2 (https://docs.optimism.io/app-developers/guides/bridging/messaging)

### EVM-81 L1→L2 sender authentication: aliasing and `xDomainMessageSender` · default P0
- **What to look for**: Arbitrum L2 contract checking `msg.sender == l1Counterpart` without `AddressAliasHelper.applyL1ToL2Alias` (check never passes, or passes for a different L1 contract whose alias collides with an L2 address you trust); OP/Base L2 contract checking only `msg.sender == L2CrossDomainMessenger` without `xDomainMessageSender() == l1Counterpart` (any L1 account can send through the messenger); reverse direction: L1 contract checking `msg.sender == L2 address` instead of the Outbox/`l2ToL1Sender()`; L2 contracts that trust an L1 contract's address as an L2 address (aliasing means an attacker-deployed L2 contract can sit at that address).
- **Also check**: apply aliasing on every deposit entry path of a portal or inbox (`onApprove`, a `tx.origin` shortcut), and check payload identity fields against the authenticated sender (W3-52).
- **How to confirm**: from an arbitrary L1 account send a message through the canonical messenger/inbox and check whether the L2 handler accepts it; in Foundry, prank as the messenger with a mocked `xDomainMessageSender`.
- **False positives**: uses official helpers (`CrossDomainOwnable`, OZ `CrossChainEnabled*`-style checks) correctly.
- **Fix**:
  ```solidity
  // OP Stack
  require(msg.sender == address(MESSENGER) && MESSENGER.xDomainMessageSender() == L1_COUNTERPART);
  // Arbitrum
  require(msg.sender == AddressAliasHelper.applyL1ToL2Alias(L1_COUNTERPART));
  ```
- **Source**: Arbitrum docs, Address aliasing (https://docs.arbitrum.io/how-arbitrum-works/l1-to-l2-messaging#address-aliasing); OP Stack docs (CrossDomainMessenger); W3-52
