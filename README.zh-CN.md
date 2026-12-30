<p align="center">
  <img src="assets/banner.svg" alt="57blocks Security" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> · <b>简体中文</b>
</p>

<p align="center">
  <a href="https://github.com/57blocks/ai-security-audit/actions/workflows/ci.yml"><img src="https://github.com/57blocks/ai-security-audit/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0"></a>
  <img src="https://img.shields.io/badge/version-0.2.4-0ea5e9" alt="version 0.2.4">
  <img src="https://img.shields.io/badge/Claude%20Code-supported-34d399" alt="Claude Code">
  <img src="https://img.shields.io/badge/Codex-verified%20(web)-34d399" alt="Codex verified (web)">
  <img src="https://img.shields.io/badge/Cursor-untested-lightgrey" alt="Cursor">
  <img src="https://img.shields.io/badge/severity-P0%E2%80%93P3-f59e0b" alt="P0–P3">
</p>

# 57blocks Security

这是一个面向 AI 编码助手的开源安全插件。AI 写代码时，它让安全基线始终生效；交付前，它对整个项目做审计，给出 P0–P3 分级的问题、修复方案和可以直接交给客户的报告。支持 Claude Code 和 Codex（Codex 不适合智能合约审计，见下方警告）；Cursor 的安装包已构建，但尚未测试。

> [!WARNING]
> **智能合约不要用 Codex 跑 `sec-audit`。** OpenAI 会把几乎所有合约审计当作“潜在网络安全风险”拦下：我们的测试中 15 个有 8 个在开始几分钟内就被拦截，一条 finding 都没写出来，其余的大多也有部分审查被拦。合约审计（EVM、Solana、Soroban、Move、TON）以及外部审计前的那次审计，请用 Claude Code。其他功能（`sec-init`、编码时规则、`sec-check`、`sec-fix`、`sec-harden`，以及 web、AI、移动端代码的 `sec-audit`）在 Codex 上可以正常使用。

## 安装

### Claude Code

安装：
```bash
claude plugin marketplace add 57blocks/ai-security-audit
claude plugin install security@57blocks
```
升级：
```bash
claude plugin marketplace update 57blocks
```

### Codex

安装：
```bash
git clone https://github.com/57blocks/ai-security-audit.git ~/ai-security-audit
codex plugin marketplace add ~/ai-security-audit
codex plugin add security@57blocks
```
升级（Codex 运行的是安装时的副本，只 `git pull` 不会生效）：
```bash
git -C ~/ai-security-audit pull
codex plugin add security@57blocks
```
在 Codex 上，智能合约的 `sec-audit` 请改用 Claude Code 运行（见上方警告）。

### Cursor

安装（按项目安装）：
```bash
git clone https://github.com/57blocks/ai-security-audit.git ~/ai-security-audit
sh ~/ai-security-audit/scripts/install-cursor.sh /path/to/your/project
```
升级：
```bash
git -C ~/ai-security-audit pull
sh ~/ai-security-audit/scripts/install-cursor.sh /path/to/your/project
```

### 第一次使用

