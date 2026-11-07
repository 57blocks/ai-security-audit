# sec-web v2 优化方案

分支：`feat/sec-web-v2`（基于 `feat/ai-pack-v2` @ fd56c05）· 日期：2026-11-04

## 0. 已确认的目标（Q1–Q13）

| # | 决策 |
|---|---|
| Q1 | 方法优先，同时补全已知类型覆盖 |
| Q2 | 三种场景都要支持：自有交付项目、客户存量系统、对外服务/开源研究 |
| Q3 | 新增可选的本地 live 验证模式，只打 localhost，不用扫描器 |
| Q4 | 新增框架 refs：Java 存量生态、.NET/ASP.NET Core、Rails、PHP 非 Laravel |
| Q5 | 协议/边缘类全部升为正式条目，代码外的配置缺失时标 needs-verification |
| Q6 | 按 AI 包的方式拆分：条目移到 `refs/items-*.md`，WEB-01..61 编号不变 |
| Q7 | 四种找未知漏洞的方法全上：威胁建模/不变量/变体分析、解析差异/最弱平行路径、coverage critic/wildcard、漏洞链合成 |
| Q8 | 新增 10 个 web bench 靶子：6 个调优 + 4 个 holdout |
| Q9 | 缺口映射对照：ASVS 5.0 逐条、CWE Top 25 + PortSwigger、近两年框架 GHSA、其他开源 skill/规则库 |
| Q10 | 成本不设上限，所有方法默认全开 |
| Q11 | 通用方法写进 sec-audit / sec-fix，web 专属做法写进 sec-web |
| Q12 | 每个 P0/P1 附 CVSS 4.0 向量，用向量约束 P 级 |
| Q13 | 先测量再改，分 4 个阶段，每个阶段单独 commit，阶段之间停下来 review |

## 1. 现状诊断

- 61 条，偏重"AI 生成代码的高频错误"。框架 refs 覆盖 Node/Next/Python/Spring/Go/Laravel。
- README 自己列出的未覆盖项：请求走私、缓存投毒、SAML、WebAuthn、XS-Leaks、.NET、Rails。
- bench 只有 web-1 和 web-2，两个都被拿来写过条目（WEB-60/61、WEB-07 等），存在泄漏，**目前没有可信的泛化测量**。web 的严重度经常比官方公告高一级。
- 方法上的缺口：
  - 没有威胁建模和不变量这一步；
  - 发现一个漏洞后不会去找它的变体；
  - 不会把低危发现组合成攻击链；
  - PoC 只能写单元测试，不能把应用跑起来发真实请求；
  - sec-fix 没有修复验证契约。
- **关于 0day**：清单匹配只能找到已知类型。现实目标是"在具体项目里发现未公开的实例，包括已知类型的新变体和业务逻辑漏洞"。这要靠方法来做：不变量、解析差异、最弱路径、变体分析、动态确认。条目在这里只起种子和提示的作用。全新的漏洞类型（新的协议攻击）不是本轮的目标。

## 2. 上游来源评估

| 来源 | HEAD | 许可 | 结论 |
|---|---|---|---|
| cloudflare/security-audit-skill | c1c8a8c1（自上次改写后无变化） | MIT | 上次只吸收了约一半。**缺口条目和方法论的主要来源** |
| Hi-FullHouse/CyberSecurity-Skills | 67d35c0c | MIT | 由 AI 模板生成，质量低，有事实错误（如 Fastjson 默认开启 autoType）。只作为关键词/sink 种子，所有内容都需独立核实 |
| 0xSteph/pentest-ai-agents | e5d7aa02 | MIT | 借鉴动态验证、安全 PoC 对照表、fix-verifier 契约与假修复模式表、漏洞链合成。**C2、钓鱼、免杀、持久化内容一律不引入** |
| ax1sX/SecurityList | 5a99da1a（2024-12 起无更新） | **无许可** | 不复制、不翻译原文。只引用 CVE 编号和模式名，用我们自己的话写，Source 只放链接 |

`sources.yaml` 要更新：加入 FullHouse、pentest-ai（rewrite: true）和 SecurityList（rewrite: false）。每个新来源先用 SkillSpector 扫一遍，结果记到 docs/。

## 3. 新增条目（WEB-62 起，约 45 条，编号在 P2 定稿）

**协议与边缘**（主要来自 cloudflare）：请求走私/去同步（CL/TE、H2 降级）· 缓存投毒（unkeyed input）· 缓存欺骗 · CRLF/响应头注入 · cookie 作用域与同名 cookie 遮蔽 · Host 头导致的重置链接投毒（从 WEB-15/18 拆出来单列）· HTTP 参数污染 · 悬挂 DNS 导致的子域接管

**认证扩展**：SAML 签名对象绑定/XSW · MFA 绑定与降级 · step-up 绑定 · WebAuthn/passkey 绑定 · API key 作用域被请求覆盖 · mTLS 身份映射与证书失效后的降级

