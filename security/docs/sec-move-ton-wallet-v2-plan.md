# sec-web3-move / sec-web3-ton / sec-wallet-dapp v2 优化方案

分支：`feat/sec-move-ton-wallet-v2`（基于 main @ 3b94066）· 日期：2026-11-16

## 0. 已确认的决策（Q1–Q9）

| # | 决策 |
|---|---|
| Q1 | 一个分支：方案、baseline 和 P4 共用一套；P2/P3 按 Move → TON → wallet 各一个 commit；最后开一个 PR |
| Q2 | 目标：补齐条目并修正过时内容、建立可靠的衡量、方法和工具；严重度校准不单独设目标 |
| Q3 | Bench：<br>• Move holdout：DeepBook Margin、Matrixdock XAGm+XAUm（合成一个）<br>• TON holdout：swap.coffee、KTON<br>• wallet holdout：Adena、Safe 移动版；wallet 调参：Rabby 扩展、cait-sith<br>• Move/TON 的调参沿用现有 6 个靶子 |
| Q4 | wallet 新增四块：钱包客户端本身、密码学与密钥库、非 EVM 签名、新交互标准与 agent 钱包 |
| Q5 | TON 以 Tolk 和 FunC 为主；Tact 条目保留，标注已弃用 |
| Q6 | Move 以 Sui 和 Aptos 为主，Initia 的差异节保留 |
| Q7 | 三个包都拆成 SKILL.md 索引 + `refs/items-*.md`，原编号不变；链无关的原理写进 common（W3-111 起） |
| Q8 | 方法与工具：<br>• 每个包一个方法镜头<br>• 链上工具：Sui Prover / Aptos Move Prover、Acton linter、TSA<br>• 钱包 semgrep 规则和锁文件完整性检查<br>• 不变量测试：move test 随机输入、Blueprint sandbox 属性测试 |
| Q9 | 成本不超过 baseline 的 1.5 倍，三个包分开评判：holdout 的 C+H+M 不低于 baseline、严格误报不增加；每个 holdout 跑 2 次取平均 |

## 1. 现状诊断

| 包 | 条目 | 新类别 | 过时内容 | bench |
|---|---|---|---|---|
| Move | 52 条，单文件 | 13 类（研究 N1–N13） | 12 处 | 4 个调参靶子，2 个已泄漏；没有 holdout |
| TON | 43 条，单文件 | 11 类 | 约 15 处（TVM v9–v15，Tact 弃用，Jetton 2.0） | 2 个调参靶子，都已泄漏；没有 holdout |
| wallet-dapp | 55 条，单文件，另有 2 个参考页 | 20 类 | 12 处；incidents 页凭记忆写成，没有出处 | 没有 bench |

研究笔记：会话 scratchpad 中的 `mtw/research-{move,ton,wallet}.md`。

## 2. holdout 隔离

- 调研时已经看到 Rabby、EVAA、Hipo 的部分 finding 标题，以及 swap.coffee、TONCO 的修复片段。
- 因此 Rabby 只当调参靶子，EVAA、Hipo、TONCO 不用。
- swap.coffee 的修复片段只出现在调研 agent 的记录里，没有写进研究文件。它仍做 holdout，但写条目时不读 TON 研究文件里关于 swap.coffee 的部分，评分 agent 也不读调研记录。
- holdout 靶子由子 agent 搭建和盲评，我不读答案。写条目时不引用 holdout 项目。

## 3. 阶段

- **P1 衡量**：
  - 子 agent 搭 8 个新靶子（6 个 holdout，2 个 wallet 调参）并写答案。
  - 用当前 main 跑 baseline：14 个靶子（8 个新靶子加 6 个现有 Move/TON 靶子），holdout 每个跑 2 次。
- **P2 内容**：
  - Move → TON → wallet 依次进行：拆 refs，补新条目，修正过时内容，补充检查，加协议页。
  - common 新增 W3-111 起的条目（W3-111..110 已被 Solana 分支占用），写链无关的原理。
- **P3 方法**：
  - 三个方法镜头和工具方法页。
  - 钱包 semgrep 规则。
  - 接入 sec-audit。
- **P4 验证**：
  - 用新规则重跑全部靶子，holdout 跑 2 次并盲评。
  - 写 compare 文档，然后 `/code-review`、开 PR、走 Copilot review 循环。

## 4. 执行约定

- bench 用 `BENCH_CLAUDE_CONFIG_DIR=~/.claude-team`，每批最多 2 个靶子，批次之间先问，额度剩约 10% 时停止。
- 每个阶段一个 commit，阶段之间停下来等 review。
- 新来源先做 SkillSpector 扫描。没有许可证或 CC-BY-SA 的来源只引用链接。

## 5. 风险

- **holdout 少**：每个包只有 2 个 holdout，跑 2 次只能部分抵消噪声。
- **wallet 靶子差异大**：TS 前端、移动端和 Rust 密码库差别很大，评分标准要按靶子类型说明。
- **工具链**：Sui、Aptos、TON 的工具链版本要和靶子匹配，靶子用 `env:` 指定。
- **成本**：holdout 跑两次后，baseline 和 P4 合计约 $500，要分很多批跑。

## 6. P4 结果（2026-11-18）

详见 `bench/results/compare-move-ton-wallet-v2/README.md`。holdout 每个跑 2 次取平均：

| 包 | holdout C+H+M（baseline → v2） | 严格误报 | 成本 |
|---|---|---|---|
| Move | 4.75/7 → 5.25/7 | 0 | 1.12× |
| TON | 3.75/7 → 4/7 | 0 | 1.16× |
| wallet | 11/15 → 11.25/15 | 0 | 1.19× |

- **结论**：
  - 盲测召回没有可测出的提升：C+H+M 合计从 19.5 升到 20.5（满分 29），比同一靶子两次运行之间的差距还小。
  - 定级准确率从 55% 降到 41%，偏高和偏低都变多了。
  - 成本上升 12%–21%。
  - Q9 的召回、误报、成本三项门槛在规则上都满足。
- **原因与处理**：
  - 定级变差的主要原因：P2/P3 加的下限规则没有写不适用的情形，其中一条还和中心化规则矛盾。
  - 运行后已修改（未测量）：
    - 规则的适用顺序；
    - 下限规则的排除条件；
    - Step 4 对"高于条目默认级别"的复核；
    - 新条目默认级别。
  - 定级准确度已写进 bench 评分标准。
- **遗留项**：
  - wallet-4 有四条定级偏低。用 holdout 诊断会污染盲测，留待新的移动端调参靶子。
  - ton-4 有两条 Medium 一直没找到。

## 7. 提升召回（2026-11-18）

- **漏报盲分类**（holdout，只看计数，v2 共 20 例）：

  | 类别 | 数量 |
  |---|---|
  | 完全没出现 | 4 |
  | 出现过但被排除 | 6 |
  | 被合并或只留在表格里 | 2 |
  | 根因不全 | 8 |

  - 被排除的理由，绝大多数是"以为已有保护"。
  - 两次运行合并后，召回为 23/29。
- **已改**（未测量）：
  - "已有保护"类排除必须证明保护在这条攻击路径上；
  - 新增排除复核子 agent；
  - 要求根因完整；
  - Step 3b 加 Medium 专项扫描；
  - 新增 `--thorough` 双路合并模式（默认关闭）。
- **下一轮**：每包 holdout 增加到 4 个。
