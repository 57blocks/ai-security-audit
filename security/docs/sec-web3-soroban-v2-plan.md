# sec-web3-soroban v2 优化方案

分支：`feat/sec-soroban-v2`（基于 main @ 1885933）· 日期：2026-11-11

## 0. 已确认的目标（Q1–Q11）

| # | 决策 |
|---|---|
| Q1 | 目标：提高召回、降低误报、可交付质量；不做 0day 方法层 |
| Q2 | 覆盖范围额外纳入：智能账户一组、Soroban 协议页、ZK 与密码宿主函数、经典资产层与 RWA |
| Q3 | Bench：soroban-1/2 保留，新增 3 个调参 + 3 个 holdout（盲评） |
| Q4 | 冒烟层只加 Comet 2026-08 事件（修复前代码，只看根因）；YieldBlox 只作 SOR-45 的例子 |
| Q5 | 工具：不变量 fuzz（proptest / cargo-fuzz + SorobanArbitrary）、链上快照 fork；缺工具时降级并声明 |
| Q6 | 约 80–90 条，拆到 `refs/items-*.md`；SOR-01..48 编号不变，新条目从 SOR-49 起；协议页放 `refs/proto-*.md` |
| Q7 | 链无关的原理写进 common（W3-95 起），实现细节写在 SOR，互相引用 |
| Q8 | 加 2 个方法镜头：授权树、存储生命周期与精度 |
| Q9 | 交付：报告记录源码 commit 和构建出的 WASM hash，给了合约 ID 时核对链上 hash |
| Q10 | 单次成本 ≤ baseline 的 1.5 倍；主指标是 holdout 的 C+H+M 召回 |
| Q11 | GHSA-jpg9 写进条目，OZ v0.7 不当 holdout |

## 1. 现状诊断

**内容**
- 48 条，全写在一个 582 行的 SKILL.md 里，没有方法页，也没有 Soroban 协议页。
- 缺失约 12 类：
  - `#[contractimpl]` 中固有函数与 trait 函数同名（GHSA-4chv）；
  - 宿主对直接调用方的隐式授权（GHSA-jpg9）；
  - `Fr` 没有归约就做比较（GHSA-x2hw）；
  - 同一个 key 读出两份再分别写回，后写覆盖前写；
  - 薄流动性 SDEX 资产被纳入抵押；
  - MuxedAddress 和 memo 被丢弃或没有绑定；
  - 使用有已知漏洞的 SDK 版本；
  - 循环以外的资源上限 DoS；
  - issuer 没有真正锁死；
  - ZK 验证器的各种陷阱；
  - 覆盖写替代累加，以及用完不扣减；
  - `extend_ttl_with_limits` 等小补充。
- 5 条已过时：
  - SOR-12：升级 API 已改为 `update_current_contract`（CAP-85）；
  - SOR-32：`try_` 结果的嵌套关系写错，且预算耗尽无法用 `try_` 捕获；
  - SOR-34：资源上限现在分三项计算；
  - SOR-40：master key 权重为 0 不等于锁死；
  - SOR-42：SEP-41 签名已变。
- 构建：SDK 28 起必须用 `stellar contract build`。

**方法**
- sec-audit 的 fuzz 步骤和 live 模式只接了 EVM。

**测量**
- 只有 soroban-1/2 两个靶子，SOR-45 已经引用了 soroban-1 的 M-05，没有 holdout。

## 2. 上游来源

| 来源 | 许可 | 用法 |
|---|---|---|
| stellar/stellar-dev-skill@fb63412 | Apache-2.0 | 更新 pin（原来是 313832e），按上游修正过时事实；加入 assets、zk-proofs 的内容 |
| mariaelisaaraya/stellar-security-guide@87e4b47 | MIT | 只补 2 点（覆盖写/不扣减、并行 Vec 长度）。它的 `initialize` 示例和“同步执行所以没有重入”的说法都是错的，不采用 |
| stella/stella security-audit、sickn33 soroban-contract-audit | Apache-2.0 / MIT | 不收录条目。stella 实际是 Web 审计 skill；sickn33 只是 finding 模板，其中“重入”“gas”两类反过来写进误报清单 |
| 公告：rs-soroban-sdk GHSA-4chv/x2hw/96xm、rs-soroban-env GHSA-pm4j、stellar-core GHSA-3p8h、OZ GHSA-jpg9 | 公开公告 | 写成条目或 SOR-47 的版本清单 |
| OZ stellar-contracts（accounts、RWA、vault） | MIT | 智能账户和 RWA 条目的实现参照 |
| coinfabrik/scout-audit@f99a798 | MIT | 已是最新，没有新的 detector |

## 3. 内容改动（P2）

逐条规划见 [sec-web3-soroban-checklist-plan.md](sec-web3-soroban-checklist-plan.md)。规划依据 4 轮补充研究：39 份审计报告、23 个仓库的 78 条修复、CAP 和 13 个 GHSA、约 95 个 detector 以及 944 条漏洞库记录。结果是 SOR 新增 40 条（SOR-49..88），13 条修正，W3-95..98，8 个协议页，约 45 处补充检查。下面是初版提纲，以规划文档为准。

**结构**
- SKILL.md 改成索引，保留攻击者模型、平台保证、误报清单、视角和自检；条目拆到 `refs/items-<组>.md`。

**过时事实**
- 修正 SOR-12、32、34、40、42、47，以及构建命令。

