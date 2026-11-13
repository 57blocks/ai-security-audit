# sec-web3-solana v2 优化方案

分支 `feat/solana-pack-v2`，只做本地提交，review 后再决定 push/PR。

## 0. 已确认的目标（Q1–Q6）

| # | 决策 |
|---|---|
| Q1 | 主目标：陌生项目召回率（holdout C+H+M）；先量基线再改规则 |
| Q2 | 链下只补和程序直接相关的：事件/日志作为证明、keeper 信任链下输入、代付费 relayer；支付后端（Solana Pay 等）交给 sec-web |
| Q3 | 新增 Solana 协议页：发射台/联合曲线、LST/质押池、Token-2022 接入策略、多签/托管执行器、cNFT/压缩 |
| Q4 | Bench：solana-1/2 保留做回归，新增 3 个调参 + 4 个 holdout（盲评） |
| Q5 | 方法：Solana 视角 + 必出附表 + 按类型选 PoC 环境；Trident / Surfpool 可选，缺工具记 skipped |
| Q6 | 新的平台事实和事件一律对照一手来源（SIMD、Agave/Anchor release notes、SPL 文档、事件复盘）；查不到的不写具体数字 |

默认（未单独确认）：单次成本 ≤ 基线 1.5 倍；严格 P0/P1 误报不增加。

## 1. 现状诊断

- 50 条（SOL-01..50），单文件 SKILL.md + `refs/anchor-constraints.md`、`refs/poc-guide.md`。
- Bench 只有 solana-1（Pump Science）、solana-2（WOOFi），都 2/2，都是调参时见过的，泛化没量过。
- 经典 sealevel 账户校验类已覆盖完整；SlowMist 最佳实践已全部吸收（pin `1efbc2e9`）。
- 缺口：Token-2022 边角、Pinocchio/`unsafe`/zero-copy、运行时资源（栈、堆、写锁、交易 v1）、管理交易时效（耐久 nonce 预签）、日志/事件当证明、Solana 原生资产（stake 账户、cNFT）、一批经济生命周期问题。
- 待核实的自身错误：SOL-38 的 CpiGuard 方向；SOL-45/46 的交易大小（交易 v1）；`anchor-constraints.md` 的 Anchor 1.2 变化（LazyAccount、全零 discriminator 从哪个版本拒绝）。
- 引用的真实事件只有约 7 个。

## 2. 上游来源

| 来源 | 许可 | 用法 |
|---|---|---|
| solana-foundation/solana-dev-skill@c9da262 | MIT | 主要事实来源（Token-2022、Pinocchio、交易 v1、测试工具） |
| sanbir/solana-auditor-skills@e501915 | MIT | 条目思路、四道评判关卡 |
| beriktassuly/solana-audit-skill@a7f89b2 | MIT | 条目思路、公开审计语料、事件清单 |
| solanabr/auditor-skill@8ecccb4 | MIT（部分内容由 CC-BY-SA 材料改写） | 只借思路，不复制原文 |
| gabrielkoerich/skills@20aa4bb | 无许可证 | 只链接，不用原文 |
| slowmist@1efbc2e9 | Apache-2.0 | 已收录，不变 |

不采用：间接重入（运行时拒绝）、realloc 10MB 上限（每条指令增长上限是 10KiB）、`force_defund` 旧关闭写法、已弃用的 bankrun、针对单一项目过拟合的条目。

## 3. 内容改动（P2）

结构：拆成索引 + `refs/items-*.md`；SOL-01..50 编号不变，新条目从 SOL-51 起，总数约 75–80；链无关原理写进 common（W3-98 起）。

新增 SOL（约 25 条）：
- 账户与运行时：临时 owner 伪装；`unsafe`/对齐/zero-copy 强转；Pinocchio lazy entrypoint 漏校验；`load_mut`/`load_init` 与跨 CPI 持有 `RefMut`；SBF 栈帧与堆耗尽；热点账户写锁争用 DoS；向保留/可执行/低于租金的收款方付 lamports 失败；lamports 精确等值被捐赠卡死。
- Token-2022：mint 关闭重建（扩展每次重查）；token 账户关闭附加条件（扣留手续费、机密待入账、MemoTransfer、粉尘）；metadata/group pointer 伪造；硬编码 165 字节；Token ACL 门控；机密转账依赖。
- 管理与运维：特权指令无时效（耐久 nonce 预签）；`cfg(feature)`/测试指令进部署包；升级迁移生命周期；stake 账户 Staker/Withdrawer 不对称。
- 时间与数学：slot/秒混用及依赖 slot 时长；价值计算用浮点。
- 链下边界：事件/日志当证明；keeper 基于未校验输入签名；代付费 relayer。
- 压缩与预言机：cNFT proof 对过期 root；签名报价源（Pyth Lazer 等）。

