# sec-mobile v2 优化方案

分支：`feat/sec-mobile-v2`（基于 main @ c039973）· 日期：2026-12-01

## 0. 已确认的目标（Q1–Q11）

| # | 决策 |
|---|---|
| Q1 | 目标：审计召回 + 降误报 + 可交付质量，沿用 EVM/Soroban/Move v2 的流程 |
| Q2 | Bench：mobile-1/2 保留做调参，新增 3 个调参 + 3 个 holdout（盲评：holdout 答案 lead 不读） |
| Q3 | 新增 6 个靶子的技术栈：iOS Swift 2、Android Kotlin 1、RN/Expo 1、Flutter 1、移动钱包 1；用完整 scope，不再收窄到答案附近 |
| Q4 | 内容：安全类全部补齐（平台进阶、业务逻辑/IAP、后端配置泄露、深链进阶、SDK 供应链、Capacitor/Cordova 等混合框架）；合规只取有安全后果的部分；不加 UX/parity |
| Q5 | 结构：SKILL.md 精简为全量 MOB 触发表 + 默认严重性 + 审计流程；细节拆到专题 `refs/` |
| Q6 | 方法：attacker_model 封顶严重性；入口枚举 + 双类 taint；后端配置静态扫描（Firebase/Cognito/Algolia rules，不请求线上）；框架桥接层（NativeModules / MethodChannel / Capacitor plugin）作为信任边界 |
| Q7 | 二进制：以源码为主；仓库里有 APK/AAB/IPA 时加一小段可选的产物检查（merged manifest、签名证书、包内 secrets 和 source map、debuggable、二进制保护）；不做 Frida 等动态测试 |
| Q8 | 验收：单次审计成本 ≤ 基线 1.5×；主指标 holdout C+H+M 召回不低于基线且有提升；辅助指标：非答案 P0/P1 误报率下降、P3 数量下降；调参集不退化 |
| Q9 | 平台：基线和迭代用 Claude Code；P4 再用 Codex 在 holdout 上跑一遍，确认不退化 |
| Q10 | 上游：harshdhamaniya/mobile-security-skill（MIT）和 rahimdev4/app-store-audit-skill（MIT，只取安全与合规交叉部分）加入 `sources.yaml`，固定 commit，内容用自己的话重写并纠正过时项；mobile-parity-audit 和 ux-auditor 不引入 |
| Q11 | Coding 侧：P2 完成后从新条目出 10–15 个候选 probe，只把模型会做错的加进 trigger table |

## 1. 现状诊断

