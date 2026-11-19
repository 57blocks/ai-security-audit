# Solana PoC guide (LiteSVM / anchor test / solana-program-test / Mollusk)

Use together with [../SKILL.md](../SKILL.md). Goal: every P0/P1 finding has a runnable test proving **impact** (attacker balance increases, victim balance decreases, authority replaced, withdrawals permanently fail), not just "the transaction succeeded".

API names are based on material from the LiteSVM 0.18 / Anchor 1.x era; the Solana SDK has been split into many small crates (`solana-pubkey`/`solana-address`, `solana-keypair`, etc.), so take exact crate names and versions from the project's `Cargo.lock`.

## 0. Which framework to use

| Framework | Good for | Notes |
|---|---|---|
| **LiteSVM** (Rust / npm `litesvm`) | Default choice: multi-instruction transactions, forging arbitrary accounts, time travel, measuring CU | Default template of Anchor 1.0 `anchor init`; `anchor-litesvm` provides an Anchor-style wrapper |
| `anchor test` | Existing TS test suite; need behavior close to a real validator | Starts Surfpool by default since 1.0; the 2.0 TS client moves to Solana Kit |
| Mollusk (anza-xyz/mollusk) | Precise input/output and error-code assertions for a single instruction | Does not run full transactions; not suitable for multi-instruction introspection PoCs |
| `solana-program-test` | Existing BanksClient tests in older projects | Slow; not recommended for new PoCs |
| ~~solana-bankrun~~ | — | Deprecated; migrate to the LiteSVM npm package |
| Trident (Ackee) | Stateful fuzzing to find invariant violations | See section 6 |

### Harness by finding type, and evidence levels

| Finding type | Harness |
|---|---|
| One instruction accepts a bad account or argument (validation, signer, owner, PDA) | Mollusk or one LiteSVM transaction |
| Multi-step lifecycle (init → use → close → reuse, start/end legs, queues, migrations) | LiteSVM with several transactions and clock moves |
| Economic: depends on real pools, oracles or third-party program state | Surfpool mainnet fork (section 3a); LiteSVM with accounts copied from mainnet when Surfpool is not installed |
| Found by fuzzing | The shrunk `test_repro_*` from [method-invariant-fuzz.md](method-invariant-fuzz.md) |

Record the strongest evidence reached in the finding's `poc` field: **reproduced** (test passes and shows the impact) > **simulated** (fork or forged-state run) > **fuzzed** (property violation, not yet a scenario) > **attempted** (test written, did not reach the impact; say why) > **traced** (code trace only). Below "reproduced" the finding keeps its level with `confidence: needs-verification`.

**Rule**: in PoCs, **build `Instruction` and `AccountMeta` by hand**. Do not use Anchor TS automatic account resolution (`.accounts({...})` derives the correct PDA/ATA for you), which hides SOL-03/12/33-class bugs; in TS use `.accountsStrict()`.

## 1. LiteSVM base skeleton (Anchor program)

```toml
# programs/my_program/Cargo.toml
[dev-dependencies]
litesvm = "0.18"
solana-keypair = "*"      # keep the versions below consistent with litesvm's dependencies
solana-signer = "*"
solana-message = "*"
solana-transaction = "*"
solana-account = "*"
spl-token = { version = "*", features = ["no-entrypoint"] }
```

```rust
// programs/my_program/tests/poc.rs   -- run `anchor build` first to produce target/deploy/my_program.so
use anchor_lang::{AccountDeserialize, AccountSerialize, InstructionData, ToAccountMetas};
use anchor_lang::solana_program::{instruction::{AccountMeta, Instruction}, pubkey::Pubkey};
use litesvm::LiteSVM;
use solana_account::Account;
use solana_keypair::Keypair;
use solana_message::Message;
use solana_signer::Signer;
use solana_transaction::Transaction;

const SO: &str = "../../target/deploy/my_program.so";

fn setup() -> (LiteSVM, Keypair) {
    let mut svm = LiteSVM::new();
    svm.add_program_from_file(my_program::ID, SO).unwrap();
    let payer = Keypair::new();
    svm.airdrop(&payer.pubkey(), 100_000_000_000).unwrap();
    (svm, payer)
}

fn send(svm: &mut LiteSVM, ixs: &[Instruction], signers: &[&Keypair]) -> Result<u64, String> {
    let msg = Message::new(ixs, Some(&signers[0].pubkey()));
    let tx = Transaction::new(signers, msg, svm.latest_blockhash());
    svm.send_transaction(tx)
        .map(|m| m.compute_units_consumed)
        .map_err(|e| format!("{:?}\n{}", e.err, e.meta.logs.join("\n")))
}

fn read<T: AccountDeserialize>(svm: &LiteSVM, k: &Pubkey) -> T {
    let acc = svm.get_account(k).expect("account missing");
    T::try_deserialize(&mut acc.data.as_slice()).unwrap()
}
```