新增 W3（约 8 条）：成交前改条款（TOCTOU）；亏损不下调的刷新；CPI 后整余额转走；次级资产按 1:1 计主资产；敞口上限基数错误；粉尘重置冷却；暂停期间计息；父账户关闭留下孤儿。

扩充：SOL-24（禁止自调用、去掉多余 writable/signer）、SOL-33（非 canonical ATA）、SOL-36（`calculate_fee` 与 `calculate_inverse_fee` 不互逆）、SOL-41（签名报价源）、SOL-47（隐藏后门）、SOL-48（fork 版本漂移、索引器漏 v1 交易）。

更正：CpiGuard；交易 v1；Anchor 1.2；反驳"CPI 反正会失败可跳过校验"。

误报清单：hook/回调间接重入；ALT 操纵；单字节 discriminator；已开 `overflow-checks` 的裸运算符。

协议页 `refs/proto-*.md`（5 页）：发射台/联合曲线（毕业迁移）、LST/stake pool、Token-2022 接入策略矩阵、多签/执行器、cNFT/压缩。

## 4. 方法改动（P3）

- 视角：账户图（每条 `has_one` 链落到 seeds/地址/签名者）、特权传递（CPI 的 signer/writable、被调程序集合、CPI 后 reload）。
- 必出附表：指令 × 账户矩阵（signer、writable、owner、seeds、CPI 目标），每行变成 finding 或带理由的驳回。
- PoC 矩阵：Mollusk 单指令、LiteSVM 多步、Surfpool 主网分叉做经济类；证据分级 复现 > 模拟 > 模糊 > 尝试 > 文字；通用捐赠测试；Trident 可选；结果由不可信 CPI 决定时不做形式化验证。
- "不能接受的驳回理由"清单。

## 5. 测量（P1）与验证（P4）

P1
- 子 agent 选靶：3 调参 + 4 holdout，覆盖 Anchor / native / Pinocchio 与发射台、LST、借贷/永续、多签/执行器；每个靶子有冻结 commit 和公开的 H/M 答案。
- holdout 答案由子 agent 写，主 agent 不读；规则只参考调参组答案。
- 用当前 main 的知识包跑基线，记录成本和时长；holdout 只记数字。

P4
- 用新规则重跑 7 个新靶子 + solana-1/2，holdout 盲评。
- 通过标准：holdout C+H+M 召回高于基线；严格 P0/P1 误报不增加；成本 ≤ 1.5 倍。
- `npm run build` 校验链接；除中文 README 和 docs/ 方案外无中文。

## 6. 执行约定

- 只在本地提交，不 push、不开 PR。
- Bench 由用户在自己的终端运行；7 个靶子前后各一轮约 $200–350。

## 7. 风险

- 公开竞赛的答案可能已进模型训练数据，holdout 召回会偏高；优先选 2026 年的报告。
- Solana 老版本工具链（Anchor 0.29/0.30、Solana 1.17/1.18）构建困难；构建失败不阻塞纯阅读审计，但会影响 PoC。

## 8. 已核实的事实（2026-11-13，一手来源，P2 写条目时用）

