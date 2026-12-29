# Security Audit Report — Solana Record Service (solana-record-service)

**Prepared by** 57Blocks · **For**  · **Date** 2026-12-29 · **Commit** `d98ba1eb6a09`

## 1. Summary

Scan level: full. The whole scope was read line by line.

We assessed the Solana Record Service on-chain program (program/src, pinocchio with Token-2022 CPIs) at the audited commit, covering all 12 instructions. The most serious issue is Critical: the delegate check never ties the class account to the record, so any wallet that creates its own permissioned class can take over, rewrite or delete any record and steal any tokenized-record NFT. A High issue follows from a missing address check in tokenization: anyone can mint into another issuer's collection. Account owner, signer and discriminator checks and the Token-2022 CPI encodings are otherwise sound. All published Critical and High findings were reproduced with unit tests against the built program. Further findings from this run are withheld from this published copy while they are coordinated with the maintainers: 1 High and 1 Medium.

| Severity | Found | Fixed | Acknowledged | Open | Of which unverified |
|---|---|---|---|---|---|
| Critical (P0) | 1 | 0 | 0 | 1 | 0 |
| High (P1) | 1 | 0 | 0 | 1 | 0 |
| Medium (P2) | 6 | 0 | 0 | 6 | 0 |
| Low (P3) | 13 | 0 | 0 | 13 | 0 |

Fix first:

- **SEC-001** Delegate check accepts any permissioned class, so anyone can take over, delete or steal any record and any tokenized-record NFT (Critical · Verified by test)
- **SEC-003** MintTokenizedRecord does not bind the class or group to the record, so anyone can mint tokens into another issuer's collection and fill it (High · Verified by test)

## 2. Scope and limitations

- Paths in scope: `program/src`
- Commit: `d98ba1eb6a09de1b6cf8f2bc6e3b6418f5886e25`
- Out of scope: program/src/tests.rs (test module); sdk/; tests/; codama.ts; Cargo.toml / package manifests (read for context only)
- Built program SHA-256 (cargo build-sbf, platform-tools v1.48): eef47ab4ee51be12a76ec2648eb50ebe902b9fed70c4260fc64ea250328cc1a5. No deployed address was given, so no comparison with on-chain code was made.
- Scan level: full. The whole scope was read line by line.
- Coverage: 39 of 39 files read in full (100.0% of in-scope lines); 12 of 12 entry points reviewed; one review shard; 0 files not read in full.
- Methodology: automated analysis (gitleaks, osv-scanner, deps-manifest, suppressions, cargo-clippy, agave-cli (cargo build-sbf), cargo test, anchor, radar) + AI-assisted multi-perspective manual review + adversarial verification of every Critical/High finding.
- The audit's working records (coverage, review tables, dismissed candidates) are not published with this example.

### Limitations

- Tools that did not run successfully: anchor.
- The program's upgrade authority and deployment process are outside the repository and were not assessed.
- Stateful invariant fuzzing was not run; the program moves no fungible value, and targeted unit tests against the built program were used for every Critical and High finding instead.
- The oracle and price perspective was merged into the state and lifecycle perspective because the program has no price or valuation logic.
- Intended freeze and expiry semantics are not documented; the related findings are rated against the instruction doc comments.
- No safety-system stop was seen in the main agent and none was reported by sub-agents.

### Invariant tests

No invariant fuzzing campaign was run. The six unit tests in program/tests/sec_poc_srs.rs exercise the broken properties and should be kept, inverted, as regression tests once fixed.

## 3. System overview and trust model

The program keeps a registry of classes and records. Anyone can create a class and becomes its authority; a permissioned class lets only its authority create records and makes it a delegate over the class's records. Records are owned by a public key and can be tokenized into a 1-supply Token-2022 NFT whose mint is a program-derived address acting as mint, freeze, close and permanent-delegate authority; the NFT joins a per-class token group. Assets: record ownership and data, record NFTs in holders' token accounts, and the rent held by class, record, mint and group accounts. Privileged roles: the class authority (over its own permissioned class), the record owner and the token holder. External dependencies: the System, Token-2022 and Associated Token Account programs, called with constant program ids.

