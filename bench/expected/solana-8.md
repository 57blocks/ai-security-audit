# Expected findings — solana-8: LazorKit program-v2 smart wallet (Accretion 2026-02) — HOLDOUT

- Repo: https://github.com/lazor-kit/program-v2
- Commit: `cd09588d2459571ceb6fe7bd8764abb139b6d3de` (report "Commit:"; the report's "Audited Commit 79cfc6c" is the remediated state and contains Report.md/issues.md with the answers)
- Report: Accretion, "LazorKit" for the Solana Foundation, 2026-02-27 (A26SFR1) — https://github.com/lazor-kit/program-v2/blob/main/audits/2026-accretion-solana-foundation-lazorkit-audit-A26SFR1.pdf
- Totals: 2 Critical, 2 High, 2 Medium, 5 Low, 3 Info. Key = all C/H/M (6). Lows/Infos not keyed (bonus).
- Paths relative to `program/src/`; line numbers refer to this commit (report line refs differ by a few lines in places).

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| ACC-C1 | Critical | P0 | Execute signature binds account indices, not account keys | processor/execute.rs:~75-112 (signed `compact_bytes` from `serialize_compact_instructions`); compact.rs | The authenticated payload covers compacted instructions that reference accounts by index only, so a submitter can reorder or substitute accounts in the transaction and redirect the wallet's signed transfers/calls. |
| ACC-C2 | Critical | P0 | Owner path of RemoveAuthority skips target-wallet check | processor/manage_authority.rs:291 `process_remove_authority`, :360-~375 (`if admin_header.role != 0 { … }`) | Target-authority header/wallet validation lives only inside the non-owner branch; an owner of any wallet can delete authority PDAs belonging to other wallets. |
| ACC-H1 | High | P1 | RemoveAuthority payload omits target and refund accounts | processor/manage_authority.rs:299-316 (`data_payload = &[]`, `target_auth_pda`, `refund_dest`) | Signature is not bound to the authority being removed or the rent recipient, so a captured valid signature can be replayed with a different target and the attacker's refund address (unauthorised removal + rent theft). |
| ACC-H2 | High | P1 | Secp256r1 authority written with 4-byte prefix but read without it | auth/secp256r1/mod.rs:116 (read offset); processor/create_wallet.rs:274-275, processor/transfer_ownership.rs:234, processor/manage_authority.rs:265 (write) | Writers insert four zero bytes after the header while the authenticator reads `rp_id_hash` and the key from `header_size`, so stored passkey data is misparsed and validation breaks for Secp256r1 authorities. |
| ACC-M1 | Medium | P2 | Truncated-slot nonce lets old slothashes be reused | auth/secp256r1/nonce.rs:10-52 (`TruncatedSlot(u16)`, `validate_nonce`) | Slot numbers are truncated (mod 1000) before computing the index difference, so a signature tied to an old slot becomes valid again after wrap-around (replay window). |
| ACC-M2 | Medium | P2 | No instruction discriminator / domain separator in signed payload | processor/create_session.rs:~120-150 (signed payload built from args + accounts only) | Payloads for different instructions can share the same format, so a signature produced for one instruction can be replayed against another. |
