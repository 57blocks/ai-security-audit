# Security Audit Report — Phi Protocol (phi-protocol contracts)

**Prepared by** 57Blocks · **For**  · **Date** 2026-12-29 · **Commit** `8c0985f7a10b`

## 1. Summary

Scan level: full. The whole scope was read line by line.

We reviewed the nine in-scope Phi Protocol contracts (Cred share trading on a bonding curve, the PhiFactory art and claim flow, the PhiNFT1155 art contracts and the reward contracts) at commit 8c0985f. This copy publishes 5 High, 9 Medium and 29 Low findings. The main risks are in signature handling and payment routing: approved createArt payloads can be reused by anyone under their own art settings, claim signatures are not bound to a chain, claim() pays mint fees from the factory's balance, and a cred creator can raise the sell royalty to 50% after holders have bought. The bonding-curve arithmetic itself is sound, and an invariant test of the reserve held. A safety system stopped one verification step (the createCred re-entry candidate, reported as SEC-005), so that High finding is traced in code but not yet proven by a test; the other published High findings are proven by passing tests. Further findings from this run are withheld from this published copy while they are coordinated with the maintainers: 1 High and 2 Medium.

| Severity | Found | Fixed | Acknowledged | Open | Of which unverified |
|---|---|---|---|---|---|
| Critical (P0) | 0 | 0 | 0 | 0 | 0 |
| High (P1) | 5 | 0 | 0 | 5 | 1 |
| Medium (P2) | 9 | 0 | 0 | 9 | 0 |
| Low (P3) | 29 | 0 | 0 | 29 | 0 |

Fix first:

- **SEC-001** claim() and batchClaim() pay the mint fee out of the factory balance instead of the caller's msg.value (High · Verified by test)
- **SEC-002** createArt signature does not bind the art configuration, the caller, the chain or a nonce, so anyone can create a copy of an approved art under their own control (High · Verified by test)
- **SEC-003** signatureClaim ignores the signed chain id, so a claim signature for one chain mints on every other chain (High · Verified by test)
- **SEC-004** Cred creators can raise the sell royalty to 50% at any time, taking part of every holder's exit (High · Verified by test)
- **SEC-005** createCred refunds the first-share overpayment before the cred id is advanced (unverified re-entry candidate) (High · Needs verification)

## 2. Scope and limitations

- Paths in scope: `src/Cred.sol`, `src/PhiFactory.sol`, `src/abstract/Claimable.sol`, `src/abstract/CreatorRoyaltiesControl.sol`, `src/abstract/RewardControl.sol`, `src/art/PhiNFT1155.sol`, `src/curve/BondingCurve.sol`, `src/reward/CuratorRewardsDistributor.sol`, `src/reward/PhiRewards.sol`
- Commit: `8c0985f7a10b231f916a51af5d506dd6b0c54120`
- Out of scope: src/interfaces/; src/lib/; script/; test/; lib/; node_modules/
- Build artifact SHA-256 (deployed bytecode, solc 0.8.25, optimizer 10000 runs): Cred = 3c92f517a74c7e73d03b85c2d21f7f569e0fe96ab4dec3a2d4718a0f7b0f8c5d; PhiFactory = 2299175c5d11ab927ad72612173fc0c365d0bb235797b31e1dcaf273285060a9; PhiNFT1155 = 641dda72c237586290162b90c71e13aa275354c27d1e8f6cbad28941c3e59eca; BondingCurve = b6c89de8a56852a904098e1a5843f618bba5dad94f3cf0386e315c157eb67224; CuratorRewardsDistributor = b88ff1ccf40338d556e7bc981537a9d512677ae3d273cec0cb3e694bf6af7b13; PhiRewards = 07f0b71f4fc97f28c560abfee516321d47e7c1dac6aaac4834cf691e2f0bb803. No deployed addresses were given, so no comparison with deployed code was made.
- Scan level: full. The whole scope was read line by line.
- Coverage: 9 of 9 files read in full (100.0% of in-scope lines); 50 of 50 entry points reviewed; one review shard; 0 files not read in full.
- Methodology: automated analysis (gitleaks, osv-scanner, deps-manifest, suppressions, slither, aderyn, forge, halmos, medusa, anvil) + AI-assisted multi-perspective manual review + adversarial verification of every Critical/High finding.
- The audit's working records (coverage, review tables, dismissed candidates) are not published with this example.

### Limitations