## 2. Attack test templates

### 2.1 Missing signer / relationship check (SOL-01, SOL-03)

```rust
#[test]
fn poc_attacker_withdraws_victim_vault() {
    let (mut svm, attacker) = setup();
    let victim = Keypair::new();
    svm.airdrop(&victim.pubkey(), 10_000_000_000).unwrap();
    // ...set up state with a normal init + deposit 1_000 signed by victim, get the vault address
    let (vault, _) = Pubkey::find_program_address(&[b"vault", victim.pubkey().as_ref()], &my_program::ID);

    // Attack: authority is victim but not signing; receiver is the attacker
    let ix = Instruction {
        program_id: my_program::ID,
        accounts: vec![
            AccountMeta::new(vault, false),
            AccountMeta::new_readonly(victim.pubkey(), false),   // not a signer
            AccountMeta::new(attacker.pubkey(), false),
            AccountMeta::new_readonly(anchor_lang::system_program::ID, false),
        ],
        data: my_program::instruction::Withdraw { amount: 1_000 }.data(),
    };
    let before = svm.get_balance(&attacker.pubkey()).unwrap();
    let res = send(&mut svm, &[ix], &[&attacker]);

    // When the bug exists: succeeds and attacker balance increases. After the fix, change to assert!(res.is_err()) and keep as a regression test
    assert!(res.is_ok(), "{res:?}");
    assert!(svm.get_balance(&attacker.pubkey()).unwrap() > before);
}
```

### 2.2 Forged accounts: owner / type cosplay / fake token account (SOL-02, SOL-04, SOL-33)

```rust
#[test]
fn poc_forged_config_is_accepted() {
    let (mut svm, attacker) = setup();
    let fake = Pubkey::new_unique();

    // Variant A: same data layout as Config, but owner is the attacker's program (tests the owner check)
    // Variant B: owner = my_program::ID, but the data is another account type (tests the discriminator)
    let forged = my_program::state::Config { admin: attacker.pubkey(), fee_bps: 10_000, ..Default::default() };
    let mut data = Vec::new();
    forged.try_serialize(&mut data).unwrap();          // writes Config's discriminator + Borsh data
    svm.set_account(fake, Account {
        lamports: 1_000_000_000,
        data,
        owner: Pubkey::new_unique(),                     // Variant A: not this program
        executable: false,
        rent_epoch: 0,
    }).unwrap();

    // ...pass fake as config to a sensitive instruction; assert it is accepted and has a funds impact
}
```

Forging an SPL token account (no mint authority needed):

```rust
use anchor_lang::solana_program::program_pack::Pack;
let mut buf = vec![0u8; spl_token::state::Account::LEN];
spl_token::state::Account {
    mint: attacker_mint, owner: attacker.pubkey(), amount: 1_000_000,
    state: spl_token::state::AccountState::Initialized, ..Default::default()
}.pack_into_slice(&mut buf);
svm.set_account(fake_ata, Account { lamports: 2_039_280, data: buf, owner: spl_token::ID, executable: false, rent_epoch: 0 }).unwrap();
```

### 2.3 Arbitrary CPI / signer privilege propagation (SOL-23, SOL-24, SOL-26)

Write a minimal malicious program (separate crate, `cargo build-sbf`):

```rust
// evil/src/lib.rs -- does nothing and returns success, impersonating the token program
use solana_program::{account_info::AccountInfo, entrypoint, entrypoint::ProgramResult, pubkey::Pubkey};
entrypoint!(process);
fn process(_: &Pubkey, _accounts: &[AccountInfo], _data: &[u8]) -> ProgramResult {
    // Variant: if some account is a signer, invoke system_program::transfer here to send its SOL to the attacker (SOL-24)
    Ok(())
}
```

```rust
let evil = Pubkey::new_unique();
svm.add_program_from_file(evil, "../../target/deploy/evil.so").unwrap();
// Call deposit with evil in the token_program slot: assert protocol accounting increases but the vault balance is unchanged
```

### 2.4 Missing reload after CPI (SOL-25), Token-2022 transfer fee (SOL-36)

Assertion pattern: run one deposit, then compare "shares/balance recorded by the protocol" with "the vault's actual token balance".

```rust
let vault_acc = svm.get_account(&vault).unwrap();
let onchain = spl_token::state::Account::unpack(&vault_acc.data[..spl_token::state::Account::LEN]).unwrap().amount;
let pool: my_program::state::Pool = read(&svm, &pool_pda);
assert!(pool.total_deposits > onchain, "recorded more than actually received -> insolvent");
```

### 2.5 Instruction introspection (SOL-28, SOL-29)

Arrange multiple instructions in the same transaction in whatever order the attacker needs:

