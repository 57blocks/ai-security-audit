# sec-web3-solana protocol page: state compression (cNFTs and compressed accounts)

Part of [sec-web3-solana](../SKILL.md). Chain-agnostic principles live in [sec-web3-common proto-nft](../../sec-web3-common/refs/proto-nft.md) (ownership, royalties, metadata), [proto-zk-privacy](../../sec-web3-common/refs/proto-zk-privacy.md) (nullifiers, proof binding) and the Merkle leaf rules in [proto-airdrop-launchpad](../../sec-web3-common/refs/proto-airdrop-launchpad.md). This page covers state kept as Merkle-tree leaves on Solana: spl-account-compression trees with Bubblegum compressed NFTs, programs that keep their own compressed records, and compressible accounts whose data moves between a normal account and a tree leaf.

## Classify the variant first
- **Consumer of cNFTs**: a marketplace, staking, escrow or gating program that takes a Bubblegum cNFT as input. Main questions: how it proves ownership, and how it takes custody (transfer to a PDA vs delegate).
- **Tree owner / minter**: a program or service that creates trees and mints into them (tree authority, tree delegate, public tree flag, collection verification).
- **Custom compressed state**: the program hashes its own records into a concurrent Merkle tree (via spl-account-compression CPIs) and later updates them with proofs.
- **Validity-proof compressed accounts**: account state stored as leaves in state trees, with addresses in an address tree and spent inputs nullified, checked by a ZK validity proof in a system program; programs read and write them through CPIs.
- **Compressible accounts**: ordinary accounts (often token accounts or PDAs) whose rent a sponsor pays and which can be compressed to a leaf when idle and decompressed on use.

## Key invariants
1. Ownership and data are proven on-chain against a root the tree program accepts, in the same instruction that acts on them; nothing is taken from an indexer or RPC response (SOL-73).
2. The leaf hash commits to every field that matters (asset id or address, owner, delegate, nonce or leaf index, data and creator hashes, type or version), and a leaf cannot be confused with an inner node.
3. Each compressed input is consumed exactly once: replaced, nullified or burned in the instruction that uses it (W3-25).
4. Compress followed by decompress returns exactly the original account data, owner and lamports (minus documented fees), and decompress cannot run twice for one leaf.
5. Rent paid by a sponsor goes back to that sponsor (or a documented recipient) when the account is compressed or closed, never to the caller (SOL-19).

## Main attack patterns
1. **Indexer as source of truth**: the program or its backend reads the owner of a cNFT from a DAS / indexer API and signs or acts on it, or accepts `owner` as an instruction argument without a leaf proof; a stale or malicious indexer, or a forged argument, makes someone else's asset count (SOL-73, SOL-70, SOL-71).
2. **Proof vs root confusion**: the program verifies a proof against a root passed in by the caller and never checks it against the tree account, or checks a cached root it stored earlier. spl-account-compression accepts a root only if it is still in the tree's changelog buffer and fast-forwards the proof through later changes; a program that skips this and does its own verification accepts proofs for leaves that have since changed (SOL-73).
3. **Proof invalidation DoS**: on a shared or public tree, an attacker makes more changes than the changelog buffer holds between proof generation and execution, so honest transactions fail; a small canopy makes proofs so long the instruction exceeds the transaction size or account limits (SOL-45, SOL-73).
4. **Proof nodes in `remaining_accounts`**: proof nodes are appended as accounts; a program that also reads other accounts from `remaining_accounts` by index can be fed a proof node as a config account or vice versa (SOL-08).
5. **Weak leaf schema in custom trees**: leaf hash omits the leaf index, owner or a type tag, so one valid leaf can be replayed at another index or as another record type; 64-byte leaves hashed like inner nodes allow second preimages (W3-30; Merkle leaf rules in proto-airdrop-launchpad).
6. **Delegate vs owner**: a Bubblegum delegate can transfer or burn the cNFT, and a transfer resets the delegate; an escrow that relies on being delegate (instead of owner) loses the asset when the owner transfers it, and a program that checks only `leaf_owner` misses a live delegate (SOL-34, SOL-03).
7. **Double consume**: a compressed input is used without being replaced or nullified, or two inputs with the same address are accepted in one instruction (W3-25, W3-85, W3-84).
8. **Decompress/compress asymmetry**: compressing drops a field (delegate, close authority, frozen state, extension data) that decompress cannot restore, or decompress recreates the account at a PDA someone can pre-create (SOL-15, SOL-16, W3-10).
9. **Compressible account lifecycle**: anyone can compress an idle account and take its rent, or compress a hot account (a pool vault, an oracle) so every user must decompress first; a program reads a compressed-away account as missing or zero and re-initializes it (SOL-19, SOL-16, SOL-64).
10. **Events as state**: indexers rebuild trees from the noop/log changelog; consumers that treat the logged change as authoritative without re-proving it inherit any log spoofing from inner instructions (SOL-70).
11. **Tree authority and minting**: public trees let anyone mint; collection verification not enforced, so a fake cNFT with the right name passes a gate that checks only metadata (SOL-54, W3-01).

## Per-instruction worksheet
| Instruction | Check |
|---|---|
| Accept / stake / list a cNFT | Proof verified by CPI to Bubblegum or account compression against the tree passed and checked (owner = compression program, tree matches stored collection tree); asset id re-derived from tree and nonce; collection verified; custody by transfer to a PDA, not by delegation. |
| Release / unstake | Transfer signed by the PDA owner; proof built from current state; destination is the recorded owner; record closed (SOL-18). |
| Custom leaf update | Leaf schema includes index, owner, type tag; old leaf proven before replace; root from the tree account; changelog and canopy sized for expected concurrency. |
| Compressed-account CPI | Inputs nullified once; output addresses unique in the address tree; validity proof covers every input and output the program relies on; owner program of each compressed account checked. |
| Compress / decompress / close | Who may trigger it; rent recipient; all fields preserved; one-time decompress; post-decompress account validated like a fresh account (SOL-02, SOL-04). |

## What to audit first
1. Every place ownership of a compressed asset or record is decided, and whether a proof is checked there.
2. Root source and tree account validation.
3. Leaf schema and hashing for any custom tree.
4. Custody model for cNFTs (owner vs delegate).
5. Compress/decompress and rent flows for compressible accounts.
6. Off-chain components that read indexers and then sign or submit transactions.

## Sources
- spl-account-compression (concurrent Merkle tree, changelog, canopy): https://github.com/solana-program/account-compression
- Metaplex Bubblegum (leaf schema, delegate, asset id): https://github.com/metaplex-foundation/mpl-bubblegum ; developer docs: https://developers.metaplex.com/bubblegum
