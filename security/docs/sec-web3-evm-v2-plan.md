# sec-web3-evm v2 优化方案

分支：`feat/sec-evm-v2`（基于 main @ a1dc46d）· 日期：2026-11-10

## 0. 已确认的目标（Q1–Q13）

| # | 决策 |
|---|---|
| Q1 | 目标：召回率 + 降误报 + 可交付质量；0day 只在方法层适度支持（不变量、守卫一致性、fuzz、Halmos），不单独设指标 |
| Q2 | 覆盖范围额外纳入：账户抽象 4337/7579、Vyper、内联汇编/Yul、新型 DeFi 协议页 |
| Q3 | Bench：4 个调参（evm-1..4）+ 4 个 holdout（evm-5..8，盲评） |
| Q4 | 冒烟层：learn-evm-attacks 的 2025 年案例（evm-s1..s6），只看根因 |
| Q5 | 工具：Foundry invariant fuzz、Aderyn、Halmos、anvil fork；缺工具时降级并声明 |
| Q6 | sec-web3-common 一起改，只写链无关的表述 |
| Q7 | 编排：保留现有视角，加 2–3 个方法镜头 agent，按协议类型启用 |
| Q8 | 管理员类 finding：没有放大器、信任模型也没限制该角色时，降为 P3 并进中心化附录 |
| Q9 | 条目对照合并：EVM + common 去重后约 180–220 条，拆到 `refs/items-*.md`，原编号不变 |
| Q10 | 引入 4 道闸门（执行路径/可达性/触发者/影响）；LEAD = needs-verification；不加置信度分数 |
| Q11 | 硬规则：P0/P1 要有可运行 PoC；修复附 diff 并由 sec-fix 验证；不变量/fuzz 结果写进报告 |
| Q12 | 单次审计成本不超过 baseline 的 1.5 倍（赛事靶子均值 $15 → 上限约 $22.5） |
| Q13 | 主指标用 holdout 的 C+H+M 召回（holdout 只有 1 个 High），C+H 只作参考 |

## 1. 现状诊断

**内容**
- EVM 包 51 条，写在一个 527 行的 SKILL.md 里，没有自己的审计视角。
- 完全缺失：Uniswap v4 hooks、EIP-1153、ERC-4337/7579/6492、Vyper、内联汇编/Yul、CREATE3 抢注、ERC-7540。
- 只覆盖一部分：Permit2、EIP-7702、治理、LayerZero/CCIP 的 EVM 细节。

**方法**
- 工具只接了 Slither 和 forge。
- 没有不变量 fuzz、符号执行、fork 方法页。

**测量**
- 原来只有 evm-1/2，而且已经有条目引用它们（EVM-02/20/47、W3-21/24/33/61）。

**Baseline 结果（P1 已测，`277c07b`）**
- holdout C+H+M 12/15，冒烟命中 5/6。
- 主要问题是严重度定低：
  - 项目自己声明 owner 不可信，owner 盗取资金的 finding 仍被当成中心化风险，降到了 P3（evm-4）。
  - 冒烟层的真实攻击大多只定到 P1/P2。
- 漏掉的问题集中在两类：
  - owner 传入的 id 没有校验是否属于协议；
  - 外部协议调用路径的前置条件随状态变化。
- 安全拦截在已知攻击代码上很频繁：冒烟 5 个里有 4 个被拦。

## 2. 上游来源与许可

| 来源 | 许可 | 用法 |
|---|---|---|
| pashov/skills@749903d attack-vectors（266 条） | MIT | 改写后收录，Source 行注明向量编号 |
| coinspect/learn-evm-attacks | MIT | 案例作为模式出处；6 个冒烟案例不作出处 |
| Cyfrin audit-checklist（Solodit） | 见覆盖矩阵 | 对照，不拷贝原文 |
| OWASP SCSVS / SC Top 10 2025 / SCWE | 见覆盖矩阵 | 对照，不拷贝原文 |
| shanzson/Smart-Contract-Auditor-Tools-and-Techniques | 无许可证 | 只链接 |
| quillai-network/quillshield_skills | MIT | 方法借鉴（守卫频率、co-modification），P3 写进方法页 |