**客户端**：DOM clobbering · 客户端模板注入（Angular/Vue）· Service Worker 作用域与缓存身份混淆 · 浏览器存储/BroadcastChannel 的残留授权 · XS-Leaks · opener/反向 tabnabbing · 点击劫持（单独成条）

**API/协议**：GraphQL alias/batching 暴力破解、introspection、深度限制 · GraphQL/gRPC 拦截器路径不一致（stream/subscription/transcoding）· 订阅按条目授权 · envelope 与 payload 身份不一致 · API 版本漂移（旧的 /v1、移动端接口）

**数据隔离与生命周期**：复合 key/命名空间碰撞 · 搜索/缓存/索引的 ACL 漂移 · 软删除绕过与恢复后重新引入旧状态 · 聚合/排序/唯一约束构成的 oracle

**解析与规范化**：Unicode 规范化/大小写折叠导致的身份碰撞 · URL 解析器差异（SSRF/重定向）· 类型混淆与强制转换（PHP `==`、JS 宽松比较、JSON 重复 key）· **Java 路径规范化导致的鉴权绕过**（`;`、`..;/`、`%2e`，以及 filter 与 router 判断不一致）

**Java 存量**：JNDI lookup sink/Log4Shell 式 lookup · Fastjson autoType · Shiro rememberMe 硬编码密钥 · Spring4Shell 式的 class 属性绑定 · XMLDecoder/Hessian/SnakeYAML/XStream 反序列化 · **JDBC URL 注入**（数据源配置功能）· 反射式调用目标（定时任务 invokeTarget、className/methodName 分发）· 脚本引擎（Nashorn/Groovy/Jinjava）

**PHP**：回调 sink（`call_user_func`、`array_map`、`preg_replace /e`）· POP 链审计 · LFI→RCE 链 · ORM 数组表达式注入（ThinkPHP `exp`）· 变量覆盖（`extract`、`parse_str`）

**资源**：认证前的工作量不对称 · 超线性解析/ReDoS（从 WEB-54 拆出）· 取消请求后任务仍在执行

现有条目里需要扩展的：WEB-22（加入 ORM 操作符注入）· WEB-24（Thymeleaf 片段 `::`、FreeMarker/Velocity）· WEB-27（JDOM/dom4j/XMLInputFactory）· WEB-37（gopher/dict 协议、解析器差异）· WEB-41（Fastjson/Hessian/XMLDecoder/.NET/Ruby Marshal）· WEB-54

## 4. 新增框架 refs

- `refs/java-legacy.md`：Struts2、Shiro、Fastjson、Log4j、XStream、Thymeleaf、MyBatis `${}`、RuoYi/JeecgBoot 这类脚手架、Tomcat/Jetty 部署配置
- `refs/dotnet-aspnetcore.md`：ViewState/MachineKey、BinaryFormatter、Json.NET 的 TypeNameHandling、Razor `Html.Raw`、EF `FromSqlRaw`、Identity、`[AllowAnonymous]`、模型绑定 overposting
- `refs/ruby-rails.md`：strong params、`Marshal`/`YAML.load`、`send`/`constantize`、`html_safe`/`raw`、Devise、`find_by` 的 IDOR
- `refs/php-other.md`：ThinkPHP、Yii、Symfony、WordPress 插件（nonce 与 capability、`$wpdb->prepare`、AJAX action）
- 现有 refs 补充近两年的 GHSA 框架坑：Next.js middleware 绕过、Server Actions、Spring 路径匹配、Django/Laravel 新公告

## 5. 结构（Q6）

```
sec-web/
  SKILL.md               原则 + 条目索引（ID/标题/默认级）+ 自检流程 + 视角→文件映射
  refs/items-access.md   A 组 + 数据隔离
  refs/items-auth.md     B 组 + 认证扩展
  refs/items-injection.md C 组 + 解析差异 + Java/PHP sink
  refs/items-client.md   D/E 组 + 客户端
  refs/items-protocol.md 走私/缓存/CRLF/GraphQL/gRPC
  refs/items-files.md    F 组
  refs/items-config.md   G/H/K/L/M 组
  refs/items-logic.md    I/J 组 + 资源
  refs/method-*.md       解析差异清单、平行路径清单、live 验证配方
  refs/<framework>.md    框架页（现有 6 个 + 新增 4 个）
```

dist 由构建脚本重新生成。sec-ai-llm 等包里对 WEB-NN 的引用不受影响。

## 6. 方法改动（Q7、Q11）

