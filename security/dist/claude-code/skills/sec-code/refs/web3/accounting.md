# Card web3/accounting: shares, balances, fees and rewards that add up

**Use when** writing deposit, withdraw, redeem, mint, burn, stake, unstake, borrow, repay, claim, fee or interest accrual, reward distribution, or any code that converts between assets and shares or between tokens of different decimals.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Round in favour of the protocol, every time.** Shares minted on deposit round down; assets paid on redeem round down; shares burned for a given withdrawal round up; assets required for a given mint round up; debt and fees round up. Write the rounding direction into every conversion call rather than relying on default division. (W3-18)
2. **Multiply before dividing, with full-precision helpers.** Use a `mulDiv`-style helper for `a * b / c`; divide only in the last step; downcast through checked casts. (W3-17, W3-21)
3. **Defend the empty vault.** Use virtual shares and assets (an offset) or mint dead shares on the first deposit; reject a deposit or mint that produces zero shares; do not distribute rewards when nothing is staked. (W3-22, W3-19)
4. **Track assets in internal state, not the contract's raw balance.** `totalAssets` (and per-user balances) change only in deposit, withdraw, harvest and fee paths; tokens sent directly to the contract are surplus handled by an explicit, guarded sweep. (W3-23)
5. **Price against the state before the caller's funds arrive.** Snapshot assets and supply, compute shares, then move funds; or subtract the incoming amount from the post-transfer total. (W3-115)
6. **Charge fees on the right base, and account on the net.** Compute the fee on what was actually delivered; price shares, pool size and caps on the net amount after fees; keep fees in their own bucket. (W3-62, W3-63)
7. **Coupled state moves together.** Before any balance change (deposit, withdraw, transfer, liquidation, mint, burn) checkpoint rewards and interest for every account involved; settle accruals before a rate change. (W3-24)
8. **Caps include what is pending.** A supply, deposit or exposure cap counts pending mints, accrued fee shares and queued amounts, and is checked on every path that increases the measured quantity. (W3-61, W3-86)
9. **Accumulate, do not overwrite; consume what you check.** Balances, allowances and quotas are increased with `+=` and decreased by the amount consumed in the same function that checks them; a per-call limit is enforced on cumulative state. (W3-96, W3-111)
10. **Same account on both sides is handled explicitly.** Transfers with `from == to`, a filler equal to the user, or `tokenIn == tokenOut` are rejected, or the debit is stored before the credit is loaded. The protocol's own address and treasury are rejected as a user or recipient argument. (W3-26, W3-95, W3-97)
11. **Zero and dust have a defined result.** Zero-amount calls revert or are no-ops; a minimum position size stops dust from blocking others; nothing rounds to a free action. (W3-19, W3-40)
12. **Normalize decimals once.** Read each token's decimals at listing time and convert every amount to one internal precision before comparing or adding; never hard-code `1e18` for a token. (W3-20, W3-69)
13. **Reward streams keep precision and stay solvent.** The per-share accumulator is scaled so the smallest reward per update survives integer division: `rewardRate * elapsed * SCALE / totalStaked` must stay non-zero for a reward token with 6 decimals over the largest realistic stake, so use the project's precision constant if it has one, and 1e27 (RAY) or more rather than 1e18 when reward and stake decimals differ. Size the rate from the reward tokens that actually arrived; when topping up mid-period, roll in the unstreamed remainder (`(periodFinish - now) * rate`); cap accrual at `periodFinish`. (W3-17, W3-24, W3-69)
14. **Rewards streamed while nothing is staked are not lost.** While `totalStaked == 0` the accumulator cannot grow, so the tokens for that time would sit in the contract owed to nobody. Either do not advance the stream clock while nothing is staked, or track the undistributed amount and let it be re-streamed or recovered by governance; a recovery function still excludes staked principal and rewards that are owed or still to stream. (W3-19, W3-23)