## 4. Critical and High findings

### SEC-001 — Delegate check accepts any permissioned class, so anyone can take over, delete or steal any record and any tokenized-record NFT

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| Critical (P0) | Verified by test | Open | Access control | `program/src/state/record.rs:124-140` |

#### Description

**Rule broken:** only the record owner (or token holder) or the authority of the record's OWN permissioned class may act on a record. `Record::validate_delegate` (record.rs:124-140) checks that the class account passed in the remaining accounts is owned by the program, has discriminator 1, has `is_permissioned == 1`, and that the signer is its authority.

It never compares the class account's key with the class stored in the record (`record.data[1..33]`). CreateClass is permissionless, so any wallet can create a permissioned class it controls and present it as delegate proof for any record of any class.

Every writer reaches this check: the Pubkey-owner path `check_owner_or_delegate` (record.rs:171-173) used by UpdateRecord, TransferRecord, DeleteRecord, FreezeRecord and MintTokenizedRecord, and the tokenized path `check_owner_or_delegate_tokenized` (record.rs:230-232) used by FreezeTokenizedRecord, TransferTokenizedRecord and BurnTokenizedRecord, after which the program signs as the record's mint PDA, the permanent delegate and freeze authority of every record token.

**Trigger condition:** none beyond one CreateClass call; it works on records of permissioned and non-permissioned classes alike.

#### Other locations

- `program/src/state/record.rs:171-173`
- `program/src/state/record.rs:230-232`
- `program/src/instructions/update_record.rs:44`
- `program/src/instructions/transfer_record.rs:41`
- `program/src/instructions/delete_record.rs:40`
- `program/src/instructions/freeze_record.rs:36`
- `program/src/instructions/mint_tokenized_record.rs:81`
- `program/src/instructions/freeze_tokenized_record.rs:48`
- `program/src/instructions/transfer_tokenized_record.rs:55`
- `program/src/instructions/burn_tokenized_record.rs:54`

#### Impact

Total loss of integrity of the registry: any wallet can steal every record and every tokenized-record NFT, rewrite any record's data, freeze or thaw any holder's token, and permanently delete any record (the tombstone blocks re-creation at the same seed), collecting the deleted records' rent. No victim action is needed and the cost is one CreateClass rent deposit.

#### Exploit scenario

**Preconditions:** the attacker holds any wallet; the victim holds a record (any class) or a tokenized-record NFT.

1. Attacker calls CreateClass with `is_permissioned = 1` (create_class.rs:41) and becomes authority of class A.
2. **Pubkey record:** TransferRecord with authority = attacker, record = victim record, remaining account = class A, new_owner = attacker (transfer_record.rs:41 → record.rs:171-173) → record owner becomes the attacker. If the record is frozen, FreezeRecord(false) through the same path first. DeleteRecord with payer = attacker tombstones the record forever and pays its rent above 897,840 lamports to the attacker (delete_record.rs:75 → utils.rs:58-60). UpdateRecord rewrites the data.
3. **Tokenized record:** TransferTokenizedRecord with token_account = victim's ATA, new_token_account = attacker's token account for the same mint, remaining account = class A (transfer_tokenized_record.rs:55 → record.rs:230-232) → the program signs TransferChecked as the permanent delegate (transfer_tokenized_record.rs:109-117) and the NFT moves to the attacker. BurnTokenizedRecord and FreezeTokenizedRecord work the same way.

**Result:** arbitrary transfer, overwrite, freeze or deletion of every record and every record NFT in the program.

#### Proof