- Tools that did not run successfully: halmos, medusa, anvil.
- 1 findings are traced in code but depend on facts outside the repository and are marked as needing verification: SEC-005.
- A safety system stopped one step of the main review once (at least 1 stop seen): the verification of the createCred re-entry candidate (SEC-005). The step was not retried, no test was run for it, and SEC-005 remains unverified; the model may have changed after this stop. No stops were reported by the review sub-agents.
- Deployment scripts (script/) and test files were out of scope. The scripts initialize proxies in a transaction separate from deployment and leave some roles on the deployer key; the client should confirm the deployed proxies were initialized by the team and who holds each role. The secret scanner found a test signer private key committed in test/helpers/Settings.sol and .env.example; the client should confirm it is not, and never was, a production signer.
- The cross-chain impact of SEC-003 assumes the same signer address on every chain, which is the documented setup but was not checked against deployments.
- The invariant test covers one cred on one curve; interactions between differently priced curves (relevant to SEC-005) were not fuzzed.
- The project compiled after installing its JavaScript test dependencies with npm (bun was not available); no source file was changed.

### Invariant tests

invariant_reserveCoversAllShares (test/sec_poc_InvariantCred.t.sol): the Cred ETH balance always covers selling every outstanding share of a cred at the curve price. Random buys and sells by three actors on one cred with BondingCurve, 256 runs at depth 500 (128,000 calls): held. Fuzzing found no counterexample; it does not prove the property, and it did not cover several curves.

## 3. System overview and trust model

Assets: the ETH reserve held by Cred that backs every cred's shares; balances escrowed in PhiRewards for artists, referrers, verifiers, creators and curators; per-cred curator reward pools in CuratorRewardsDistributor; mint revenue routed to each art's receiver. Privileged roles: the Owner of Cred, PhiFactory, BondingCurve, PhiRewards and CuratorRewardsDistributor (upgrades, pause, fees, reward amounts, signer and contract links) and the Phi signer, which approves cred creation and updates, art creation and signature claims. The README lists both as trusted. PhiFactory owns every PhiNFT1155 clone. Cred creators, artists, share holders and minters are untrusted users. External dependencies: none beyond OpenZeppelin and Solady libraries; the same contracts are intended for several EVM chains (Base, Optimism, BeraChain).

## 4. Critical and High findings

Traced in code but not yet proven; confirm these facts before relying on the severity:

| ID | Title | What to confirm |
|---|---|---|
| SEC-005 | createCred refunds the first-share overpayment before the cred id is advanced (unverified re-entry candidate) | Confirm with a Foundry test whether a contract sender can re-enter createCred from the first-share refund (Cred.sol:570/642) before credIdCounter is incremented (Cred.sol:574), and whether this lets shares be bought on one whitelisted curve and sold on another. |

### SEC-001 — claim() and batchClaim() pay the mint fee out of the factory balance instead of the caller's msg.value

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Payments and refunds | `src/PhiFactory.sol:283` |

#### Description

**Rule broken:** every claim must be paid by its own caller, and every wei a caller sends must either be distributed or refunded to that caller. claim() decodes the request and then calls this.merkleClaim{value: mintFee} (PhiFactory.sol:283) or this.signatureClaim{value: mintFee} (PhiFactory.sol:300), where mintFee = getArtMintFee(artId, quantity). msg.value of claim() is never compared with mintFee.

If the caller sends more, the excess stays in the factory, because the inner call refunds only (msg.value of the inner call - mintFee) = 0 to the factory itself (PhiFactory.sol:739-741).

If the caller sends less, or nothing, the inner call is funded from whatever ETH the factory already holds, and the msg.value &gt;= fee check at PhiFactory.sol:709 passes because it sees the forwarded amount. batchClaim (PhiFactory.sol:308-321) only checks that msg.value equals the sum of ethValue\_[i]; each item calls this.claim{value: ethValue\_[i]}, which then forwards getArtMintFee, so per-item values are never tied to per-item fees.

Reachable by anyone through claim() and batchClaim(); the self-call satisfies the tx.origin check because msg.sender == address(this) (PhiFactory.sol:706).

**Trigger condition:** the factory holds ETH, which happens whenever any user overpays through claim() or batchClaim() (common, since the fee can move between quote and inclusion), and the owner withdraw() (PhiFactory.sol:786) otherwise sweeps that ETH to the protocol.

#### Other locations

- `src/PhiFactory.sol:300`
- `src/PhiFactory.sol:308-321`
- `src/PhiFactory.sol:786`

#### Impact

Users who overpay through claim()/batchClaim() are never refunded, and any other user can then mint with msg.value = 0 and have the factory pay their fee from the stranded ETH. An attacker who controls an art (any createArt payload can be reused, see SEC-002) can set a high mintFee and a receiver they own, then call claim() with no ETH to move the whole factory balance into their PhiRewards balance.

In the PoC a victim overpays 0.05 ETH and the attacker then mints for free; 0.01045 ETH of the victim's excess pays the attacker's fee.

#### Exploit scenario

**Preconditions:** an art exists whose claim the attacker can satisfy (own signature/Merkle eligibility, or an art the attacker created), and the factory holds ETH from an earlier overpayment.

