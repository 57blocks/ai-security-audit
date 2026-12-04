# Card web3/signatures: signed messages, permits, meta-transactions and claims

**Use when** the code verifies an off-chain signature (orders, vouchers, withdrawals, allowlist mints, oracle reports, governance votes by signature), accepts a permit, relays meta-transactions, or pays out claims from a Merkle root or receipt.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Every signature is single-use.** Include a per-signer nonce in the signed data and consume it on success, or mark the message digest as used; never use the signature bytes as the "used" key. (W3-28)
2. **Bind the domain.** The signed data includes the chain or network id and this contract's or program's address (a typed-data domain with name and version), so a signature for a testnet, a fork, another deployment or another product cannot be replayed here. (W3-29; EVM: EVM-23)
3. **Bind every parameter that moves value.** Signer, recipient, token, amount, price, fee, nonce, deadline and the action type are all in the signed structure; nothing that changes the outcome is taken unsigned from the caller. (W3-30)
4. **Separate actions get separate types.** A signature for one function (withdraw) cannot be accepted by another (claim, cancel, vote): each action has its own type hash or an action field that is checked. (W3-30, W3-28)
5. **Signatures expire and can be cancelled.** Check a deadline; give users a way to burn their current nonce; when a signer key or role changes, invalidate what the old key signed. (W3-31)
6. **Recover safely.** Treat a recovery result of the zero address, a malformed signature or a non-canonical signature as invalid; compare the recovered signer to the expected one explicitly; support contract-wallet signatures where users may be smart accounts. (W3-28; EVM: EVM-21, EVM-22, EVM-25)
7. **Front-run-safe permits.** A permit that someone else already submitted must not make the user's call fail: try the permit, and on failure accept the call when the allowance already covers it. Pull only from the account that signed or from the caller, never from a caller-chosen `from`. (W3-32)
8. **Claims are marked used before paying, keyed by every uniqueness dimension.** A Merkle or receipt claim records `claimed[index]` (or `[epoch][index]`, `[account][round]`) before the transfer, pays the account in the leaf, and hashes the leaf so it cannot be confused with an inner node. (W3-25)
9. **Front-runnable submissions are bound to the submitter.** Answers, bids and first-come rewards use commit-reveal with the sender in the commitment. (W3-36)

## Template
```text
TYPE = "Withdraw(owner, token, amount, recipient, nonce, deadline)"    # 3, 4
DOMAIN = {name, version, chain_id, this_contract}                       # 2

withdraw_with_sig(owner, token, amount, recipient, deadline, sig):
  require(now <= deadline)                                              # 5
  require(recipient != zero)
  digest = typed_hash(DOMAIN, hash(TYPE, owner, token, amount, recipient, use_nonce(owner), deadline))   # 1
  require(is_valid_signature(owner, digest, sig))   # rejects zero signer, high-s; contract wallets  # 6
  balances[owner][token] -= amount
  transfer(token, recipient, amount)

cancel_nonce(): use_nonce(caller)                                       # 5

deposit_with_permit(token, amount, permit):
  try token.permit(caller, self, amount, ...) catch: require(allowance(caller, self) >= amount)   # 7
  transfer_from(token, caller, self, amount)

claim(index, account, amount, proof):
  require(not claimed[index])
  leaf = hash(hash(index, account, amount))                             # 8 double hash
  require(verify(proof, ROOT, leaf))
  claimed[index] = true                                                 # 8 mark first
  transfer(token, account, amount)
```

## Wrong vs right
```solidity
// Wrong: no nonce, no domain, recipient unsigned, zero-address signer accepted, signature bytes as the dedup key
bytes32 h = keccak256(abi.encodePacked(owner, amount));
address s = ecrecover(h, v, r, s_);
require(s == signer);                       // signer unset (0) + invalid sig → passes
require(!used[sig]); used[sig] = true;      // malleable: a second encoding replays
token.transfer(msg.sender, amount);

// Right
bytes32 digest = _hashTypedDataV4(keccak256(abi.encode(
    WITHDRAW_TYPEHASH, owner, token, amount, recipient, _useNonce(owner), deadline)));
if (block.timestamp > deadline) revert Expired();
if (!SignatureChecker.isValidSignatureNow(owner, digest, sig)) revert BadSignature();
```

## Negative tests to write
- The same signature submitted twice → second call reverts.
- The signature with any one field changed by the submitter (recipient, amount, token, deadline) → reverts.
- A signature made for another chain id or another deployment of the contract → reverts.
- A signature for action A submitted to action B → reverts.
- After the deadline → reverts; after `cancelNonce` → reverts.
- A garbage signature when the expected signer is unset, and the high-s twin of a valid signature → revert.
- Someone front-runs the permit → the user's deposit still succeeds using the existing allowance.
- Merkle claim twice, a claim with another account's leaf, and an inner node passed as a leaf → revert.

Chain specifics (OpenZeppelin `EIP712`, `Nonces`, `ECDSA`, `SignatureChecker`, `MerkleProof`, `BitMaps`): [evm/fw-solidity.md](../evm/fw-solidity.md), section "signatures".