**内容**（57 条 MOB，加 4 个框架 ref 约 65 条；SKILL.md 556 行，约 80KB）
- MASVS 的 8 个类别主干都覆盖了，另有本地服务、P2P、混合 UI 三条。
- 缺失（已用 grep 在本地确认没有命中）：
  - **Android 平台**：Parcel/Bundle mismatch（LaunchAnywhere）、Java/Gson 反序列化、PreferenceActivity fragment 注入、APK 签名（Janus/v1-only/debug 证书）、AccountManager、Credential Manager/passkey provider、无障碍服务窃取（`setAccessibilityDataSensitive`、`setHideOverlayWindows`）、WebView 的 `onCreateWindow`（弹窗继承 bridge）/ `onPermissionRequest` / `onShowFileChooser` / `shouldInterceptRequest` 路径穿越、`takePersistableUriPermission` 和 ClipData 授权、Zip Slip、Direct Boot / 工作资料 / 应用分身的数据范围、MediaProjection 和副屏
  - **iOS 平台**：`NSKeyedUnarchiver` 没有用 secureCoding、Spotlight/Handoff/NSUserActivity、App Intents/Siri/Shortcuts 不鉴权暴露操作、`UIApplication.open` 打开不可信 URL、`sourceApplication` 可伪造、Universal Clipboard 的 `.localOnly`、Keychain 卸载后残留（首次运行清理）、format string 和 `NSPredicate(format:)` 注入、`UIFileSharingEnabled` / 文档类型处理器作为输入、enterprise/ad-hoc 包流出、`get-task-allow`
  - **业务逻辑**：IAP 收据在客户端校验或被重放（StoreKit 2 JWS / Play Billing 应在服务端验证）、本地 entitlement 被篡改、兑换/领取竞态与幂等、离线数据篡改后被当作权威回写、QR/NFC payload 信任、改设备时钟、账户恢复或设备迁移比登录弱、生物识别重新录入后没有失效
  - **后端配置泄露**：Firebase RTDB/Firestore/Storage 规则开放、Cognito 未认证角色、Algolia admin key、App 里带着 HMAC 请求签名密钥、静默推送滥用和 FCM token 泄露
  - **深链进阶**：AASA/assetlinks 所在域名的子域接管、deferred deep link 和归因 SDK（Branch/AppsFlyer/Adjust）、深链绕过 App 锁直达已登录页面
  - **OAuth 进阶**：RFC 9207 `iss` mix-up、`email_verified` 账户合并、`aud` token 替换、撤销、`prefersEphemeralWebBrowserSession`
  - **供应链**：恶意或过度采集的 SDK（如 SparkCat 用 OCR 扫相册里的助记词截图）、RN source map 和 Hermes bundle 随包发布、Shorebird/Expo Updates 签名、SDK 初始化早于用户同意
  - **混合框架**：Capacitor `server.url` / `allowNavigation`、Ionic live reload 残留、Cordova `<access origin="*">` 和 CSP；KMP expect/actual 的安全差异
  - **合规交叉**：账户删除不彻底（SIWA/Google token 没撤销、云存储/分析/CRM 没清、删除前没有重新认证）、给审核员留的 OTP/demo 后门没有在服务端限定账号、PrivacyInfo required-reason API 和 tracking domains 与实际行为不一致、发布包残留 staging 标签和调试菜单
  - **粘贴策略**：WCAG 3.3.8 / NIST 800-63B 要求允许往凭据输入框粘贴、支持密码管理器；禁止的是从助记词、卡号等显示处复制出去。现有 MOB-09/10 没写清这一点，需要明确
- 需要复核是否过时：Play targetSdk 年度门槛、Play Integrity verdict 字段、App Store 4.8 登录规则（2024-01 起不强制 Sign in with Apple）、iOS 18/Android 15–16 新增的 API（`allowCrossUidActivitySwitchFromBelow`、`setRecentsScreenshotEnabled` 等）。

**方法**
- 审计流程按 MASVS 类别逐项过，没有显式的“入口枚举 → 数据流”步骤，也没有攻击者起点模型；P3 加固项只靠数量上限压噪音。
- Flutter 和 RN 没有可用的 semgrep 规则包，mobsfscan 不扫 Dart/JS，所以桥接层和 JS/Dart 业务代码全靠人工审查。

**测量**
- 只有 mobile-1（Rocket.Chat RN）和 mobile-2（Element Android）两个靶子，scope 被收窄到答案附近，Claude 和 Codex 都已 100% 召回，测不出改进。
- 没有 iOS 原生、Flutter、移动钱包，也没有 holdout。
- Coding probe 27 个里 25 个模型不靠指导就能做对，写代码阶段的边际价值低。

## 2. 上游来源

| 来源 | 许可 | 用法 |
|---|---|---|
| harshdhamaniya/mobile-security-skill（commit 待 P2 固定） | MIT | 条目来源：MAN/PLS/STO/CRY/TNT/WEB/CLP/OAU/DLK/ADV 中与源码审查相关的部分；方法：attacker_model、严重性与确认状态分开、双类 taint 的 source/sink 清单。不采用其二进制和设备流程。已知错误：说命名 pasteboard “已弃用”，实际只弃用了持久化的命名 pasteboard |
| rahimdev4/app-store-audit-skill（commit 待 P2 固定） | MIT | 只取账户删除实现、隐私清单 required-reason、审核员后门、发布包残留、SDK 采集与 Data Safety 一致性。已知错误或过时：AAPL-AUTH-001（SIWA 强制）、绝对化的“禁止促销码/禁止 NFT/禁止下载”、把 secrets 归到性能类 |
| OWASP MASVS v2 / MASWE | CC-BY-SA-4.0 | 继续只按名称和 ID 引用 |
| Android / Apple 官方文档、公开 GHSA/CVE、HackerOne 公开报告 | 引用 | 条目事实和新靶子答案 |

