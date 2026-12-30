# Protocol type: Staking / Liquid staking / Reward distribution

> Back to [SKILL.md](../SKILL.md). Threat profile rewritten from pashov/skills@eacfc09b x-ray/references/threats.md (MIT, Liquid Staking section); incidents are from public reporting.

## Key invariants
- Reward conservation: `Σ claimed + Σ pending <= rewards injected`; never over-issued at any time.
- Before any balance change (stake/unstake/transfer/slash), settle `rewardPerToken` and the user's `rewards` first (W3-24).
- Liquid staking: `total derivative tokens × exchange rate <= underlying stake + yield − slashing`; slashing is reflected before anyone can exit at the old rate.
- The withdrawal queue is fair (FIFO or an explicit rule); no queue jumping and no blocking by dust requests.
- Changes to the reward rate do not affect already accrued amounts.
- When the protocol takes a cut of rewards, the inbound side (report/harvest) and outbound side (claim/redeem) use the same basis (gross or net) and the same fee-rate snapshot; changing the fee rate does not change the deduction on already accrued amounts; when actual rewards received exceed the reported value, `total − collected` does not underflow (W3-24; bench sui-2 NPO-5).

## Main attack patterns
1. **Transfers without checkpoint**: after staking receipts are transferred to a new address, both parties claim rewards twice (W3-24).
2. **Rewards swallowed by rounding**: with a large `totalStaked`, each update adds 0 reward but the timestamp still advances (W3-19).
3. **Flash staking to grab rewards**: deposit before the snapshot and withdraw after, or sandwich `notifyRewardAmount`.
4. **Exchange rate report manipulation / delayed slashing reports**: an oracle or operator reports rewards/slashing, which can be exploited by front-running or delaying.
5. **Withdrawal queue griefing**: masses of dust requests block large withdrawals (W3-38, W3-40).
6. **Mint permission out of control**: if the LST contract's minter/deployer key is stolen, unlimited minting follows (W3-46, W3-48).
7. **Integrators treating rebasing LSTs as plain ERC20** (W3-57).

## Real incidents (examples)
- **Popsicle Finance (2021)**: fee accounting was not updated on LP receipt transfers; the same fees were claimed repeatedly by multiple addresses.
- **Ankr aBNB (2022)**: deployer private key leaked; a malicious upgrade minted unlimited staking derivative tokens.
- **Level Finance (2023)**: referral reward claim logic allowed claiming the same epoch repeatedly.
- **stETH depeg (2022)**: many protocols priced stETH at 1:1 ETH; under market stress this created liquidation and bad-debt risk (W3-15).

## Audit first
1. Whether `updateReward` covers every balance-changing entry point (including transfer hooks). 2. Reward precision (`accRewardPerShare` scaling factor). 3. Who reports the exchange rate, how often, and how. 4. Withdrawal queue and delays. 5. Mint/upgrade permissions. 6. Whether protocol fee accrual and deduction use the same basis, and whether accrued amounts are settled before changing the fee rate; whether adding a reward token or changing an emission rate accrues first, and whether emissions are capped by the funded balance (W3-24).
7. **Source of pricing inputs**: list every read of "exchange rate / total staked / value per share / rewards" and mark each as either a **live on-chain query** of the underlying (validators, delegations, staking module) or a protocol-internal **accumulator** (`staked_amounts`, `pool.amount`, locally recorded delegation amounts). Accumulators change only on the protocol's own deposits/withdrawals and cannot see slashing, penalties, or direct deductions in the underlying; when used for pricing/minting/redemption the exchange rate is overstated, early exiters leave at the old rate and the loss falls on later exiters; when an accumulator is used as the amount in a message to the staking module (undelegate/redelegate) it may exceed the actual balance and fail. Redemption amounts fixed at request time and not recomputed from live values at claim time likewise push slashing onto later exiters. A README stating "slashing is handled / slashing risk covered" is only a needs-verification assumption: you must find the line of code that reads the live delegation amount or deducts slashing; if you cannot, it is a candidate issue (bench aptos-2 M-02, M-06, M-07).