**新增 SOR 组**（每条按 检测 / 如何确认 / 误报 / 修复 / 来源 写）
- 宿主与宏：`contractimpl` 同名、隐式调用方授权、SDK 漏洞版本表、资源上限（足迹 400、读写各 200、内存、CPU）。
- 存储：同一个 key 读两份写回的 Map/storage 形态，`extend_ttl_with_limits`，并行 Vec 长度。
- 智能账户（扩充 SOR-06~08）：context rule 与 policy、session key 的范围和过期、passkey/secp256r1 的 challenge 与 origin、委托链和环、签名者与策略的变更授权、`CreateContractHostFn` 上下文。
- ZK 与密码：`Fr` 归约、公开输入语义、nullifier、曲线与验证器匹配、Poseidon 参数与域分离、UltraHonk 非 ZK 证明、可信设置。
- 经典资产与 RWA：issuer 锁定与签名门限残留权限、SAC admin 交接顺序、SEP-8、OZ RWA（合规模块、冻结、强制转账、身份）、MuxedAddress 与 memo。

**协议页**（`refs/proto-*.md`，只写 Soroban 实现细节，原理引用 common）
- 借贷（Blend 类）、AMM（Soroswap/Comet）、预言机消费（Reflector/SDEX 价源）、vault（DeFindex 类）、跨链端点。

**common**
- W3-95 起：同一个 key 读两份写回，后写覆盖前写；覆盖写替代累加/用完不扣减；薄流动性资产纳入抵押时的上限与熔断（若 W3-13/16 已覆盖则改为补充检查）。

**误报清单**
- 写明重入、gas、delegatecall、标准 `require_auth` 流程下的重放都不适用；`panic` 本身至多 P3。

**覆盖矩阵**
- `docs/sec-web3-soroban-coverage.md`。

## 4. 方法改动（P3）

**方法页**（`sec-web3-soroban/refs/`）
- **method-auth-tree**：入口函数 × Address 参数 × `require_auth` × 下游子调用 × 隐式调用方授权的矩阵，按同权限层比较守卫。
- **method-storage-lifecycle**：key × 存储类型 × 写入方 × 过期后果 × 同 key 别名，再加 i128 舍入和边界。
- **method-invariant-fuzz**：proptest 或 cargo-fuzz + SorobanArbitrary 的有状态 harness，结果标 SHOULD-HOLD 或 EXPLORATORY，违反时转成 `test_repro_*`。
- **method-snapshot-fork**：`stellar snapshot create` 加 `Env::from_ledger_snapshot_file`，作为 Soroban 的 live 模式，禁止向真实网络发交易。

**sec-audit**
- Soroban 加 2 个镜头 agent。
- Step 3b 的 fuzz 和 live-mode 加上 Soroban 的入口。

**交付**
- 报告记录源码 commit 和 WASM hash；给了合约 ID 时，用 `stellar contract fetch` 核对链上 hash。

**tools.yaml**
- web3-soroban 加 cargo-fuzz 和 proptest；stellar-cli 要求 ≥ 25.2。

## 5. 测量（P1）与验证（P4）

**P1**
- 子 agent 选靶：3 个调参，3 个 holdout。
  - holdout 优先 2026 年的：OZ v0.6、K2 子模块、DeFindex 等，不用 OZ v0.7。
  - 每个靶子都要有冻结的 commit 和公开的 H/M 答案。
- 冒烟层：soroban-s1 = Comet 修复前的代码，答案由子 agent 写。
- 用当前 main 跑 baseline，记录成本和时长。holdout 只记数字。

**P4**
- 用新规则重跑全部靶子，holdout 盲评。
- 通过标准：
  - holdout C+H+M 召回高于 baseline；
  - 严格 P0/P1 误报不增加；
  - Comet 能找到根因；
  - 成本 ≤ 1.5 倍。
- common 的改动用 build 加人工 diff 确认表述链无关。

## 6. 执行约定

- worktree 是 `.claude/worktrees/sec-soroban-v2`，每个阶段一个 commit，阶段之间停下来等 review。
- bench 用 `BENCH_CLAUDE_CONFIG_DIR=~/.claude-team`，每批最多 2 个靶子，批次之间先问，5 小时额度剩约 10% 时停止。
- holdout 和冒烟的答案我本人不读。条目里引用调参靶子时写 “bench soroban-N”；Comet 对应的条目只写通用表述。
- 不规避安全拦截。

## 7. 风险

- **靶子少**：K2 和 OZ 拆成子模块后风格相近，holdout 的统计意义有限。
- **数据污染**：公告和事件都是公开的，模型可能已经记住，分数只作参考。
- **工具链**：SDK 28+ 需要新版 stellar-cli，旧靶子要用它们自己固定的工具链构建。
- **成本**：2 个镜头约 +30%，加上 fuzz，靠按协议类型启用来守住 1.5 倍。

**P4 结果**（见 `bench/results/compare-soroban-v2/README.md`）
- holdout C+H 6/7 → 6.5/7，C+H+M 13/15 → 12.5/15：主目标**未达到**，变化在单次运行的波动范围内；严格误报 0 → 1（soroban-7，W3-24，信任模型判断错）。
- 调参 C+H+M 20.5/23 → 22.5/23：HAL-07、HAL-05、ADV-01 补上，定高的从 5 条降到 2 条。
- 冒烟 Comet 仍找到根因；成本 1.18 倍（soroban-3 单个 1.64 倍）。
- 跑完后按调参结果改了 SOR-41 标题和 severity.md 的“自我纠正”降级，未测量。