**sec-audit（通用，所有 domain 受益）**
1. **Recon / 威胁建模**：输出资产、主体、信任边界、入口与 sink 清单，以及**不变量清单**（例如"用户只能读自己 tenant 的 X"）。后续每个视角都按不变量来找能违反它的路径。
2. **狩猎波次**：现有视角并行执行。之后由 **coverage critic**（全新 agent）检查有没有漏掉的入口、平行路径或生命周期，并补一轮。
3. **Wildcard agent**：专门看最奇怪的代码、半成品功能、前端从不调用的 API、git 历史里被回滚的修复、环境假设。
4. **变体分析**：每个确认的 P0/P1 都在全库按词法、结构、逻辑三层找变体，每个变体单独确认。
5. **漏洞链合成**：把 P2/P3 组合成攻击链，链的严重度单独评。
6. **严重度**：P0/P1 附 CVSS 4.0 向量，severity.md 加一张"向量 → P 级"的约束表。
7. **Live 模式（可选）**：显式开启后才运行。用 docker-compose 或 dev server 在 localhost 启动，用种子数据建两个用户和两个 tenant，验证方式包括双账号 IDOR、并发竞态、时间盲注、本地 OOB canary。安全 PoC 对照表规定只允许无害效果；不打第三方主机，不做 DoS 和暴力破解。

**sec-fix**：引入修复验证契约，四项都要满足：原 PoC 失效、整类漏洞失效、兄弟入口也已修复、原有功能正常。判定分为 CLOSED / PARTIAL / NOT FIXED / REGRESSED / BROKEN BY FIX。另附假修复模式表：只在前端修、用黑名单、只修了一个入口、靠 WAF、只压掉报错、只做了认证没做授权。

**sec-web（web 专属）**：解析差异检查表（路径、URL、Unicode、大小写、类型、重复 key）· 最弱平行路径矩阵（REST/GraphQL/v1/导出/批量/移动端/管理后台/webhook）· live 验证配方。

## 7. 缺口映射（Q9）

产出 `docs/sec-web-coverage.md`，内容是"外部清单项 → WEB-NN / 未覆盖 / 有意排除（附理由）"的矩阵：
- OWASP ASVS 5.0 逐条
- CWE Top 25（web 相关部分）
- PortSwigger Academy 全部主题，以及 2023–2025 年度 Top 10 web hacking techniques
- 近两年框架 GHSA：Next.js、Nest、Express、Spring、Django、FastAPI、Rails、Laravel、ASP.NET Core、Go 主流框架
- semgrep/CodeQL 的 web 规则分类，trailofbits/skills 只链接

第 3 节的条目清单会按这个矩阵增删。

## 8. Bench（Q8）

新增 web-3..web-12：6 个调优、4 个 holdout，覆盖 Node/Next、Python、Java（含存量框架）、Go、PHP、.NET、Rails。选择标准：
- 有公开的 GHSA/CVE 且附修复 commit，至少 4 个 Medium+；
- 漏洞代码在固定的 commit 上存在；
- 代码量 ≤ 15k LOC。

候选（P1 再核实）：Strapi/Directus（Node）、Saleor（Django+GraphQL）、Gitea（Go）、Halo 或 RuoYi（Java）、Craft CMS/WordPress 插件（PHP）、nopCommerce/Umbraco（.NET）、Mastodon/Discourse 子模块（Rails）。

规则沿用 bench/README.md：holdout 的答案不能参与写条目；**holdout 的泛化分**单独报告；改动不能降低任何靶子的召回率。另外新增两项指标：变体发现数、链合成 TP 数。

## 9. 分阶段计划（Q13）

| 阶段 | 内容 | 完成标准 |
|---|---|---|
| P1 测量 | 选 10 个靶子并写 targets/expected；用**现版本**跑 baseline（web-1..12） | results 中有 baseline，C+H 召回、严重度偏差、成本可查 |
| P2 内容 | 结构拆分；完成缺口映射矩阵；新条目和条目扩展；4 个新框架 refs；sources.yaml 与 README 更新 | 每条都有 Source；ASVS 矩阵中没有未解释的空白 |
| P3 方法 | sec-audit 的 recon/不变量、critic、wildcard、变体、链合成、CVSS、live 模式；sec-fix 验证契约；severity.md | 在 web-1 上端到端跑通，live 模式能在一个 docker 靶子上完成双账号 IDOR 验证 |
| P4 验证 | 重跑全部 web bench，与 baseline 对比并调优；更新 results/README | holdout 召回不低于 baseline、无回归；记录成本变化 |

## 10. 风险

- **成本**：全部方法默认开启后，单次审计预计是现在的 3–5 倍（$10–60）。P4 会记录实际数字。
- **安全拦截**：攻击性内容会增加 safety block 的概率，AI 包已经遇到过。条目只写"怎么在代码中识别 + 无害验证"，不写武器化 payload。
- **泄漏**：调优靶子写出的条目要在 Source 里注明 `bench web-N`，holdout 严格隔离。
- **live 模式**：会执行目标项目的安装和构建脚本，必须在隔离环境中运行（与 bench 的要求一致）。