## 3. 内容改动（P2）

**结构与条目**
- **结构**：两个 SKILL.md 改为索引。EVM 条目拆到 5 个旧文件，再加新组文件；common 拆到 6 个文件。
- **EVM 新组**：
  - N. Uniswap v4 hooks / flash accounting
  - O. EIP-1153
  - P. EIP-7702
  - Q. 账户抽象
  - R. Permit2
  - S. 跨链 EVM 细节
  - T. 汇编/Yul
  - U. Vyper
  - V. 部署与地址
  - W. 代理补充
  - X. Token/NFT 补充
  - Y. AMM 细节
- **common**：
  - 新增治理条目，补清算和奖励累加器条目，并新增协议页；
  - 中心化条目（W3-46）先读信任模型，再看有没有放大器。

**严重度与信任模型**
- **severity.md**：
  - 管理员规则改成三档：默认 P3 进中心化附录；有无权限放大器时按放大后的路径定级；声明的信任模型限制了该角色时，按损失定级，CVSS 的 PR 取 L。
  - 威胁模型新增“声明的信任模型”一行。

**来源与验证**
- **sources.yaml**：加入 pashov@749903d 和 learn-evm-attacks；修正 ECC/mukul975 的 `maps_to`。
- **覆盖矩阵**：见 [sec-web3-evm-coverage.md](sec-web3-evm-coverage.md)。

**P2 结果**
- EVM 包 51 → 120 条（EVM-52..120），common 包 69 → 94 条（W3-70..94），合计 214 条。
- 已有条目新增 26 处“补充检查”。
- 新增 8 个协议页：restaking/LRT、perps、intents/orderbook、auctions、options、prediction markets、smart accounts、ZK/privacy。
- 覆盖矩阵：pashov 266 条中 257 条已覆盖，9 条不适用；Cyfrin/SCSVS/OWASP/learn-evm-attacks 的 66 条缺口逐条记录了处理方式。

## 4. 方法改动（P3）

**sec-web3-evm/refs 新增方法页**
- method-guard-consistency
- method-asymmetry
- method-precision-boundary
- method-invariant-fuzz
- method-halmos
- method-fork

**sec-audit**
- web3 视角加镜头 agent；
- Step 4 加 4 道闸门；
- critic-wildcard 加 web3 列表。

**交付与工具**
- 报告加不变量/fuzz 附录和中心化附录。
- sec-fix 修复后重跑 PoC，必须失败。
- tools.yaml 加 aderyn、halmos、medusa（可选）和 anvil。

**已提前完成（`f3b728b`）**
- 被安全系统拦截后不停下问人；
- 追踪到的 P0/P1 候选先写成 needs-verification；
- PoC 只做本地验证（已在 `fd76964` 撤回，准备申请网络安全验证计划的防御访问）；
- runner 自动重试一次。

## 5. 验证（P4）

- 重跑 evm-3..8 和冒烟层，holdout 盲评。
- 通过标准：
  - holdout C+H+M 高于 12/15；
  - 严格 P0/P1 误报不增加；
  - 冒烟命中不下降；
  - 赛事靶子单次成本 ≤ $22.5。
- common 的改动用 build 加人工 diff 确认表述链无关，因为 Solana/Move 等包没有 bench。

**P4 结果**（见 `bench/results/compare-evm-v2/README.md`）
- holdout C+H+M 12/15，与 baseline 持平：主目标**未达到**。
- holdout 严格误报 1 → 0；冷烟 5/6 持平，且被拦截时也都写出了 findings；成本平均 1.22 倍。
- evm-4 的 owner 类问题仍是 P3：写明“owner 不能动资金”的比赛 README 不在被审代码树里。

## 6. 风险

- **冒烟层被污染**：冒烟案例对应的漏洞类别（v4 hook、1153 等）会从其他来源写成条目，所以冒烟分数部分反映的是条目覆盖面，不全是检测能力。
- **成本**：靠按需启用镜头 agent、只验证候选来控制。
- **安全拦截**：只修流程，不做任何规避。