Unit tests (Mollusk with the real Token-2022 and ATA programs) in security-audit/poc/sec_poc_srs.rs (copy at program/tests/sec_poc_srs.rs); output security-audit/poc/sec_poc_srs.output.txt: `sec_poc_cross_class_delegate_pubkey_record` (control: transfer without a class fails; with the attacker's own class, transfer, update and delete of the victim record succeed, attacker gained 9,102,160 lamports) and `sec_poc_cross_class_delegate_steal_tokenized_record` (victim ATA balance 1 → 0, attacker token account 0 → 1).

Success criterion fixed before running: victim record or token changes hands while the no-class control fails.

**Result:** passed.

#### Recommendation

Bind the delegate proof to the record: in `validate_delegate` (or in both callers) require `class.key() == record.data[CLASS_OFFSET..CLASS_OFFSET+32]` before accepting the class authority, and pass the record data in. Keep the owner/discriminator/permissioned/signer checks. Add negative tests with a foreign permissioned class for all eight instructions that use the delegate path.

```diff
--- a/program/src/state/record.rs
+++ b/program/src/state/record.rs
@@ pub fn validate_delegate(
-    pub fn validate_delegate(class: &AccountInfo, authority: &AccountInfo) -> Result<(), ProgramError> {
+    pub fn validate_delegate(record_data: &[u8], class: &AccountInfo, authority: &AccountInfo) -> Result<(), ProgramError> {
         Class::check_program_id(class)?;
+        // The class must be the record's own class
+        if class.key().ne(&record_data[CLASS_OFFSET..CLASS_OFFSET + size_of::<Pubkey>()]) {
+            return Err(ProgramError::InvalidAccountData);
+        }
         let class_data = class.try_borrow_data()?;
@@ check_owner_or_delegate
-        Self::validate_delegate(class, authority)
+        Self::validate_delegate(&data, class, authority)
@@ check_owner_or_delegate_tokenized
-        Self::validate_delegate(class, authority)
+        Self::validate_delegate(&record_data, class, authority)
```

#### Why this severity

Meets the P0 definition in severity.md: arbitrary transfer out of other users' assets (record NFTs) and unauthorized write/delete of other users' records, reachable by anyone (a self-created class is the only requirement), no victim action, unbounded across all records.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:N/VI:H/VA:H/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-003 — MintTokenizedRecord does not bind the class or group to the record, so anyone can mint tokens into another issuer's collection and fill it

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Token integrity | `program/src/instructions/mint_tokenized_record.rs:81` |

#### Description

**Rule broken:** the group (collection) of class X must contain only tokens of records of class X. On the owner path `check_owner_or_delegate` returns at record.rs:159-164 without looking at the class account, and MintTokenizedRecord never compares `class.key()` with `record.data[1..33]`; the class account need not even be owned by the program.

The class key seeds the group PDA (lines 193-199), and the program then signs as that group PDA's update authority to add the new mint as a member (409-436). In addition, when the passed `group` is already an initialised Token-2022 mint (line 140), it is never re-derived, so any group whose update authority signs the transaction is accepted.

**Writers that reach it:** the owner path (any record owner) and the delegate path of MintTokenizedRecord.

**Trigger:** the attacker owns any record, e.g. in its own non-permissioned class.

#### Other locations

- `program/src/instructions/mint_tokenized_record.rs:140-149`
- `program/src/instructions/mint_tokenized_record.rs:193-199`
- `program/src/instructions/mint_tokenized_record.rs:409-436`
- `program/src/state/record.rs:159-164`

#### Impact

**Collection spoofing:** fake record NFTs appear as members of a legitimate issuer's group, so wallets, marketplaces and verifiers that gate on group membership accept forgeries (buyers can be defrauded). The same flaw lets an outsider exhaust a victim class's group capacity and permanently block its tokenization.

#### Exploit scenario

**Preconditions:** the attacker owns record R in its own class; the victim issuer runs class X (permissioned or not).

1. Attacker calls MintTokenizedRecord for R with `class` = X and `group` = PDA["group", X] (mint_tokenized_record.rs:81, 194).
2. The program creates X's group if missing and signs InitializeMember as X's group authority (line 428-435).

**Result:** R's token is an on-chain verified member of X's collection, indistinguishable from the issuer's own tokens by group membership. Repeating with mint/burn cycles fills X's 100-member group (see SEC-004), after which the issuer's real records can never join their own collection.

#### Proof

Unit test `sec_poc_mint_into_foreign_class_group` in security-audit/poc/sec_poc_srs.rs (copy at program/tests/sec_poc_srs.rs); output security-audit/poc/sec_poc_srs.output.txt: attacker's record in the attacker's own class is minted with the issuer's class key; the issuer class's group PDA is created and owned by Token-2022 with the attacker's mint as member.

Success criterion fixed before running: mint succeeds with a foreign class.

**Result:** passed.

#### Recommendation

In MintTokenizedRecord require `class.key() == record.data[CLASS_OFFSET..CLASS_OFFSET+32]`, check the class account is program-owned with discriminator 1, and always require `group.key()` to equal the derived PDA ["group", class] (also when the group already exists).

```diff
--- a/program/src/instructions/mint_tokenized_record.rs
+++ b/program/src/instructions/mint_tokenized_record.rs
@@ fn try_from(accounts)
         Record::check_owner_or_delegate(record, Some(class), authority)?;
         let record_data = record.try_borrow_data()?;
+        // The class must be the record's own class
+        if class.key().ne(&record_data[1..33]) {
+            return Err(ProgramError::InvalidAccountData);
+        }
+        Class::check_program_id(class)?;
@@ fn derive_group_address_bump(&self)
-        Ok([try_find_program_address(&seeds, &crate::ID)
-            .ok_or(ProgramError::InvalidArgument)?
-            .1])
+        let (address, bump) = try_find_program_address(&seeds, &crate::ID)
+            .ok_or(ProgramError::InvalidArgument)?;
+        if address.ne(self.accounts.group.key()) {
+            return Err(ProgramError::InvalidSeeds);
+        }
+        Ok([bump])
```

#### Why this severity

Item default P0 (PDA seeds from an unvalidated account); the matching Token-2022 item rates group spoofing P1 when the group gates listing or authorization, which is the purpose of a record collection. Lowered to P1 by the CVSS ceiling: the loss needs a victim to accept the forged member (UI:P).

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:P/VC:N/VI:H/VA:L/SC:N/SI:N/SA:N`

**Resolution** — Open.

## 5. Medium findings

Each Medium finding in brief: where it is, what goes wrong, and the fix.

### SEC-004 — Each class's token group is capped at 100 members forever, and burned tokens still count

`program/src/instructions/mint_tokenized_record.rs:248` · Denial of service · Open

Every class's token group is created with a fixed maximum of 100 members that no instruction can raise, and burned tokens keep their slot, so tokenization of a class stops for good after 100 lifetime mints, which one attacker can reach by cycling mint and burn.

**Fix** — Make the group capacity configurable by the class authority and require the record's own class when minting.

### SEC-005 — Anyone can block class, record, mint and group creation by pre-funding the PDA address

`program/src/instructions/mint_tokenized_record.rs:216-223` · Denial of service · Open

Class, record, mint and group addresses are predictable and created with System CreateAccount, which fails once the address holds lamports, so sending about 0.0009 SOL to a class's group address blocks tokenization of that class permanently.

**Fix** — Top up, allocate and assign instead of CreateAccount when the address already holds lamports.

### SEC-006 — A freeze set by the class authority is advisory: the owner or holder can lift it, and tokenize-then-burn clears it

`program/src/instructions/freeze_record.rs:36` · Access control · Open

A freeze set by the class authority can be lifted by the record owner or token holder, and tokenizing then burning a frozen record clears the freeze while changing its owner.

**Fix** — Record who set a freeze, let only the class authority lift its own freeze, and check and preserve the freeze across tokenize and burn.

### SEC-007 — UpdateRecord and DeleteRecord ignore the frozen flag, and a class freeze only blocks new records

`program/src/instructions/update_record.rs:44` · Access control · Open

UpdateRecord and DeleteRecord never check the record's frozen flag, and a class freeze only blocks new records, so frozen records can still be rewritten or deleted.

**Fix** — Reject updates and deletes of frozen records and apply the class freeze to every record instruction.

### SEC-008 — CreateRecord does not check that the record account is the expected PDA, so duplicate class+seed records can be created

`program/src/instructions/create_record.rs:133-155` · Data integrity · Open

CreateRecord never checks that the record account is the expected program address, so a signer keypair can become a record with any class and seed, duplicating or reviving seeds.

**Fix** — Compare the record account with the derived program address and reject any other key.

### SEC-009 — DeleteRecord discards its refund computation and relies on a hard-coded rent value

`program/src/instructions/delete_record.rs:77-85` · Payments and refunds · Open

DeleteRecord throws away its refund computation and forces the record's balance to a hard-coded rent figure, so every delete will fail if rent parameters change.

**Fix** — Drop the dead refund code and derive the 1-byte rent minimum from the rent sysvar.

## 6. Low findings

| ID | Title | Location | Recommendation | Status |
|---|---|---|---|---|
| SEC-011 | Class authority can never be rotated or revoked, and the permissioned flag is immutable | `program/src/state/class.rs:114-130` | Add authority-gated instructions to rotate or renounce the class authority and to change the permissioned flag. | Open |
| SEC-012 | Metadata CPI builders read past their stack buffer when record metadata exceeds 255 bytes | `program/src/token2022/initialize_metadata.rs:62-78` | Reject or size-check metadata longer than the CPI buffer before building the instruction. | Open |
| SEC-013 | Boolean and enum flags are read from raw bytes and accept any value | `program/src/utils.rs:87-101` | Read flags as bytes and reject values other than 0 and 1. | Open |
| SEC-014 | The record expiry field is stored but never enforced | `program/src/state/record.rs:37-38` | Enforce the expiry on record actions or document that it is informational. | Open |
| SEC-015 | Default perf feature removes input length checks in the deployed build | `program/src/instructions/create_class.rs:88-117` | Keep input validation outside the perf feature and gate only logging behind it. | Open |
| SEC-016 | Release build has no overflow checks and uses unchecked arithmetic | `program/src/utils.rs:90` | Enable overflow checks in the release profile and use checked arithmetic for offsets. | Open |
| SEC-017 | No events are emitted for ownership, freeze or tokenization changes | `program/src/lib.rs:40-54` | Emit structured events for ownership, freeze, data and tokenization changes. | Open |
| SEC-018 | Rent refunds go to a payer chosen at delete time, not to whoever paid the rent | `program/src/instructions/delete_record.rs:35-40` | Refund rent to the original payer or document that refunds go to the owner's chosen account. | Open |
| SEC-019 | Class authority of a permissioned class controls every record and record NFT of the class | `program/src/state/record.rs:124-140` | Tell holders about this power and protect class authority keys with a multisig or timelock. | Open |
| SEC-020 | CreateRecord assigns a record to an owner who did not sign | `program/src/instructions/create_record.rs:52` | Require the owner's signature when creating a record in a non-permissioned class. | Open |
| SEC-021 | Re-tokenizing after a burn reuses the owner's old token account without checking its state | `program/src/instructions/mint_tokenized_record.rs:440-455` | Thaw or check the reused token account before minting on re-tokenization. | Open |
| SEC-022 | Burning the record token directly in Token-2022 strands the record forever | `program/src/instructions/burn_tokenized_record.rs:109-116` | Provide a recovery path for records whose token supply was burned outside the program. | Open |
| SEC-023 | TransferRecord is a single-step transfer to an unvalidated new owner | `program/src/instructions/transfer_record.rs:71-93` | Use a two-step record transfer or require the new owner to sign. | Open |

### Centralization risks

| Role | Power | If compromised or malicious | Mitigation |
|---|---|---|---|
| Class authority of a permissioned class | Transfer, update, delete and freeze every record of its class; transfer, burn and freeze every holder's record NFT through the program's permanent-delegate mint address | A malicious or compromised authority can take or destroy all of the class's records and NFTs, with no rotation path for its key | Hold class authority keys in a multisig, add rotation, and disclose the power to holders |

## 7. Severity classification

| Severity | Meaning |
|---|---|
| Critical (P0) | Direct, irreversible loss of funds, full privilege takeover or large-scale data exposure with no special preconditions. |
| High (P1) | Loss of funds, privilege escalation or sensitive data exposure that needs some precondition (a configuration, timing or routine operation). |
| Medium (P2) | Limited impact, or needs high privileges or several preconditions. |
| Low (P3) | Defense in depth and hardening. |

## 8. Disclaimer

This assessment was performed with AI-assisted tooling and reflects the code at the commit listed above. It is not a guarantee that the code is free of vulnerabilities and does not replace an independent professional audit.