## 3. 分阶段计划（每阶段一个 commit，阶段之间停下来等 review）

### P1 测量：扩 bench + 跑基线
1. 找候选靶子：要求开源、有公开 GHSA/CVE 或公开报告、修复前 commit 可取、代码在客户端（不是后端漏洞）。候选池：Element X iOS、Firefox iOS、Brave iOS、Mastodon iOS（Swift）；Immich、AppFlowy（Flutter）；Nextcloud/ownCloud Android（Kotlin）；Mattermost RN；MetaMask Mobile、Rainbow、Unstoppable 等移动钱包。先由 subagent 核实公告和代码，再定 3 个调参 + 3 个 holdout。
   - **已选定（2026-12-01，方案 A）**：调参 mobile-3 Wire iOS（Swift，3 条）、mobile-4 Element X Android（Kotlin，2 条）、mobile-5 Notesnook（RN，4 条）；holdout mobile-6 Firefox for iOS（Swift，5 条）、mobile-7 Mattermost Mobile（RN，4–6 条）、mobile-8 LocalSend（Flutter，3 条）。
   - 没有找到带 ≥3 个公开公告的移动钱包（Cake Wallet 只有 2 条，Core Mobile / Rabby Mobile 只有第三方审计且大多 Low），所以钱包位换成 Notesnook；钱包覆盖由已有的 wallet-4 Safe{Mobile}（RN 签名 App，答案未读）在 P4 作为 mobile 的跨域 holdout 补上。偏离了 Q3 的“移动钱包 1”。
   - 候选全文（含漏洞细节）在 `/Users/57block/57blocks-bench/_mobile-v2/scout/candidates-full.md`，lead 不读。
2. holdout 的答案文件由 subagent 写，lead 不读；调参靶子的答案正常写。
3. 用完整 scope（或按模块划分的大 scope），不再收窄到答案附近。
4. 在当前版本上跑 8 个靶子的基线（Claude Code，team 账号），记录召回、非答案 P0/P1 真假、P3 数量、成本。分批跑，5 小时额度剩约 10% 时停。

### P2 内容
1. SKILL.md 改成：Scope / Read first / Hard defaults / **全量 MOB 触发表**（每条一行：ID、标题、默认严重性、ref 链接）/ 审计流程 / 降噪规则。
2. 专题 ref（暂定，P2 开始时再按条目量调整）：
   - `refs/items-storage-crypto.md`（MOB-01–16 + 新增存储/加密项）
   - `refs/items-auth-network.md`（MOB-17–28 + OAuth 进阶）
   - `refs/items-ipc-deeplink.md`（MOB-29–35、40–42 + Android/iOS IPC 进阶、深链进阶）
   - `refs/items-webview-hybrid.md`（MOB-36–39、57 + Capacitor/Cordova/Ionic）
   - `refs/items-build-sdk-privacy.md`（MOB-43–54 + SDK 供应链、合规交叉、产物检查）
   - `refs/items-logic-backend.md`（新增：IAP/业务逻辑、后端配置泄露、本地服务 MOB-55/56）
   - 4 个框架 ref 保留，补上桥接层章节
3. MOB-01..57 编号不变，新条目从 MOB-58 起。
4. 加入新上游到 `sources.yaml` 和 README。
5. dist 用构建脚本重新生成。