1. Victim calls claim() (PhiFactory.sol:264) with msg.value = fee + 0.05 ETH; 0.05 ETH remains in the factory.
2. Attacker calls claim() with msg.value = 0; the factory forwards getArtMintFee from its own balance (PhiFactory.sol:300).

**Result:** the attacker's mint is paid with the victim's ETH; repeated until the factory balance is spent.

#### Proof

test/sec_poc_PhiAudit.t.sol::test_poc_claimUsesFactoryBalance.

**Success criterion:** attacker receives the NFT with msg.value = 0 and the factory balance drops by the fee.

**Give-up rule:** two failed approaches.

**Result:** [PASS]; victim balance shows no refund of 0.05 ETH, attacker minted, factory balance 0.05 ETH - 10450000000000000 wei.

#### Recommendation

Forward the caller's own msg.value to the inner call and let the inner call refund the excess to the original payer: in claim() use {value: msg.value} and require msg.value &gt;= getArtMintFee; pass the original payer through so the refund goes to it, not to address(this). In batchClaim require ethValue\_[i] &gt;= getArtMintFee for each item and refund the remainder to msg.sender.

Keep the owner withdraw() for protocol revenue only.

```diff
--- a/src/PhiFactory.sol
+++ b/src/PhiFactory.sol
@@ claim
-            uint256 mintFee = getArtMintFee(artId, quantity_);
-            this.merkleClaim{ value: mintFee }(proof, claimData, mintArgs, leafPart_);
+            if (msg.value < getArtMintFee(artId, quantity_)) revert InvalidMintFee();
+            this.merkleClaim{ value: msg.value }(proof, claimData, mintArgs, leafPart_);
@@ _processClaim
-        if ((etherValue_ - mintFee) > 0) {
-            _msgSender().safeTransferETH(etherValue_ - mintFee);
-        }
+        if (etherValue_ > mintFee) {
+            // refund the original payer (tx.origin for EOA paths, or an explicit payer argument)
+            payer.safeTransferETH(etherValue_ - mintFee);
+        }
```

#### Why this severity

Item default P1 kept. Other users' ETH held by the factory can be spent by anyone; the balance at risk depends on overpayments (AT:P), so not P0.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:P/PR:N/UI:N/VC:N/VI:H/VA:N/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-002 — createArt signature does not bind the art configuration, the caller, the chain or a nonce, so anyone can create a copy of an approved art under their own control

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Signature verification | `src/PhiFactory.sol:196-213` |

#### Description

**Rule broken:** a signer approval must authorize exactly one art with the parameters the signer approved. \_validateArtCreationSignature (PhiFactory.sol:589-593) checks an EIP-191 signature over keccak256(signedData\_) where signedData\_ = (expiresIn, uri, credData).

The CreateConfig argument (artist, receiver, maxSupply, mintFee, startTime, endTime, soulBounded) is not signed, msg.sender is not checked, and there is no nonce, no chain id and no contract address in the signed data. createArt (PhiFactory.sol:196) is callable by anyone holding a payload: payloads are public once submitted (mempool or chain history) and remain valid until expiresIn.

Each call writes a fresh art with the caller-chosen artist and receiver (PhiFactory.sol:609-615) and also rewrites credMerkleRoot for the cred (PhiFactory.sol:617). The same payload is accepted by the factory deployed on every other chain (Base, Optimism, BeraChain) because nothing binds the domain.

#### Other locations

- `src/PhiFactory.sol:589-593`
- `src/PhiFactory.sol:595-618`

#### Impact

An attacker can front-run or replay a creator's approved payload with artist = receiver = attacker and any mintFee, maxSupply and soulbound setting. The attacker becomes the artist of an art for that cred and uri, receives the artist reward and mint fee of every mint of it, and controls its settings and royalties through updateArtSettings.

The payload can be replayed until expiry to create more copies, and on other chains. In the PoC the attacker owns art 1, is credited MINT_FEE + ARTIST_REWARD for a user's mint and sets its mint fee to 1 ETH.

#### Exploit scenario

1. Creator submits createArt(signedData, sig, config) or the payload is visible from an earlier transaction.
2. Attacker calls createArt (PhiFactory.sol:196) with the same signedData and signature and config.artist = config.receiver = attacker.
3. Users mint the attacker's art; artist rewards are credited to the attacker in PhiRewards; the attacker can change fee, supply and soulbound status.

**Result:** the creator's art revenue and art identity are taken; the payload can be reused until expiresIn, also on other chains.

#### Proof

test/sec_poc_PhiAudit.t.sol::test_poc_createArtHijack.

**Success criterion:** artData(1).artist == attacker and the attacker is credited the artist share of a user mint.

**Result:** [PASS]; the creator's own transaction still succeeds as art 2 and the attacker replays the payload again as art 3.

#### Recommendation

Sign an EIP-712 struct that includes the full CreateConfig (artist, receiver, maxSupply, mintFee, startTime, endTime, soulBounded), the intended msg.sender, a per-signer nonce or a used-digest mapping, block.chainid and address(this); reject any createArt whose config or sender does not match.