```rust
// The borrow checks "the next instruction is a repay"; the attacker replaces the repay with another program's instruction with the same discriminator, or places it later
let res = send(&mut svm, &[borrow_ix, fake_repay_ix_from_other_program, real_withdraw_ix], &[&attacker]);
```

Ed25519: use `solana_ed25519_program` (or `new_ed25519_instruction` in the SDK) to build a verification instruction for the **attacker's own** keypair, then manually rewrite `*_instruction_index` in the offsets struct to point at another instruction's data, and check whether the program still believes the victim signed.

### 2.6 Time, oracles, CU

```rust
use anchor_lang::solana_program::clock::Clock;
let mut clock: Clock = svm.get_sysvar();
clock.unix_timestamp += 7 * 24 * 3600;          // make the price stale / let the lock expire
svm.set_sysvar(&clock);
svm.warp_to_slot(clock.slot + 1_000);

let cu = send(&mut svm, &[ix_with_max_positions], &[&user]).unwrap();
assert!(cu < 1_400_000, "worst case exceeds the per-transaction CU limit -> cannot liquidate");
```

Forging a Pyth `PriceUpdateV2`: use `set_account` to write an account owned by the Pyth receiver program ID, serialize the data with the `pyth-solana-receiver-sdk` struct (including the Anchor discriminator), set `feed_id` to another asset and `publish_time` to an old time, to test SOL-41.

## 3. anchor test (TypeScript, mocha)

```ts
it("poc: non-owner can withdraw", async () => {
  const attacker = anchor.web3.Keypair.generate();   // Anchor 2.0 uses a Kit signer instead
  // ...airdrop + set up state
  await program.methods
    .withdraw(new BN(1_000))
    .accountsStrict({                                // do not use .accounts(), which auto-resolves PDAs
      vault: victimVault,
      authority: victim.publicKey,                   // not signing
      receiver: attacker.publicKey,
      systemProgram: anchor.web3.SystemProgram.programId,
    })
    .signers([attacker])
    .rpc();
  // assert the attacker's balance increased
});
```

Since 1.0 the TS package is `@anchor-lang/core` (formerly `@coral-xyz/anchor`); the 2.0 rc client is based on Solana Kit (`bigint` instead of `BN`, `Address` instead of `PublicKey`).

## 3a. Surfpool mainnet fork (economic PoCs)

Surfpool (`surfpool start`; install it as the official txtx/surfpool repository says, not with `cargo install surfpool`, whose crate name is squatted, per solana-dev-skill@c9da262) runs a local validator that lazily copies mainnet accounts. Use its `surfnet_*` RPC cheatcodes to set token balances and accounts (`surfnet_setTokenAccount`, `surfnet_setAccount`), move time (`surfnet_timeTravel`) and profile a transaction's compute (`surfnet_profileTransaction`). Deploy the audited program at its address, then run the attack against real pool and oracle state. Write down the slot you forked from; the result is evidence level "simulated".

## 4. Mollusk (precise single-instruction tests)

```rust
use mollusk_svm::{Mollusk, result::Check};
let mollusk = Mollusk::new(&my_program::ID, "../../target/deploy/my_program");
mollusk.process_and_validate_instruction(
    &ix,
    &[(vault, vault_account), (victim, victim_account), (attacker, attacker_account)],
    &[Check::err(anchor_lang::prelude::ProgramError::MissingRequiredSignature)],
);
```

Good for regression tests of "returns a specific error code when the check is missing".

## 5. solana-program-test (older projects)

```rust
let mut pt = solana_program_test::ProgramTest::new("my_program", my_program::ID, None);
pt.add_account(fake, fake_account);                  // forged account
let mut ctx = pt.start_with_context().await;
// ctx.banks_client.process_transaction(tx).await
```

## 6. Fuzzing and invariants (optional, strongly recommended before an audit)

- **Trident** (Ackee-Blockchain/trident, MIT): `cargo install trident-cli`; `trident init` generates a fuzz skeleton; compose instruction sequences in `#[flow]` and assert conservation of funds in invariant checks; `trident fuzz run <fuzz_test>`.
- Suggested invariants: vault token balance >= sum of user shares; the ratio of total shares to total assets never decreases from any single user's operation; closed accounts cannot be used again; only admin can change config fields; no instruction sequence leaves a program-owned account below the rent minimum.
- **Crucible** (Asymmetric Research; LibAFL with LiteSVM) does coverage-guided sBPF fuzzing; use it when installed. Procedure, properties and the donation pass: [method-invariant-fuzz.md](method-invariant-fuzz.md).
- Combining LiteSVM with `proptest` also works: randomly generate amounts and instruction order, and check invariants after each step.

## 7. Reporting requirements

Attach to P0/P1 reports: test file path + test name + run command (`cargo test --test poc poc_xxx -- --nocapture` or `anchor test`) + key output (balances before/after, logs). After the fix, change the same test to assert failure and commit it as a regression test.