### P3 方法 + probe
1. 审计流程加 4 个镜头：
   - **attacker_model**：每条发现标注攻击者起点（远程 / 同设备恶意 App / 物理接触 / 已 root 或越狱 / 无），按起点封顶严重性（例如需要 root 的本地存储问题默认不超过 P2，钱包私钥另按 WAL 项处理）。
   - **入口枚举 + 双类 taint**：先列全外部入口（exported 组件、深链/App Links/Universal Links、推送、分享和文档打开、WebView 导航与 bridge、本地监听、QR/NFC/BLE、剪贴板），再按“不可信输入 → 危险 sink”和“敏感数据 → 泄露 sink”两类沿数据流追踪。
   - **后端配置静态扫描**：从 `google-services.json` / `GoogleService-Info.plist` / 配置识别 Firebase/Cognito/Algolia，审查仓库里的 `firestore.rules`、`database.rules.json`、`storage.rules`；不请求线上服务。
   - **框架桥接层**：RN NativeModules/TurboModules、Flutter MethodChannel/Pigeon、Capacitor/Cordova plugin，JS/Dart 侧被注入后能调到哪些原生能力。
2. 可选的产物检查小节（仓库里有 APK/AAB/IPA 时才执行）。
3. 从 P2 新条目出 10–15 个候选 coding probe，跑 Claude + Codex，只把模型会做错的加进 trigger table。

### P4 验收
1. 8 个靶子用 Claude Code 跑 v2；holdout 由 subagent 盲评。
2. Codex 在 3 个 holdout 上跑 v2，确认不退化。
3. 对照 Q8 指标写 `bench/results/compare-mobile-v2/`；不达标就回到 P2/P3，但不能针对 holdout 调参。

## 4. 风险
- 带公开公告的开源 iOS 原生和 Flutter 应用较少，可能凑不齐，届时用技术栈相近的应用替补，并在计划里记录。
- 完整 scope 的大仓库会抬高基线成本，Q8 的 1.5× 是相对新基线算的。
- 新条目多，SKILL.md 的触发表本身也会变长；目标是主文件 ≤ 原来的一半。

## 5. P1 基线结果（2026-12-02，main @ c039973，Claude Code，各跑一次）

评分文件：`bench/results/compare-mobile-baseline/`（holdout 只有数字；holdout 细节在 `/Users/57block/57blocks-bench/_mobile-v2/grades/base-r1/mobile-{6,7,8}.md`，lead 不读）。

| 集合 | C+H | C+H+M | 严重性完全一致 | 非答案 P0/P1 误报率 | 非答案 P0/P1 评级偏高 | 平均条数 | 平均 P3 | 平均成本 |
|---|---|---|---|---|---|---|---|---|
| 调参 mobile-1..5 | 7/7 | 13/15 | 8/13 | 1/15 | 8/15 | 43.0 | 23.4 | $31.83 |
| holdout mobile-6..8 | 6/7 | 9/12 | 8/9 | 0/5 | 4/5 | 40.7 | 25.0 | $34.73 |

- 召回：holdout 9/12，按约定（≤9/12）按原计划全做。调参集唯一的漏报是 mobile-3 的两条 iOS 日志 sink（目录 100% 覆盖但一条日志类发现都没有，属于条目缺口）。
- 严重性：所有偏差都是偏高。放大器类（文件访问开关、导航校验、bridge token、自定义 scheme SSO）常被单独评为 P1。
- 噪音：P2/P3 中约 50%（调参）/ 57%（holdout）是重复根因或无利用路径的加固项。
- 成本：8 个靶子共 $263；安全中断 12 次（调参 10、holdout 2）。
- holdout 第二遍推迟到 P4：v2 与基线差距 ≥2 条时不补跑；差 0–1 条时基线和 v2 各补跑一遍。
- 泄漏说明：mobile-3 的日志漏报会写进条目（调参靶子允许），之后它的日志类命中要按“Known leakage”单独标注。

## 6. P2 内容结果（2026-12-02）