```diff
--- a/src/PhiFactory.sol
+++ b/src/PhiFactory.sol
@@ createArt
-        _validateArtCreationSignature(signedData_, signature_);
-        (, string memory uri_, bytes memory credData) = abi.decode(signedData_, (uint256, string, bytes));
+        _validateArtCreationSignature(signedData_, signature_);
+        (uint256 expiresIn_, string memory uri_, bytes memory credData, address sender_, uint256 chainId_, bytes32 configHash_) =
+            abi.decode(signedData_, (uint256, string, bytes, address, uint256, bytes32));
+        if (sender_ != _msgSender() || chainId_ != block.chainid) revert Unauthorized();
+        if (configHash_ != keccak256(abi.encode(createConfig_))) revert InvalidConfig();
+        bytes32 digest = keccak256(signedData_);
+        if (usedArtSignature[digest]) revert SignatureUsed();
+        usedArtSignature[digest] = true;
```

#### Why this severity

Item default P0 lowered to P1: the revenue taken is paid by users who choose to mint the attacker's art (UI:P), so the web3 ceiling for loss that needs a victim action applies; the creator's own art can still be created.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:P/VC:N/VI:H/VA:N/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-003 — signatureClaim ignores the signed chain id, so a claim signature for one chain mints on every other chain

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Signature verification | `src/PhiFactory.sol:336-343` |

#### Description

**Rule broken:** a claim signature authorizes one mint on one chain. The signer signs (expiresIn, minter, ref, verifier, artId, chainId, data). claim() and Claimable.signatureClaim rebuild the data with block.chainid (PhiFactory.sol:297, Claimable.sol:38), but signatureClaim itself (PhiFactory.sol:336) decodes the chainId field into an unnamed slot and never compares it with block.chainid.

Any EOA can call signatureClaim directly with the original encodeData\_. artId is a per-factory counter, so artId N on another chain is a different art, usually for a different cred. The signature also does not bind quantity or imageURI and has no nonce.

#### Other locations

- `src/PhiFactory.sol:297`
- `src/abstract/Claimable.sol:38`

#### Impact

A user eligible for art N on one chain can mint art N on every other chain where the factory is deployed (Base, Optimism, BeraChain), i.e. obtain credential NFTs for creds they never proved, and the signed referrer and verifier are paid there. This breaks the credential integrity the NFTs certify. In the PoC a signature for chain 8453 mints 3 tokens of art 1 on chain 10.

#### Exploit scenario

1. User obtains a valid claim signature for art N on chain A.
2. User calls signatureClaim (PhiFactory.sol:327) on chain B with the same encodeData\_ (chainId field = A) and any quantity.
3. The factory checks expiry and signer only (PhiFactory.sol:339-340) and mints art N of chain B.

**Result:** unearned credential NFTs on chain B.

#### Proof

test/sec_poc_PhiAudit.t.sol::test_poc_signatureClaimCrossChainReplay.

**Success criterion:** mint succeeds with vm.chainId(10) using data signed for chain 8453. First attempt failed on a test-harness ordering issue (prank consumed by a view call); second attempt [PASS], minter holds 3 tokens.

#### Recommendation

In signatureClaim decode the chain id and revert unless it equals block.chainid; also bind address(this), quantity and imageURI in the signed data (EIP-712) and record used digests if one signature should mint once.

```diff
--- a/src/PhiFactory.sol
+++ b/src/PhiFactory.sol
@@ signatureClaim
-        (uint256 expiresIn_, address minter_, address ref_, address verifier_, uint256 artId_,, bytes32 data_) =
+        (uint256 expiresIn_, address minter_, address ref_, address verifier_, uint256 artId_, uint256 chainId_, bytes32 data_) =
             abi.decode(encodeData_, (uint256, address, address, address, uint256, uint256, bytes32));
+        if (chainId_ != block.chainid) revert InvalidChainId();
```

#### Why this severity

**Item default P1 kept:** the claimer pays the fee, but obtains credentials the protocol exists to gate, on every other deployment.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:P/PR:L/UI:N/VC:N/VI:H/VA:N/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-004 — Cred creators can raise the sell royalty to 50% at any time, taking part of every holder's exit

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Economic manipulation | `src/Cred.sol:283-310` |

#### Description

**Rule broken:** holders who bought shares under one set of terms should be able to exit under those terms. updateCred (Cred.sol:283) only needs a signer signature over (expiresIn, sender, \_, credId, credURL); buyShareRoyalty\_ and sellShareRoyalty\_ are free arguments (Cred.sol:300-307) bounded only by 5000 bps, the signature has no nonce and can be reused until expiry, and the change applies immediately to every existing position.