## Template
```text
to_shares(assets, rounding) = mul_div(assets, total_shares + VIRTUAL_SHARES, total_assets + VIRTUAL_ASSETS, rounding)
to_assets(shares, rounding) = mul_div(shares, total_assets + VIRTUAL_ASSETS, total_shares + VIRTUAL_SHARES, rounding)

deposit(assets):
  require(assets >= MIN_DEPOSIT)                               # 11
  fee    = mul_div(assets, FEE_BPS, BPS, UP)                   # 1, 6
  shares = to_shares(assets - fee, DOWN)                       # 1, 5, 6  priced before the transfer
  require(shares > 0)                                          # 3
  require(total_assets + pending + (assets - fee) <= CAP)      # 8
  checkpoint_rewards(caller)                                   # 7
  received = measured_transfer_in(caller, assets)              # see external-calls
  require(received == assets)  (or recompute on received)
  total_assets += assets - fee; fees += fee; total_shares += shares; shares_of[caller] += shares   # 4, 9

redeem(shares):     assets = to_assets(shares, DOWN); require(assets > 0); burn; total_assets -= assets; pay
withdraw(assets):   shares = to_shares(assets, UP);   require(shares <= shares_of[caller]); burn; pay
borrow(assets):     debt_shares = to_debt_shares(assets, UP)                                       # 1
transfer(from, to): require(from != to); checkpoint(from); checkpoint(to); debit from; credit to # 7, 10
sweep_surplus():    requires ADMIN; amount = balance - total_assets - fees                         # 4
```

## Wrong vs right
```solidity
// Wrong: priced after the transfer, against balanceOf, default (down) rounding everywhere, no empty-vault defence
token.transferFrom(msg.sender, address(this), assets);
uint256 shares = totalSupply == 0 ? assets : assets * totalSupply / token.balanceOf(address(this));
uint256 owed  = shares * totalAssets / totalSupply;                 // used for withdraw(assets): rounds for the user

// Right: snapshot, explicit rounding, virtual offset, internal accounting
uint256 shares = assets.mulDiv(totalShares + 1e6, totalAssets + 1, Math.Rounding.Floor);
if (shares == 0) revert ZeroShares();
token.safeTransferFrom(msg.sender, address(this), assets);
totalAssets += assets; totalShares += shares;
// withdraw(assets): sharesBurned = assets.mulDiv(totalShares + 1e6, totalAssets + 1, Math.Rounding.Ceil);
```

## Negative tests to write
- First-depositor attack: attacker deposits the minimum, donates a large amount directly, victim deposits → victim gets non-zero shares and redeems ≈ their deposit minus fees.
- Fuzz round trip: deposit then redeem (and mint then withdraw) never returns more than was put in.
- Deposit or mint that yields zero shares, zero-amount calls, and dust below the minimum → revert.
- Transfer to self, and an operation with the same account on both sides → revert or leaves balances unchanged.
- A deposit that would cross the cap once pending amounts are counted → reverts, on every entry path that increases the total.
- Two accounts with different stake times claim rewards; a transfer between them in the middle → each gets exactly their accrual.
- Invariant: token balance ≥ internal total assets + fees, under random deposit, redeem and donation sequences.
- A token with 6 decimals and one with 18 → values compare correctly after normalization.
- Reward token with 6 decimals, a very large 18-decimal stake, and an update every block (someone pokes it) → the stakers' total earned over the period matches the amount streamed within rounding dust, not zero.
- A stream starts, nobody stakes for part of the period, then someone stakes → the reward for the empty part is re-streamed or recoverable by governance, never stuck; recovery cannot touch principal or owed rewards.
- A top-up in the middle of a period, and fee-on-transfer reward tokens → the contract's reward balance always covers everything earned plus everything still to stream.

Chain specifics (OpenZeppelin `ERC4626` with `_decimalsOffset`, `Math.mulDiv` with `Rounding`, `SafeCast`): [evm/fw-solidity.md](../evm/fw-solidity.md), section "accounting".