在项目里的 AI 对话中输入（以 Claude Code 为例；Cursor 和 Codex 的写法见[使用](#使用)）：

```text
/security:sec-init     # 一次：启用常驻安全规则
/security:sec-audit    # 完整审计，输出 P0–P3 报告
```

编码时规则和 `sec-check` 不需要额外工具。`sec-audit` 会运行 gitleaks、osv-scanner、semgrep 等扫描器，需要安装哪些见[环境要求](#环境要求)。

## 效果示例

<p align="center"><img src="assets/demo-sec-check.gif" alt="在 Claude Code 中运行 sec-check：Solidity 改动里的重入漏洞和缺失的权限校验被评为 P0 和 P1，并给出攻击路径和修复" width="100%"></p>

在 Claude Code 中对一次未提交的 Solidity 改动运行 `/security:sec-check`（真实录制，思考过程已加速）：重入漏洞评为 **P0**，缺少权限校验的 setter 评为 **P1**，每条都附攻击路径和修复方案。

**示例报告。** 对已有公开专业审计报告的代码完整跑一次 `sec-audit`，再与官方结果逐条对照（[全部示例](examples/README.md)）：

| 示例 | 领域 | 官方审计 | 官方 Critical/High/Medium 找到 |
|---|---|---|---|
| [Pump Science](https://57blocks.github.io/ai-security-audit/solana-pump-science/report-client.html)（[对照](examples/solana-pump-science/README.md)） | Solana（Anchor） | [Code4rena 2025-01](https://code4rena.com/reports/2025-01-pump-science) | 5/5，另发现一个提交进仓库、官方报告未列出的私钥 |
| [LitmusChaos ChaosCenter](https://57blocks.github.io/ai-security-audit/web-litmuschaos/report.html)（[对照](examples/web-litmuschaos/README.md)） | Web（Go、Kubernetes 清单） | [7ASecurity 2024](https://7asecurity.com/reports/pentest-report-litmuschaos.pdf) | 7/7 |
| [Phi protocol](https://57blocks.github.io/ai-security-audit/evm-phi/report.html)（[对照](examples/evm-phi/README.md)） | EVM（Solidity） | [Code4rena 2024-08](https://code4rena.com/reports/2024-08-phi) | 14.5/15 |
| [Walrus Move 合约](https://57blocks.github.io/ai-security-audit/sui-walrus/report.html)（[对照](examples/sui-walrus/README.md)） | Sui Move | [OtterSec 2025-03](https://github.com/sui-foundation/security-audits/blob/main/docs/mysten_walrus_contracts_audit_final.pdf) | 8/9 |
| [Solana Record Service](https://57blocks.github.io/ai-security-audit/solana-record-service/report.html)（[对照](examples/solana-record-service/README.md)） | Solana（pinocchio、Token-2022） | [Zenith 2025-09](https://github.com/solana-foundation/solana-record-service/blob/master/audits/2025-zenith-solana-foundation-solana-record-service-audit.pdf) | 8.5/10 |

部分命中计 0.5。官方报告之外、在项目当前代码里仍存在的问题，正在与项目方协调披露，暂不公开。

**发版基准测试。** 在 27 个有公开专业审计报告、编写规则时未读过其答案、每个审计两次的盲测目标上，插件找到了 85% 的 Critical/High/Medium 问题（Critical/High 为 90%），同领域的扫描器单独使用只能找到 14%；每个领域的严格 P0/P1 误报最多 1 条。Solana（75%）和 TON（79%）是最弱的两个领域，严重度也经常差一级。[完整结果和测试方法](#基准测试)。

## 为什么需要它

现在大部分代码由 AI 编写，安全质量参差不齐。代价最大的问题（资金被盗、数据泄露、账号被接管）往往来自少数几类常见错误，只是交付前没人检查。这个插件在项目构建完成后加一道安全扫描，把“安全吗？”变成一份排好序的清单：哪些**必须**修（P0/P1），哪些可以排期（P2/P3）。

## 它做什么

| 阶段 | 做什么 | 调用的 skill（在 AI 对话中） |
|---|---|---|
| **编码时** | 简短的常驻规则，加上各领域的触发表：几行具体、容易漏掉的必做项（预言机熔断值、拉取式付款、handle 做 NFKC……）。Claude Code 和 Cursor 在打开对应文件时加载触发表，Codex 从 `AGENTS.md` 读取。改动命中某一行时，AI 最后对照这些行自检，P0/P1 当场修复 | 每个项目调用一次 `sec-init`；提交或发 PR 前调用 `sec-check` |
| **交付前** | 全项目审计：按领域运行扫描器，多个视角并行审查代码，对每个 P0/P1 做对抗复核（尽量写 PoC 测试），输出发现清单、内部版报告和客户版报告 | `sec-audit` |
| **修复** | 逐条修复，重跑相关测试和 PoC，更新报告状态；接受风险只能由具名的人签署 | `sec-fix SEC-001` |
| **加固** | 按项目生成代码之外的纵深防御清单（网络、容器、不可信代码沙箱、IAM、密钥、数据存储、日志、备份、监控、CI/CD）；Web3 项目还包括签名密钥、链下服务、Stellar、升级运维、链上监控、钱包、dApp 域名和外部审计准备。每条标注已满足 / 未满足 / 待确认，并附证据 | `sec-harden` |

## 支持的领域

| 领域 | 覆盖范围 | 知识包 |
|---|---|---|
| **Web** | 后端、前端、API；框架：Django / FastAPI / Flask、Express / NestJS / Fastify、Next.js / React、Spring、Java 存量框架（Struts2、Shiro、Fastjson）、ASP.NET Core、Rails、Laravel、Symfony / ThinkPHP / Yii / WordPress、Go | [sec-web](src/skills/sec-web/README.md) |
| **Web3 · 通用** | 跨链共性问题（权限、升级、预言机、精度、重入、签名重放、MEV）及协议页：DEX/AMM、借贷、金库/收益、质押、跨链桥、稳定币、治理、多签、空投/Launchpad、NFT | [sec-web3-common](src/skills/sec-web3-common/README.md) |
| **Web3 · EVM** | Ethereum 及 EVM 兼容链，Solidity | [sec-web3-evm](src/skills/sec-web3-evm/README.md) |
| **Web3 · Solana** | Anchor、原生程序、Pinocchio | [sec-web3-solana](src/skills/sec-web3-solana/README.md) |
| **Web3 · Stellar** | Soroban 智能合约 | [sec-web3-soroban](src/skills/sec-web3-soroban/README.md) |
| **Web3 · Move** | Sui、Aptos、Initia | [sec-web3-move](src/skills/sec-web3-move/README.md) |
| **Web3 · TON** | FunC、Tact、Tolk | [sec-web3-ton](src/skills/sec-web3-ton/README.md) |
| **钱包 / DApp** | 钱包、DApp 前端、relayer：私钥与助记词、签名展示（EIP-712）、授权钓鱼、RPC 与供应链 | [sec-wallet-dapp](src/skills/sec-wallet-dapp/README.md) |
| **AI** | LLM 应用、Agent、RAG、MCP server：提示注入、工具越权、输出处理、数据外泄 | [sec-ai-llm](src/skills/sec-ai-llm/README.md) |
| **Mobile** | Flutter、React Native / Expo、iOS（Swift）、Android（Kotlin），参照 OWASP MASVS | [sec-mobile](src/skills/sec-mobile/README.md) |

## 环境要求

**AI 编码助手：** Claude Code、Codex 或 Cursor。Claude Code 和 Codex 用子 agent 并行审计各个视角；Cursor 依次执行。

**Codex 上**所有命令都实际跑过，`sec-audit` 在各领域都做过基准测试（见[结果](bench/results/compare-codex/README.md)）。web、AI、移动端的审计成绩接近 Claude Code，但很多次运行会有 1~3 个审查子 agent 被 OpenAI 拦截，它们负责的代码就没有被审到（报告会在“局限”里写明）。智能合约审计大多直接被拦，见开头的警告。Cursor 尚未测试。

**在隔离环境里运行 `sec-audit`。** 审计会构建项目、安装依赖、运行它的测试和 PoC，被审计仓库里的代码会在本机执行。请在虚拟机、容器或单独的系统账户里运行，不要让它访问你自己的凭据、钱包和其他项目，审计不受信任的代码时尤其如此。

**`sec-audit` 用到的扫描工具。** 编码时规则和 `sec-check` 不需要任何工具。`sec-audit` 开始前会检查工具：
- **必需**工具缺失：停止审计，并给出安装命令。
- **建议**工具缺失：继续审计，改为人工核查，并在报告“局限”中注明。
- **条件**工具：只有项目满足条件时才需要。

下表为 macOS 安装命令；Linux 命令和具体检测方式见 [tools.yaml](src/skills/sec-core/tools.yaml)。所有安装命令都不会把下载的脚本直接交给 shell 执行：要么用包管理器，要么固定版本或 tag，要么下载固定版本的发布包并先核对 sha256 或构建证明。

| 领域 | 工具 | 级别 | 安装（macOS） |
|---|---|---|---|
| 全部 | gitleaks | 必需 | `brew install gitleaks` |
| 全部 | osv-scanner | 必需 | `brew install osv-scanner` |
| Web、钱包/DApp、AI、Mobile | semgrep | 必需 | `brew install semgrep` |
| EVM | slither | 必需 | `pipx install slither-analyzer` |
| EVM | forge（Foundry） | 必需 | `brew install foundry` |
| Soroban | cargo-scout-audit | 必需 | `cargo install cargo-scout-audit` |
| Soroban | stellar-cli | 必需 | `brew install stellar-cli` |
| Solana | cargo-clippy | 必需 | `rustup component add clippy` |
| Solana | cargo build-sbf（Agave） | 必需 | `brew install solana && cargo install cargo-build-sbf --version 4.5.0 --locked` |
| Solana | anchor（通过 avm） | 项目有 `Anchor.toml` 时 | `cargo install --git https://github.com/solana-foundation/anchor --tag v1.2.2 avm --locked --force && avm install latest && avm use latest` |
| Solana | radar（需要 Docker） | 建议 | `git clone https://github.com/auditware/radar.git "$HOME/.radar" && git -C "$HOME/.radar" checkout 3439053d8da6339606ec6aee604cf2e1855e43e0 && bash "$HOME/.radar/install-radar.sh"` |
| Move（Sui） | sui | 使用 Sui framework 时 | `brew install sui` |
| Move（Aptos） | aptos | 使用 AptosFramework 时 | `brew install aptos` |
| Move（Initia） | initiad | 建议，使用 initia_std 时 | 从 `initia-labs/initia` 按项目对应的版本标签编译 |
| TON | misti | 项目有 `*.tact` 时 | `npm install -g @nowarp/misti` |
| TON | souffle | 建议，项目有 `*.tact` 时 | `brew install souffle` |
| TON | blueprint | `package.json` 依赖 `@ton/blueprint` 时 | `npm install`（项目本地） |
| Mobile | mobsfscan | 必需 | `pipx install mobsfscan` |
| Mobile | flutter | 项目有 `pubspec.yaml` 时 | `brew install --cask flutter` |
| Mobile | Android Lint | 建议，原生 Android 或带 Gradle 的 Flutter | `brew install --cask android-commandlinetools && brew install openjdk@17` |
| Mobile | MobSF（需要 Docker） | 建议 | `docker pull opensecurity/mobile-security-framework-mobsf:latest` |
| AI | SkillSpector | 建议，仓库含 skill、agent 配置或 `.mcp.json` 时 | `uv tool install git+https://github.com/NVIDIA/skillspector.git` |
| AI | modelscan | 建议，有模型文件（`.pt`、`.pkl`、`.h5`……）时 | `pipx install modelscan` |
| AI | promptfoo | 建议，有可用的测试环境时 | `npm install -g promptfoo` |

## 使用

下面这些是**在 AI 编码助手的对话框里调用的 skill**，不是终端命令，不需要在命令行里运行。在 Claude Code、Cursor 或 Codex 的对话中输入即可，AI 会按步骤完成工作（读代码、运行扫描工具、写报告）。

| 平台 | 调用方式 | 示例 |
|---|---|---|
| Claude Code | 带插件前缀的斜杠命令 | `/security:sec-audit` |
| Cursor | 斜杠命令 | `/sec-audit` |
| Codex | `$` 提及，或直接用自然语言说 | `$security:sec-audit`，或“运行 sec-audit” |

每个项目先在对话里调用一次 `sec-init`，它会把常驻规则写进 `CLAUDE.md`、`AGENTS.md` 或 `.cursor/rules/`。下表以 Claude Code 的写法为例。

**语言。** 默认全部使用英文。用 `/security:sec-init language=zh` 初始化后，该项目里的交互回复、检查结果、审计报告和问题描述都改用简体中文；编号、等级标签、代码和 JSON 字段名保持不变。用 `/security:sec-init language=en` 可切回英文。

| Skill（在 AI 对话中调用） | 何时用 | 产出 |
|---|---|---|
| `/security:sec-init [language=zh]` | 每个项目一次；项目新增领域或要切换语言时再调用 | 项目的常驻安全规则及输出语言（默认英文） |
| `/security:sec-check` | 提交或发 PR 前 | 当前改动的 P0–P3 列表和修复建议（只读） |
| `/security:sec-audit [路径…]` | 交付前、里程碑结束时 | `security-audit/findings.json`、一份报告 `report.md` / `.html`（P0/P1 完整说明，P2 简要说明，P3 每条一行；由脚本根据 `report-text.json` 渲染），审计过程记录在 `audit-trail/`；报告写明文件和入口覆盖率。范围超过 15,000 行时自动分片（`--max-shards`、`--max-agents`、`--coverage-threshold`） |
| `/security:sec-fix SEC-001` | 审计之后 | 修复、验证，并更新报告状态 |
| `/security:sec-fix SEC-002 accept "理由" by <姓名>` | 交付前无法修复的 P0/P1 | 记录风险接受，并列入客户版报告 |
| `/security:sec-harden [路径…]` | 交付前、外部审计前、基础设施变更后 | `security-audit/hardening/hardening.json`、`report-internal.html`、`report-client.html`；仓库看不出的事项会逐条提问；未落实的条目会关联到 `sec-audit` 的发现 |
| `/security:sec-sync-upstream` | 维护者每月一次 | 上游安全来源的更新建议 |

典型的交付流程（在 Claude Code 对话框中输入）：

```text
/security:sec-audit            # 审计，看回复里的 P0/P1 列表
/security:sec-fix SEC-001      # 逐条修复
/security:sec-audit            # 重新审计，报告显示最新状态
```

## 分级

| 等级 | 含义 | 交付前 |
|---|---|---|
| **P0** Critical | 无需特殊条件即可造成直接、不可逆的损失：资金被盗或冻结、批量越权读写他人数据、RCE、密钥泄露 | 必须修复 |
| **P1** High | 需要一定条件的严重损失、权限提升、长期 DoS | 必须修复 |
| **P2** Medium | 需要多步串联或特权；纵深防御缺失 | 建议修复 |
| **P3** Low / Info | 最佳实践 | 可选 |

Web 问题参照 OWASP Risk Rating Methodology，合约问题参照 Immunefi Vulnerability Severity Classification。完整规则（含校准规则）见 [severity.md](src/skills/sec-core/severity.md)。未修复的 P0/P1 必须由人书面接受风险，不能由 AI 接受。

## 设计原则

- **轻量。** 只有 skill 和规则；不做 hook，不接 CI，不需要运行任何服务。
- **一份源码，三个平台。** 所有内容只在 `src/` 写一次，构建成 Claude Code、Codex、Cursor 三个安装包。
- **按需加载。** 简短的常驻规则负责路由，只有碰到对应代码时才加载领域知识包。
- **审计必须用工具。** 扫描器提供可复现的基线。缺必需工具就停止；缺建议工具要在报告里写明，不会悄悄跳过。
- **用证据说话。** 每个 P0/P1 都要有位置、利用路径和影响，并经过第二轮对抗复核；合约尽量写 PoC 测试。拿不出证据的降级并标为“待验证”。
- **校准过的分级。** 分级规则用专业审计过的项目反复校准，P0 就是真正的 P0。
- **审计只读，人来签字。** `sec-audit` 不改代码；修复走 `sec-fix`，未修复的 P0/P1 只能由具名的人接受风险。
- **知识注明出处。** 检查清单改写自开源安全 skill、审计报告和标准，每个来源都在 [sources.yaml](sources.yaml) 中锁定到具体 commit，并列在 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 基准测试

插件用公开的、有专业审计报告或安全公告的项目来衡量：

1. 代码固定在被审计时的 commit，官方审计结论（Critical、High、Medium）作为标准答案。
2. 插件在没有任何提示的情况下跑一次完整的 `sec-audit`。
3. 由另一个独立的评分 agent 逐条对照：完全命中记 1 分，部分命中记 0.5 分。**严格误报**指标准答案里没有、复核后也不成立的 P0/P1。

答案影响过规则的目标属于调优目标，得分偏高，这里不列出。下表的**盲测（holdout）**目标在编写本轮所用规则时没有读过其答案，评分也是盲评（评分后，漏掉的问题已补进规则，下一轮会换新的盲测目标）。每个目标用 Claude Code + Claude Opus 5.5 审计两次，数字取两次平均。2026-12 发版轮（[完整结果](bench/results/release-0.2.3/README.md)，规则见 [bench/SPEC.md](bench/SPEC.md)）：

| 领域 | 盲测目标数 | Critical + High + Medium 命中 | Critical + High 命中 | 仅扫描器（C + H + M） | 每轮严格 P0/P1 误报 | 平均每次费用 |
|---|---|---|---|---|---|---|
| Web | 4 | 39.75 / 47 (85%) | 30.25 / 35 | 3% | 1 | $34 |
| AI / LLM 应用 | 4 | 18.5 / 19 (97%) | 13.5 / 14 | 32% | 0 | $16 |
| Solana | 3 | 12 / 16 (75%) | 4 / 5 | 38% | 0.5 | $21 |
| EVM | 4 | 12.25 / 15 (82%) | 0.75 / 1 | 27% | 0 | $22 |
| Stellar Soroban | 3 | 20.5 / 23 (89%) | 13.5 / 14 | 15% | 0.5 | $27 |
| 钱包 / dApp | 2 | 12 / 15 (80%) | 4.75 / 5 | 17% | 0 | $36 |
| 移动端 | 2 | 7.75 / 9 (86%) | 4 / 5 | 0% | 0 | $39 |
| Move (Sui) | 2 | 5.75 / 7 (82%) | 2.75 / 3 | 0% | 0 | $21 |
| TON | 3 | 11 / 14 (79%) | 4.5 / 5 | 0% | 0 | $24 |
| **合计** | **27** | **139.5 / 165 (85%)** | **78 / 87 (90%)** | **14%** | | |

其中 6 个领域用 v0.2.2 测试；Solana、Soroban、TON 用本仓库的知识包在新的盲测目标上重新测试。"仅扫描器"指只用该领域的静态扫描器、默认规则、不用模型，按同样规则评分。各领域一次完整审计平均耗时 29–50 分钟。

**编码基准测试。** 让 agent 开发功能、而陷阱在插件触发表覆盖范围内时，功能和安全测试同时通过的比例：Claude Sonnet 5.5 从 69% 提高到 94%，Codex 从 50% 提高到 100%，功能通过率不变，成本多 5–15%（[结果](bench-coding/results/release-0.2.3/README.md)）。陷阱不在触发表内时没有提升。

已知不足：Web、EVM、AI 审计中约一半的命中与官方评级一致，Solana、Soroban、钱包只有四分之一到三分之一（多数评高一级）；Solana 和 TON 的召回率最低；多数领域只有 2–4 个盲测目标，一个答案项就会让比例变动好几个百分点；缺少对应链的工具链时只能静态审查；在 Codex 上，大部分智能合约审计会被服务方拦截。审计在官方报告之外发现的真实问题正在向各项目报告，披露完成后再公布数量。

各目标的逐项评分（包括表现差的）见 [bench/results](bench/results/README.md)；运行和评分方法见 [bench/README.md](bench/README.md)。部分运行结果整理成了可阅读的[示例报告](examples/README.md)。

## 目录结构

```text
.
├── .claude-plugin/marketplace.json   # Claude Code 插件市场（名称：57blocks）
├── .agents/plugins/marketplace.json  # Codex 插件市场
├── src/skills/<name>/     # 唯一源码：SKILL.md（给 AI）、README.md（给人看）、refs/
├── dist/                  # 构建产物：claude-code / codex / cursor（已提交）
├── scripts/build.mjs      # 构建 dist/，并校验 README、名称和链接
├── scripts/install-cursor.sh
├── sources.yaml           # 上游来源、固定的 commit、许可证
├── docs/                  # 知识包格式与覆盖矩阵
├── bench/                 # 审计基准测试：目标、标准答案、运行脚本、结果
├── examples/              # 与官方审计对照的示例报告（发布在 GitHub Pages）
├── bench-coding/          # 编码基准测试：写功能时插件能否减少漏洞
└── THIRD_PARTY_NOTICES.md
```

## 参与贡献

- 完整指南见 [CONTRIBUTING.md](CONTRIBUTING.md)，版本变更见 [CHANGELOG.md](CHANGELOG.md)。
- 修改 `src/` 下的文件，在仓库根目录运行 `npm run build`，把 `src/` 和 `dist/` 一起提交。
- 新知识包按 [docs/pack-format.md](docs/pack-format.md) 编写，并登记到 `sec-core` 的路由表和 `sources.yaml`。
- 修改知识包或分级规则后，重跑受影响的[基准测试](bench/README.md)目标。

## 局限

- 没有 hook，编码时的自查依赖 AI 遵守规则，可能被跳过；最终由 `sec-audit` 兜底。
- 缺少建议工具（例如依赖 Docker 的 radar、MobSF）时，审计改为人工核查，并在报告中写明。
- AI 辅助审计不能替代专业人工审计。高价值合约仍应请外部机构审计。

## 安全问题反馈

如果发现插件本身的安全漏洞，请按 [SECURITY.md](SECURITY.md) 私下报告，不要公开提 issue。

## 许可证

[Apache License 2.0](LICENSE)。第三方内容及署名见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