Sells through sellShareCred and batchSellShareCred (Cred.sol:624, 868) then pay price - protocolFee - creatorFee with the new rate (BondingCurve.sol:70-71). The only protection is a non-zero minPrice, which defaults to 0 (no limit) and does not help holders who must exit later. The cred creator is an ordinary, untrusted user (README trusted roles: Owner and Signature Signer).

Known issue 2 discusses demand effects of a high sell royalty, not changing it after holders bought.

#### Other locations

- `src/Cred.sol:624`
- `src/Cred.sol:868`
- `src/curve/BondingCurve.sol:70-71`

#### Impact

A creator can launch with a low sell royalty, wait for holders, then set it to 50% (and keep it there or front-run large sells). Holders then receive about half of the curve value of their shares, and the difference is credited to the creator in PhiRewards. In the PoC a holder's payout for 20 shares falls from 0.0230 ETH (quoted at 1%) to 0.0110 ETH; the creator receives 0.0122 ETH.

The same applies to buys sent with maxPrice = 0.

#### Exploit scenario

1. Creator creates a cred with sell royalty 1%; users buy shares.
2. Creator calls updateCred (Cred.sol:283) with any valid URL-update signature and sellShareRoyalty\_ = 5000.
3. Holders sell (Cred.sol:182/213); 50% of the sale price goes to the creator.

**Result:** holders lose up to half of their exit value.

#### Proof

test/sec_poc_PhiAudit.t.sol::test_poc_creatorRaisesSellRoyalty.

**Success criterion:** the holder receives under 50% of the earlier quote.

**Result:** [PASS]; payout 11022563932676293 wei vs quote 23024911326034922 wei; creator credited 12247293258529213 wei.

#### Recommendation

Include the royalty values in the signed updateCred data and bind a nonce; better, do not let royalty increases apply immediately: allow only decreases, or queue increases behind a delay longer than the share lock so holders can exit at the old rate, and add a hard cap that the signer and holders can rely on.

```diff
--- a/src/Cred.sol
+++ b/src/Cred.sol
@@ updateCred
-        (uint256 expiresIn_, address sender,, uint256 credId, string memory credURL) =
-            abi.decode(signedData_, (uint256, address, uint256, uint256, string));
+        (uint256 expiresIn_, address sender,, uint256 credId, string memory credURL, uint16 buyR, uint16 sellR, uint256 nonce) =
+            abi.decode(signedData_, (uint256, address, uint256, uint256, string, uint16, uint16, uint256));
+        if (buyR != buyShareRoyalty_ || sellR != sellShareRoyalty_ || nonce != updateNonce[credId]++) revert Unauthorized();
+        if (sellShareRoyalty_ > creds[credId].sellShareRoyalty) revert RoyaltyIncreaseNotAllowed();
```

#### Why this severity

**Item default P1 kept:** an untrusted party takes part of other users' principal (their share value), not only fees or yield.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:N/VI:H/VA:N/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-005 — createCred refunds the first-share overpayment before the cred id is advanced (unverified re-entry candidate)

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Needs verification | Open | Reentrancy | `src/Cred.sol:570` |

#### Description

**Rule at stake:** each createCred call must create one cred with its own id and leave other creds' reserve untouched. \_createCredInternal writes creds[credIdCounter] (Cred.sol:561-568), buys the first share through buyShareCred (Cred.sol:570), and only then increments credIdCounter (Cred.sol:574).

The first-share buy refunds any excess to the caller (Cred.sol:642) and neither createCred nor \_handleTrade is protected against re-entry.

A perspective reviewer reported that a contract sender can re-enter createCred from that refund with another approved payload (createCred payloads carry no nonce), so the inner call writes the same cred id again, including its bonding curve, while supply carries over; and that when more than one curve with different pricing is whitelisted, shares bought on one curve could be sold on the other against the shared Cred reserve.

With a single curve the reported effects are wrong ids for the Merkle root and events. The main agent's verification of this candidate was stopped by a safety system; it was not traced further, no PoC was run, and the claim is unverified.

#### Other locations

- `src/Cred.sol:574`
- `src/Cred.sol:642`

#### Impact

**If it holds:** loss of the shared Cred ETH reserve that backs other creds' shares when two differently priced curves are whitelisted (the deploy script deploys FixedPriceBondingCurve next to BondingCurve); with one curve, Merkle roots and events attached to the wrong cred id. Unverified.

#### Exploit scenario

Reported by the reviewer, not verified:

1. Contract sender holds approved createCred payloads.
2. It calls createCred (Cred.sol:232) with excess value; the refund at Cred.sol:642 re-enters createCred before Cred.sol:574.
3. The inner call rewrites the same cred id.

**Result (claimed):** cred parameters replaced mid-creation; with two whitelisted curves, reserve imbalance.

#### Proof

Not attempted. The main agent was stopped by a safety system while tracing this candidate; per the audit rules the step was not retried and the conclusion is left unverified. A person should verify it with a Foundry test before closing.