| 项 | 结论 | 来源 |
|---|---|---|
| CpiGuard | **SOL-38 写反了**。CPI 中被拦：owner 签的 Transfer/Burn、任何 Approve、设新 CloseAccount authority、AccountOwner 变更（开启即拦，不限 CPI）、目的地不是 owner 的 CloseAccount、owner 的 WithdrawExcessLamports、UnwrapLamports、owner 签的机密转账；CPI 中开/关 guard 本身被拒。delegate 签的转账/销毁放行 | token-2022@58ac991 `program/src/processor.rs`、`extension/cpi_guard/processor.rs` |
| 交易 v1 | SIMD-0385，4096 B、64 账户、≤12 签名、≤64 指令、无 ALT、拒绝重复静态地址；ComputeBudget 指令仍耗 CU 但不生效，配置移到 `TransactionConfigMask`，未设字段取最小值（CU limit 0）；主网 slot 447,120,000（epoch 1035，约 2026-09-15）激活，最低 Agave 4.2.2。legacy/v0 仍是 1232 B | SIMD repo@ae7b00f `0385-transaction-v1.md`；链上 feature gate |
| slot 时长 | SIMD-0525 已激活，2026-10 起主网 200 ms slot（分 350/300/250/200 四步） | `0525-reduce-slot-times.md`；链上 gate |
| CPI 深度 | 仍是 4 层（栈高 5）；SIMD-0268（8 层）已接受但未在主网激活。A→B→A 拒绝，A→A 允许 | Agave v4.4.1 `invoke_context.rs`、`execution_budget.rs` |
| Anchor | 官方仓库 otter-sec/anchor；稳定版 1.2.2（2026-10），另有 2.0.0-rc.2。1.0：默认拒绝重复可变账户（Account、LazyAccount、InterfaceAccount、Migration、init_if_needed；**不含 AccountLoader**），移除旧 IDL 指令（部署前用 0.32.1 CLI 关闭旧 IDL 账户）。1.2.0：拒绝全零 discriminator、LazyAccount unload 重查 owner/discriminator、弃用 `cpi_guard_enable/disable`、zero-copy 数据过短返回错误而非 panic。`close` 自 0.26 起转 lamports + 分给 System + resize 0；0.30 删除 `CLOSED_ACCOUNT_DISCRIMINATOR`；1.2.2 拒绝关闭到自身 | anchor@c414468 `CHANGELOG.md`、1.0.0 release notes |
| Pinocchio | 0.12.0；`lazy_program_entrypoint!` 按需解析、不装 allocator/panic handler；`no_allocator!` 任何动态分配都 panic。"CPI 会失败所以跳过校验"不出自 pinocchio 官方，来自 solana-dev-skill | pinocchio@1d7a9ca |
| Token-2022 | `calculate_inverse_fee` 不是精确逆；关闭 token 账户需 amount 0、扣留手续费 0、机密余额全 0、满足 CpiGuard；MemoTransfer 要求紧邻的前一条兄弟指令是 Memo；mint 可在 supply 0 时由 MintCloseAuthority 关闭后重建，旧 token 账户保留旧扩展（从源码推断，非文档） | token-2022 `transfer_fee/mod.rs`、processor |
| 资源 | realloc 每条指令增长 10 KiB，账户上限 10 MiB；堆默认 32 KiB、最多 256 KiB；4 KiB 固定栈帧仅 SBPFv0（SIMD-0166 动态栈帧已激活） | Agave `execution_budget.rs`；SIMD-0166 |
| Pyth Lazer | Zellic 2025-01 Critical：Ed25519 指令的签名/公钥/payload 偏移校验错误，可伪造可信签名者的报价 | reports.zellic.io pyth-lazer |

事件（写进条目前再看一次来源）：
- Drift，2026-04-01，约 $280M：社工拿到两份耐久 nonce 预签的 Squads 2-of-5 审批（**零 timelock**），执行 UpdateAdmin 后清空市场。来源 BlockSec 分析，无官方完整复盘。
- Step Finance，2026-01-31，约 $27.3M：高管设备被入侵，stake authority 被转走。
- SwissBorg/Kiln，2025-09-08，约 $41M：Kiln 基础设施被入侵后改了 stake 账户 authority（staker 还是 withdrawer 各方说法不一）。
- Rain，2026-08-28，约 $1.1M：**不是版本漂移**，是 Ed25519 指令偏移未校验导致签名伪造（Verichains 分析）。
- Loopscale，2025-04-26，约 $5.8M：RateX PT 抵押品定价被操纵。
- DeFiTuna，2026-07-16，约 $0.58M：攻击者自建的薄池价格接近预言机，通过偏差检查后几乎零抵押借款（CertiK）。
- Audius：2025 年没有事件，只有 Zellic 2025-11 审计（secp256k1 偏移未校验 → 任意 SetAuthority）；已知 2022-07 的事件在以太坊。
- @solana/web3.js 1.95.6/1.95.7 投毒，2024-12-03，CVE-2024-54134。
- ZK ElGamal 证明程序两次 Fiat-Shamir 缺项（2025-04、2025-06），无实际利用；2025-06-19 起禁用。