- 结构：MOB-01..57 原样移到 7 个 `refs/items-*.md`（storage / crypto-auth / network / ipc-deeplink / webview-hybrid / build-privacy / logic-local）；SKILL.md 556 → 约 200 行（索引 + 硬性默认 + 流程 + 降噪 + 视角）。编号不变。
- 新增 27 条 MOB-58..84（见 README “v2 additions”），由 3 个 subagent 按统一规范起草，lead 审阅；约 20 处现有条目补了 “Also check”。
- 去重：MOB-20 的“凭据发往其他主机”内容并入 MOB-74，MOB-20 只管 token 生命周期；MOB-37 的媒体权限句并入 MOB-75。
- 硬性默认新增第 9、10 条：凭据只按解析后的 origin 附加、不把凭据/认证状态/消息文本插值进日志；购买和 BaaS rules 由服务端校验。
- 上游：harshdhamaniya/mobile-security-skill@9edac3bd、rahimdev4/app-store-audit-skill@b48c7e0b 加入 sources.yaml、THIRD_PARTY_NOTICES 和包 README。
- 泄漏登记：基于调参答案/运行写的条目见 bench README “Known leakage” 的 Mobile 一行。
- 待 P3：attacker_model 严重性上限、入口枚举 + 双类 taint、后端 rules 扫描、桥接层四个方法镜头；按根因合并发现、放大器不单独定级；coding probe。

## 7. P3 方法结果（2026-12-02）

- SKILL.md 新增 “Attacker start and severity caps”：6 档攻击者起点及上限（远程零点击 P0 / 远程一次操作 P0–P1 / 同设备 App P1 / 物理接触已解锁设备 P2 / 锁屏或 root P3 / 同沙箱不报），`severityRationale` 以攻击者起点开头；放大器单独按默认等级，利用链由一条链式发现承担链的严重性；同根因多处 sink 合并为一条。
- 新方法页：`refs/method-entry-taint.md`（镜头 5：入口地图 + A 类不可信输入 → 危险 sink、B 类敏感数据 → 泄露 sink）；`refs/method-bridge-backend.md`（A：RN/Expo/Flutter/Capacitor/Cordova 桥接面，挂视角 3；B：Firebase/Supabase/Cognito/Algolia/AppSync rules 静态审查，挂视角 2）。全量审计 5 个子 agent（原 4 个 + 镜头 5）。
- 降噪新增：粘贴到凭据框不报；放大器单独不越过默认等级；纯商店政策不报。审计流程加可选产物检查（有 APK/AAB/IPA 时，见 MOB-78）。sec-audit 的默认视角列表注明 mobile 的镜头。
- Coding probe：新增 mob-28..41 共 14 个，两个模型都做对 12 个；保留 2 个写入 trigger table（mob-29 `canOpenURL` 传入任意消息文本，两模型都错；mob-31 通知 extras 进入导出的 launcher activity，Codex 错）。trigger table 2 → 4 行。

## 8. P4 验收结果（2026-12-10）

详见 `bench/results/compare-mobile-v2/summary.md`。
- holdout C+H+M 9/12 → 10/12（mobile-7 多 1 条；+1 在噪声范围内，结论是“不退化”），严重性一致 8/9 → 9/10，无一条答案项评低；P3 平均 25.0 → 18.7；成本 +16%。
- 调参 13/15 → 15/15（mobile-3 两条日志项找回，属泄漏条目）；严重性一致 8/13 → 10/15；mobile-5 P0 2 → 0；调参 P3 未下降；成本 +21%。
- Codex（仅 v2）：mobile-6 被 OpenAI 网络安全过滤拦截；mobile-7 1/4（2 次安全中断导致两处代码未读）；mobile-8 3/3。
- 运行中发现并修复：runner 默认 `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`（`claude -p` 等后台子 agent 超 10 分钟会退出且不写 findings.json）；MOB-65 “crash only → P3” 与 severity.md 冲突，改为他人/远程可触发的崩溃 P2，并在 SKILL.md 加 “Crashes” 规则（运行后修复，未重测）。
- 未完成：holdout 第二遍（判断 +1 是否真实）；v2 非答案 P0/P1 的真假复核；放大器规则仅部分生效（mobile-5），可作后续改进。
- 已知平台问题（不在本轮范围）：安全中断发生在写结果步骤时，已确认的发现会丢失（mobile-6 v2 第一遍）。