#### Recommendation

Make createCred and the single-trade functions non-reentrant (share the existing locked flag) and increment credIdCounter before the first-share buy, or send the refund only after all state is final.

```diff
--- a/src/Cred.sol
+++ b/src/Cred.sol
@@
-    function createCred(...) public payable whenNotPaused {
+    function createCred(...) public payable whenNotPaused nonReentrant {
@@ _createCredInternal
-        buyShareCred(credIdCounter, 1, 0);
-        emit CredCreated(creator_, credIdCounter, credURL_, credType_, verificationType_);
-        credIdCounter += 1;
-        return credIdCounter - 1;
+        uint256 credId = credIdCounter++;
+        _handleTrade(credId, 1, true, _msgSender(), 0);
+        emit CredCreated(creator_, credId, credURL_, credType_, verificationType_);
+        return credId;
```

#### Why this severity

Item default P0 lowered one level: the reported reserve loss needs a second, differently priced curve to be whitelisted in Cred, which the current deployment script does not do. Unverified because the verification step was stopped by a safety system.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:P/PR:L/UI:N/VC:N/VI:H/VA:N/SC:N/SI:N/SA:N`

**Resolution** — Open.

## 5. Medium findings

Each Medium finding in brief: where it is, what goes wrong, and the fix.

### SEC-007 — Overpayment on claims made through the art contract is refunded to the art contract and locked there

`src/PhiFactory.sol:739-741` · Payments and refunds · Open

Claims made through an art contract refund overpayment to the art contract instead of the user; the clone has no way to withdraw it, so the excess is lost.

**Fix** — Refund the original payer, or require the exact fee on this path.

### SEC-008 — Public \_addCredIdPerAddress / \_removeCredIdPerAddress let anyone block another holder from selling their last share

`src/Cred.sol:685` · Access control · Open

Two public helpers in Cred let anyone edit any holder's position list, after which that holder's sale of their last share of a cred reverts.

**Fix** — Make both helpers internal.

### SEC-009 — Buy refund is sent before the share lock is written, so a contract can buy, collect curator rewards and sell in one transaction

`src/Cred.sol:640-644` · Reentrancy · Open

A single buy refunds excess ETH before writing the share-lock timestamp, so a contract can buy, trigger curator reward distribution and sell in one transaction, taking most of a cred's reward pool.

**Fix** — Write the lock timestamp before any external call and make single trades non-reentrant.

### SEC-011 — Holders who sold out are never removed from the share map, so distribute() can be made to run out of gas and freeze a cred's reward pool

`src/Cred.sol:680` · Denial of service · Open

Addresses that sold out stay in the holder map, so distribute() loops over every past holder and can be pushed past the block gas limit, freezing that cred's reward pool.

**Fix** — Remove zero-balance holders and switch to pull-based reward claims.

### SEC-012 — Anyone can restart another holder's 10-minute sell lock by buying them one share

`src/Cred.sol:186-189` · Access control · Open

buyShareCredFor and batchBuyShareCred let anyone reset another holder's 10-minute sell lock by buying them one share.

**Fix** — Only reset the lock for the buyer's own purchases.

### SEC-013 — Art contracts keep the fee destination and royalty recipient they were created with

`src/art/PhiNFT1155.sol:109` · Configuration · Open

Art contracts cache the protocol fee destination and default royalty recipient at creation and never follow later changes made in the factory.

**Fix** — Read these addresses from the factory at use time.

### SEC-014 — Anyone can replay a minter's claim with a different image URI and overwrite that minter's token metadata

`src/PhiFactory.sol:327-346` · Data integrity · Open

Because claim signatures and Merkle proofs do not bind the image URI and are reusable, anyone paying a mint fee can overwrite another minter's token image and data.

**Fix** — Bind the image URI in the signed data and let only the minter set it.

### SEC-015 — Merkle claims do not bind the referrer, so minters divert the referral share from the artist to a second address

`src/PhiFactory.sol:278` · Payments and refunds · Open

Merkle claims do not bind the referrer, so minters route the referral share, which would otherwise go to the artist, to a second address of their own.

**Fix** — Include the referrer in the leaf or ignore it for Merkle claims.

### SEC-016 — The artist can change soulbound status and other settings of already minted tokens at any time

`src/PhiFactory.sol:215-257` · Access control · Open

The artist can change soulbound status, mint window and fees of an art at any time, including for tokens already minted.

**Fix** — Fix soulbound status at mint time and pause-gate settings changes.

## 6. Low findings

| ID | Title | Location | Recommendation | Status |
|---|---|---|---|---|
| SEC-018 | setProtocolFeePercent has no upper bound; a high value makes every sell revert | `src/Cred.sol:147-150` | Cap protocolFeePercent (for example at 1000 bps) in setProtocolFeePercent and initialize. | Open |
| SEC-019 | Protocol mint fee and art-creation fee are capped as basis points but charged as wei | `src/PhiFactory.sol:422-434` | Treat both as wei amounts with a sensible wei cap (or as bps and compute them from the price), and align the documentation. | Open |
| SEC-020 | getPositionsForCurator writes results at the loop index instead of the output index | `src/Cred.sol:509-516` | Write to credIds[index] and amounts[index]. | Open |
| SEC-021 | Buy quotes charge a creator fee at supply 0 that execution does not charge | `src/curve/BondingCurve.sol:141-148` | Return 0 immediately when supply is 0 so quotes match execution. | Open |
| SEC-022 | Reward and position events can be spoofed or are missing | `src/reward/PhiRewards.sol:123-148` | Restrict handleRewardsAndGetValueSent to art contracts created by the factory and emit events for list changes. | Open |
| SEC-023 | createArt reverts unless exactly the art-creation fee is sent | `src/art/PhiNFT1155.sol:151-153` | Refund the excess to the original payer from the factory, or add a receive path and forward it. | Open |
| SEC-024 | Artist royalty basis points are not capped | `src/abstract/CreatorRoyaltiesControl.sol:58-63` | Reject royaltyBPS above 10000 (or a lower product cap). | Open |
| SEC-025 | The EOA-only claim check can be bypassed through claim() and the art contract | `src/PhiFactory.sol:706` | Remove the tx.origin check or enforce the intended restriction consistently on every path. | Open |
| SEC-026 | Each createArt overwrites the Merkle root shared by all arts of the cred | `src/PhiFactory.sol:617` | Set the root only when the cred's first art is created, or store the root per art. | Open |
| SEC-027 | createArt does not validate artist or receiver, and artist and creator roles cannot be transferred | `src/PhiFactory.sol:196-213` | Validate artist and receiver at creation and add a two-step transfer for the artist and creator roles. | Open |
| SEC-028 | Removing a curve from the whitelist does not stop existing creds from using it | `src/Cred.sol:170-173` | Check the whitelist in \_handleTrade or add a per-cred curve migration. | Open |
| SEC-029 | A price limit of 0 disables slippage protection and trades have no deadline | `src/Cred.sol:615` | Require a non-zero limit (or a deadline) for user trades and set it in the front end. | Open |
| SEC-030 | Pausing an art contract does not stop token transfers, contrary to its NatSpec | `src/PhiFactory.sol:169-186` | Gate transfers with whenNotPaused or correct the documentation. | Open |
| SEC-031 | withdrawFor lets anyone force a holder's rewards out to the holder | `src/abstract/RewardControl.sol:96-98` | Restrict withdrawFor to the holder or an approved operator. | Open |
| SEC-032 | Cred signatures carry no chain, contract or nonce binding and do not sign the creator or royalties | `src/Cred.sol:243-253` | Use EIP-712 with chain id, contract and nonce, and sign creator\_ and royalties. | Open |
| SEC-033 | Creator share royalties are escrowed in PhiRewards although the docs say they are paid directly | `src/Cred.sol:651-653` | Align the documentation or pay creators directly. | Open |
| SEC-034 | An art royalty config of zero is read back as the 5% protocol default, and updateArtSettings always rewrites royalties | `src/abstract/CreatorRoyaltiesControl.sol:30-34` | Store an explicit "set" flag for royalties and only update them when asked. | Open |
| SEC-035 | withdrawWithSig with a signed amount of 0 withdraws the full balance at execution time | `src/abstract/RewardControl.sol:100-109` | Reject amount 0 in withdrawWithSig or document the meaning in the typed data. | Open |
| SEC-036 | Cred and PhiFactory can be upgraded instantly by a single owner | `src/Cred.sol:937` | Put upgrades behind a multisig and timelock. | Open |
| SEC-037 | Pausing Cred also blocks sells | `src/Cred.sol:100` | Keep sells open while paused, or bound the pause duration. | Open |
| SEC-038 | A reverting fee destination or rewards contract freezes all Cred trades | `src/Cred.sol:136-157` | Accrue fees internally and let them be pulled. | Open |
| SEC-039 | Any whitelisted curve prices against the shared Cred reserve of all creds | `src/Cred.sol:163-166` | Keep per-cred reserve accounting and review curves before whitelisting. | Open |
| SEC-040 | BondingCurve.setCredContract changes fee and royalty inputs for every cred | `src/curve/BondingCurve.sol:34-36` | Make it immutable or emit an event and validate it. | Open |
| SEC-041 | PhiRewards reward amounts are unbounded and change the mint price immediately | `src/reward/PhiRewards.sol:39-63` | Add caps and a delay. | Open |
| SEC-042 | updateCuratorRewardsDistributor can redirect every mint's curator reward | `src/reward/PhiRewards.sol:68-71` | Timelock the change. | Open |
| SEC-043 | CuratorRewardsDistributor.updatePhiRewardsContract can redirect all pooled curator rewards | `src/reward/CuratorRewardsDistributor.sol:49-55` | Timelock the change. | Open |
| SEC-044 | PhiFactory.withdraw sweeps users' unrefunded overpayments | `src/PhiFactory.sol:786-788` | Refund overpayments (SEC-001) so the factory holds no user ETH. | Open |
| SEC-045 | PhiFactory.setPhiRewardsAddress redirects all mint rewards | `src/PhiFactory.sol:397-400` | Timelock the change. | Open |
| SEC-046 | setErc1155ArtAddress decides the code of every future art contract | `src/PhiFactory.sol:404-407` | Timelock the change. | Open |

### Centralization risks

| Role | Power | If compromised or malicious | Mitigation |
|---|---|---|---|
| Owner | setProtocolFeePercent has no upper bound; a high value makes every sell revert | The owner can set protocolFeePercent to any value; when it plus a cred's sell royalty exceeds 10000, price - protocolFee - creatorFee underflows and every sell of that cred reverts (above 10000 for all creds), freezing the share reserve. | Cap protocolFeePercent (for example at 1000 bps) in setProtocolFeePercent and initialize. |
| Owner | Each createArt overwrites the Merkle root shared by all arts of the cred | credMerkleRoot[credChainId][credId] is written on every createArt from signed credData; a later (or replayed, see SEC-002) payload with another root, or a SIGNATURE-type payload with a zero root, changes Merkle eligibility for every earlier art of that cred. | Set the root only when the cred's first art is created, or store the root per art. |
| Owner | Removing a curve from the whitelist does not stop existing creds from using it | removeFromWhitelist only blocks new creds; existing creds keep pricing on a removed curve, so a faulty curve can only be stopped by pausing all of Cred. | Check the whitelist in \_handleTrade or add a per-cred curve migration. |
| Owner | Cred and PhiFactory can be upgraded instantly by a single owner | \_authorizeUpgrade is onlyOwner with no timelock; the owner can replace the logic holding the Cred share reserve. | Put upgrades behind a multisig and timelock. |
| Owner | Pausing Cred also blocks sells | whenNotPaused covers sellShareCred and batchSellShareCred, so a pause freezes all holders' exits. | Keep sells open while paused, or bound the pause duration. |
| Owner | A reverting fee destination or rewards contract freezes all Cred trades | Every trade pushes fees synchronously to protocolFeeDestination and PhiRewards; the owner can set either to an address that reverts, blocking buys and sells. The same holds for PhiFactory.setProtocolFeeDestination (PhiFactory.sol:411, used at PhiFactory.sol:742), which blocks every claim. | Accrue fees internally and let them be pulled. |
| Owner | Any whitelisted curve prices against the shared Cred reserve of all creds | addToWhitelist accepts any curve; an asymmetric curve could drain ETH backing other creds' shares. | Keep per-cred reserve accounting and review curves before whitelisting. |
| Owner | BondingCurve.setCredContract changes fee and royalty inputs for every cred | The owner can repoint the contract that supplies protocol fee and royalties, with no event or zero check. | Make it immutable or emit an event and validate it. |
| Owner | PhiRewards reward amounts are unbounded and change the mint price immediately | The four reward setters have no bounds and apply to claims already in flight. | Add caps and a delay. |
| Owner | updateCuratorRewardsDistributor can redirect every mint's curator reward | The owner can point curator rewards at any contract or at zero (rewards then go to the artist). | Timelock the change. |
| Owner | CuratorRewardsDistributor.updatePhiRewardsContract can redirect all pooled curator rewards | The next distribute() sends a cred's whole pool to the configured contract. | Timelock the change. |
| Owner | PhiFactory.withdraw sweeps users' unrefunded overpayments | The factory balance consists of users' claim overpayments (SEC-001); the owner sends it to the protocol fee destination. | Refund overpayments (SEC-001) so the factory holds no user ETH. |
| Owner | PhiFactory.setPhiRewardsAddress redirects all mint rewards | Art contracts read the rewards address live, so the owner controls where every mint reward goes. | Timelock the change. |
| Owner | setErc1155ArtAddress decides the code of every future art contract | New creds get clones of whatever implementation the owner sets. | Timelock the change. |

## 7. Severity classification

| Severity | Meaning |
|---|---|
| Critical (P0) | Direct, irreversible loss of funds, full privilege takeover or large-scale data exposure with no special preconditions. |
| High (P1) | Loss of funds, privilege escalation or sensitive data exposure that needs some precondition (a configuration, timing or routine operation). |
| Medium (P2) | Limited impact, or needs high privileges or several preconditions. |
| Low (P3) | Defense in depth and hardening. |

## 8. Disclaimer

This assessment was performed with AI-assisted tooling and reflects the code at the commit listed above. It is not a guarantee that the code is free of vulnerabilities and does not replace an independent professional audit.
