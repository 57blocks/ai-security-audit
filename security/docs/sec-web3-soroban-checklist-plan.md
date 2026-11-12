# sec-web3-soroban v2 检查项规划

日期：2026-11-11 · 配套文档：[sec-web3-soroban-v2-plan.md](sec-web3-soroban-v2-plan.md)

## 0. 依据

| 研究 | 规模 | 产出 |
|---|---|---|
| 平台层（stellar-protocol@ced008c3、rs-soroban-env@0c99950e、rs-soroban-sdk@bd6cc60f、stellar-docs@fdf4e15c） | CAP-46..90、13 个 GHSA | 12 类新问题，12 处 SKILL.md 纠错 |
| 公开审计报告 | 39 份（32 份有 finding），约 300 条 finding（21C/55H/120M） | 13 类新问题，约 35 处补充检查 |
| 开源仓库安全修复 | 23 个 repo，78 条修复（附 commit） | 6 类新问题，协议类型模式 |
| 博客、漏洞库、detector | Stellar Security Portal 944 条，约 95 个 detector | 13 类新问题，23 处补充检查，事件表 |
| 上游 stellar-dev-skill@fb63412、stellar-security-guide、两个 skill 目录项 | — | 5 处过时事实，2 处小补充 |

**holdout 隔离**：K2（C4 2026-04）、OZ v0.6 审计、OtterSec DeFindex 审计和 Comet 事件四项都没有读。调参靶子 soroban-1（Reflector）和 soroban-2（Blend v2）的报告被用作条目例子，会在 bench README 里标为泄漏。

**两条关键平台事实已对照源码核实**（rs-soroban-env@0c99950e）：
- `frame.rs:1160-1172`：`ContractReentryMode::SelfAllowed` 允许 `__check_auth` 立即自我重入，并且在重入前调用 `persist_instance_storage()`。
- `auth.rs` 的 `require_auth_enforcing`：没有活动 tracker 时，签名的根调用可以对上任意一层调用帧；`disable_non_root_auth` 只在录制模式下生效。

## 1. 平台保证表与误报清单的修正

- **“宿主禁止重入”**：改为“禁止重入调用栈上的合约，但 `__check_auth` 可以自我重入”，见 SOR-59。另外，对 C 地址调用 `require_auth` 等于外部调用，见 SOR-50。
- **“宿主防止签名重放”**：只对同一地址、同一条目成立。授权条目是不记名票据，可以嵌进别人的调用（SOR-49）；旧版凭证不绑定地址，会被跨账户重放（SOR-55）。
- **误报清单新增**：
  - EVM 式重入、gas、`delegatecall`、`tx.origin` 不适用；`panic` 本身至多 P3。
  - persistent 或 instance 条目归档后会带着旧值自动恢复，所以“归档后重新初始化”在这两类存储上通常不成立，只有 temporary 条目会真正消失。
  - Stellar 没有公开 mempool：抢跑类 finding 必须写明前提，是验证者能排序，还是同一账本里多笔交易。
- **网络参数不写死**：64KB、4 亿指令、10KB 事件这类数值都是网络配置，改为“网络上限（用 `stellar network settings` 查询）”。

## 2. 现有条目的修正（不改编号）

| 条目 | 修正 |
|---|---|
| SOR-12 | 同时匹配 `update_current_contract_wasm`（已弃用）和 `update_current_contract(ContractExecutable::Wasm)`（CAP-85）。代码在调用结束后才换掉，所以 migrate 必须放在单独一次调用里 |
| SOR-13 | 按 SDK 版本分开写：SDK 28 之前新增 `Option` 字段也会 trap；SDK 28 起解码宽松，未知字段被静默丢弃，写回时丢数据。upgrade 和 migrate 要原子执行，“未开始”状态要和“初始状态”区分 |
| SOR-19/20/34 | 资源上限分三项：足迹 400 条、磁盘读 200 条、写 200 条；另有单条目大小、事件大小、内存、CPU 上限。数值以网络配置为准，单条目内 Vec 的长度上限要按序列化后的大小算（OZ 实测 816 条就失败） |
| SOR-22 | temporary 条目的 `extend_ttl` 超过上限会报错，persistent 条目则被静默截断；参数顺序；threshold == extend_to；`live_until - seq` 下溢；`extend_ttl_with_limits`（CAP-78）；instance 的 extend 会连带延长 code；17_280 只能用于 TTL 预算 |
| SOR-23/24 | 机制改写：缺失走默认值只适用于 temporary 条目和显式 `remove`；用后删除 nonce 记录等于取消防重放 |
| SOR-32 | 结果嵌套 `Result<Result<T,_>, Result<E, InvokeError>>`；`Ok(Err)` 表示对方已成功并提交；预算或足迹超限无法被 `try_` 捕获；`let _ =`、`unwrap_or(0)`、`saturating_*` 也算吞错 |
| SOR-40 | master key 权重为 0 不等于锁死 issuer；`set_admin` 要先于锁定；clawback 标志在余额创建时固定，之后不会变；没有 trustline 或额度不够的情况 |
| SOR-42 | SEP-41 新签名：`transfer.to` 是 `MuxedAddress`，`symbol()` 返回 `String`；`approve` 的 live_until 不能超过 `max_live_until_ledger`（传 `u32::MAX` 会 trap）；读 allowance 时要校验过期 |
| SOR-44 | PRNG 的种子来自交易集哈希，模拟时拿不到；真正的风险是验证者，以及在同一笔交易里用 `try_` 反复重摇。补 GHSA-96xm（`gen_range`） |
| SOR-45 | Reflector 从 2026-09 起，价格过期时不再返回 `None`；小数位是 14；`prices()` 不保证顺序；要拒绝未来的时间戳；不能有没有时间戳的兜底价格 |
| SOR-46 | CAP-67 统一事件；SDK 28 默认省略值为 void 的字段（`sparse`）；事件大小上限 |
| SOR-47 | 附公告表：GHSA-4chv、x2hw、96xm、pm4j、g2p6、jpg9、3p8h；构建必须用 `stellar contract build`；git 依赖要固定 commit |
| PoC 指南 | 用 `env.set_auths` 做真实签名测试；单元测试不强制足迹；SDK 28 起每个注册的合约各有一个 code 条目 |

## 3. 新增 SOR 条目（SOR-49..88，40 条，合计 88 条）

默认严重度写在括号里，箭头后是升级条件。“来源”列举有代表性的例子；成文时每条都按 检测 / 如何确认 / 误报 / 修复 / 来源 五段写。

### 3.1 授权树（`refs/items-auth.md`，含 SOR-01..05、09、10）

| ID | 标题 | 默认 | 来源 |
|---|---|---|---|
| SOR-49 | 签名的授权条目是不记名票据：任何人都能把它嵌进自己的调用里，在同一笔交易内做三明治，过期前撤不回来 | P1 → P0（资金流向、数额都没有绑定） | 平台 N1；auth.rs；GHSA-3p8h |
| SOR-50 | 对 C 地址调用 `require_auth` 会执行对方的 `__check_auth`（外部代码），可能出现“先读状态、授权、再用这个状态”的顺序问题 | P2 → P1 | 平台 N2 |
| SOR-51 | 宿主对直接调用方隐式授权：委托签名者或策略地址等于调用方，或者自委托、互相委托 | P0 | GHSA-jpg9；OZ d09765f |
| SOR-52 | 授权树越界：用户签了根调用，路径上用户选的或可升级的合约在下面追加 `user.require_auth`，借助模拟实施钓鱼 | P1（路由、聚合器） | Soroswap OtterSec；Aquarius M-02；Soroswap Agg A3 |
| SOR-53 | 嵌套授权在实际中满足不了：参数取自实时状态（利息、余额）；同一地址在一帧里调用两次 `require_auth`；工厂流程里的子合约 init 要求用户授权 | P2 → P1（阻塞清算或还款） | Peridot HAL-16、1060；SDK address.rs |
| SOR-54 | 交易源账户凭证让代付方或 relayer 被当枪使：源账户的 `require_auth` 自动通过 | P1 → P0 | SDF 代付手续费（fee-bump）漏洞披露；授权文档 |
| SOR-55 | 共用 key 的账户之间跨账户重放：旧版凭证不含地址；`require_auth_for_args` 的参数没有包含被授权的地址 | P2 → P1 | CAP-71-02 |
| SOR-56 | 合约 approve 或预授权后还剩余额度，接着调用任意目标，剩余额度被对方取走 | P1 | OZ 7b44552；Blend de6ce25；XOXNO detector |
| SOR-57 | 强制回调：flash loan 或 pay_and_call 把钱打给未认证的 receiver 并触发它的回调 | P2 → P1 | Peridot 1053 |

### 3.2 自定义账户与智能钱包（`refs/items-accounts.md`，含 SOR-06..08）

| ID | 标题 | 默认 | 来源 |
|---|---|---|---|
| SOR-58 | `__check_auth` 信任签名参数里没签过的字段：规则 ID、签名者列表、验证合约地址、截止时间 | P1 → P0 | OZ v0.7 H-01、M-06；Moonlight 1093 |
| SOR-59 | 自我重入：管理函数先改存储、后对自身 `require_auth`；`__check_auth` 写 instance 存储（P25 之前的宿主 bug） | P0（钱包） | frame.rs:1160；SDF 2025-12 公告 |
| SOR-60 | 签名者没有规范化或去重，签名可延展：截断别名、压缩和非压缩点、重复签名者凑阈值、低 S 检查依赖宿主版本、非标准预哈希、`secp256k1_recover` 收到的不是哈希 | P1 → P0 | OZ v0.5 C-03、M-11/13；OZ 239a2a7；Pyth 3.4；LZ NC-09；Peridot HAL-57 |
| SOR-61 | 规则、签名者、策略的生命周期不变量：空规则全放行、阈值漂移、锁死、规则数无上限、ID 用尽 | P1 | OZ v0.5 H-02/H-03/M-08、re-audit H-01；OZ v0.8 L-02 |
| SOR-62 | 策略语义：`fn_name` 应默认拒绝；`ContractContext.args` 不含 Env 那一位；漏处理 `CreateContract*HostFn` 和 `ExternalRef` 上下文；累计限额窗口；零金额路径 | P1 | Peridot HAL-34；OZ 980a8ae、ce548e0；passkey-kit 0563520 |
| SOR-63 | WebAuthn/passkey 校验：challenge 必须等于 payload，校验 type、rpIdHash、UP/UV 标志、origin；P-256 公钥要校验；验证合约本身是否可信 | P1 | passkey-kit；OZ webauthn verifier；Moonlight 1086 |

### 3.3 部署、升级与宏（`refs/items-lifecycle.md`，含 SOR-11..17）

| ID | 标题 | 默认 | 来源 |
|---|---|---|---|
| SOR-64 | 工厂的 salt 可预测或可被抢注（只由公开数据派生、常量或为空）；SAC 被预先部署导致关键流程 trap | P2 → P1 | Blend OS-BCL-ADV-03；Phoenix 005；Aquarius L-01/L-03 |
| SOR-65 | 工厂用调用者传入的 WASM hash 部署，或子合约的 WASM hash 能被立即替换；“由工厂部署”这一身份没有校验 | P1 → P0 | Phoenix 004；Peridot HAL-49；Blend BL-003 |
| SOR-66 | CAP-85 可执行引用：owner 合约持有所有引用它的合约的代码；tag 键会和调用者传入的存储键碰撞 | P0 / P1 | CAP-85；sdk executable_refs.rs |
| SOR-67 | 安全宏实际做得比看起来少：`#[has_role]` 不做认证、叠加的属性被丢掉、参数被忽略、只按类型名检查 Env、只延长 instance 的 TTL | P1 | OZ 0.1 H-01；OZ v0.3 H-01/L-02；LZ L-04 |
| SOR-68 | `#[contractimpl]` 里固有函数和 trait 函数同名，导出的是固有函数，绕过 trait 实现里的鉴权（GHSA-4chv） | P0 | GHSA-4chv |

### 3.4 存储与数据（`refs/items-storage.md`，含 SOR-18..26）

| ID | 标题 | 默认 | 来源 |
|---|---|---|---|
| SOR-69 | 逻辑上耦合的条目 TTL 不同步；覆盖写沿用旧的过期时间 | P2 → P1 | OZ v0.5 H-01；OZ v0.8 N-01；Matrixdock B1/B2；Reflector M-02 |
| SOR-70 | 同一个 key 的别名与延迟写回缓存：读出改完没写回、两份副本先后写回（后写赢）、提前 return 跳过写回（W3-95 在 Soroban 上的形态） | P1 → P0 | Blend fab3d3d、v2 e4ed914；Slender d0fc6ef；Blend OS ADV-00 |
| SOR-71 | `Map` 语义：按 key 排序且 key 唯一、不保留插入顺序；攻击者可以磨出排在最前或最后的地址；重复项被合并；`Symbol` 的长度和字符集限制 | P2 → P1 | Scaffold Registry 551（C）；Moonlight 1087 |
| SOR-72 | 解码随 SDK 版本变化：SDK 28 起宽松解码，影响参数和存储，不能靠解码失败来校验输入 | P2 → P1 | sdk `_migrating` v27→v28 |

### 3.5 数值与时间（`refs/items-math-time.md`，含 SOR-27..30）

| ID | 标题 | 默认 | 来源 |
|---|---|---|---|
| SOR-73 | 账本时间语义：一个账本内所有交易共享同一时间戳；按时间戳做的缓存在同一账本内过期；`elapsed == 0`；ledger 数与真实时间换算；CAP-88、CAP-70；验证者能把时间偏移几秒 | P1 | Blend v2 C4 M-11；CAP-88/70；Breakwater RollingCap |
| SOR-74 | 定点数与宽整数的坑：`ethnum::U256` 一定回绕；I256 的 MIN/-1；负的 i128 除法向零取整；i128 的 `checked_sub` 拦不住结果为负；`fixed_mul_floor/ceil` 用反；1e18 缩放时中间结果溢出 | P1 | Estrela HIGH-1；OctoLend A6；xycloans；Allbridge 600a5a9 |

### 3.6 错误、资源与跨合约（`refs/items-calls-resources.md`，含 SOR-31..38）

| ID | 标题 | 默认 | 来源 |
|---|---|---|---|
| SOR-75 | 循环以外的资源上限：足迹和读写条目数、单条目大小、事件大小、交易大小、内存、在循环里调用密码学宿主函数；每个用户的头寸数要有上限 | P1 | Blend BL-001；Slender C-3；Pyth 3.3；Axelar ADV-02；K2 已知问题 |
| SOR-76 | 资源和足迹被恶意干扰：攻击者改动状态，让受害者交易的足迹或预算失效；恶意被调方耗尽预算，使 `try_` 兜底失效 | P2 → P1（清算、keeper） | 平台 N8；error.rs |
| SOR-77 | 跨合约接口漂移：手写的 client trait 和对方实际接口不一致；`invoke_contract::<()>` 遇到有返回值的被调方会 trap | P1 | Axelar 2c48c5a、OS-AXT-ADV-01；Peridot HAL-15 |

### 3.7 代币、SAC 与经典资产层（`refs/items-tokens.md`，含 SOR-39..43）

| ID | 标题 | 默认 | 来源 |
|---|---|---|---|
| SOR-78 | SAC 的 `balance` 不等于可花余额：issuer 读出来是 `i64::MAX`，reserve 和挂单冻结的部分没有扣；XLM 打给新 G 账户时低于最低余额会 panic（CAP-73）；`trust()` 需要用户授权 | P2 → P1 | CAP-73；balance.rs |
| SOR-79 | issuer 有残留权限：没有完全锁定，剩余签名者仍能增发、冻结、追回；SAC admin 交接顺序；CAP-77 冻结条目作为信任假设 | P2 → P1 | stellar-dev-skill assets；Untangled 488；CAP-77 |
| SOR-80 | MuxedAddress 与 memo：mux id 在记账或事件里丢失；memo 没有被授权绑定；muxed 合约地址（CAP-84） | P2 | CAP-67/84；GHSA-3p8h、pm4j |
| SOR-81 | 地址类型和资产身份混淆：G 地址和 C 地址不分；该用 `executable()` 的地方用了 `exists()`；只编码 32 字节、丢掉类型标签；只按代码（code）识别资产，不看 SAC 地址或 issuer | P2 → P1 | LZ NC-02/08；Spectra M-02；Volta 3.1 |

### 3.8 预言机与价源（`refs/items-oracle-misc.md`，含 SOR-44..48）

| ID | 标题 | 默认 | 来源 |
|---|---|---|---|
| SOR-82 | 用 SDEX 或 Reflector 定价的抵押品没有上限、偏离保护或熔断；薄流动性资产被纳入抵押（W3-98 在 Soroban 上的形态） | P1 → P0 | YieldBlox 2026-02（约 $10M） |

### 3.9 密码学与 ZK（`refs/items-crypto-zk.md`）

| ID | 标题 | 默认 | 来源 |
|---|---|---|---|
| SOR-83 | BN254/BLS12-381：`Fr` 没有归约就做比较（GHSA-x2hw）；点不在曲线上或不在子群里 | P1 → P0 | GHSA-x2hw；OZ 8584761 |
| SOR-84 | ZK 验证器：公开输入的语义没有校验；没有 nullifier 集合；曲线和验证器不匹配；UltraHonk 只接受非 ZK 证明，会泄露私有输入；单人参与的可信设置 | P0 / P1 | stellar-dev-skill zk-proofs；common proto-zk-privacy |
| SOR-85 | Poseidon/Poseidon2：参数、填充、域分离；V1 碰撞（GHSA-g2p6）；它只是置换函数，不等于完整的哈希方案 | P1 | GHSA-g2p6；CAP-75 |
| SOR-86 | 消息或哈希编码不是单射：没有长度前缀或类型标签，多种消息共用同一种原像格式（应改用 contracttype 结构的 `to_xdr`） | P1 → P0 | Moonlight 1085；Hot Bridge 506/522 |
| SOR-87 | 手写签名方案的算法选择与 API 语义：`ed25519_verify` 和 `secp256r1_verify` 失败时 panic，不是返回 false；ML-DSA（CAP-87，P30）；secp256k1 要固定 v 的取值范围 | P2 | env.json；CAP-87 |
| SOR-88 | 跨链入站消息被拒后无法恢复：上游已经批准的消息被严格校验拒绝，又没有重试或退款路径 | P2 → P1（消息附带资金） | Axelar 6bcf034 |

## 4. common 新增（W3-95..98，只写链无关的原理）

| ID | 标题 | 默认 | 对应 SOR |
|---|---|---|---|
| W3-95 | 同一条记录读出两份，分别写回，后写覆盖前写（in==out、filler==user、from==to） | P1 → P0 | SOR-70 |
| W3-96 | 覆盖写替代了累加；余额、额度、配额用完后没有扣减 | P1 → P0 | — |
| W3-97 | 协议自己的地址被当作用户参数：对池子本身或 backstop 清算、接收方是合约自己、filler == user | P1 | SOR-81 |
| W3-98 | 薄流动性资产被纳入抵押或定价，没有上限、偏离保护或熔断（写之前先确认 W3-13/16 是否已覆盖；已覆盖就改为补充检查） | P1 → P0 | SOR-82 |

## 5. 补充检查（写进现有条目）

审计报告的 §4 表、博客研究的 S-1..S-23 和仓库研究的 §3 合计约 60 处，按条目归并后约 45 处。主要有：

- **鉴权与授权**：
  - SOR-01：配置类 setter 逐个查一遍；注释掉的 `require_auth`。
  - SOR-02：用调用者传入的 `sender` 去和 admin 比较。
  - SOR-03：无权限包装层（升级器、治理执行器）把第三方的授权逼成顶层条目。
  - SOR-04：只靠代币的授权来绑定数额。
  - SOR-05：路由用 allowance 拉款。
  - SOR-09：区分不同消息类型的域。
  - SOR-10：`authorize_as_current_contract` 的未用条目在同一帧里仍然有效。
- **初始化与升级**：
  - SOR-11：constructor 和 initialize 并存；工厂只负责 init 的假设。
  - SOR-14：链上无法校验 hash 是否已上传。
  - SOR-16：升级是即时的，让 timelock 形同虚设。
  - SOR-17：路由层的暂停保护不到池子；flash 入口漏检。
- **存储与 TTL**：
  - SOR-18/21：temporary 的 TTL 必须覆盖最长的业务窗口，过期时间要作为数据存下来。
  - SOR-22：参见 §2。
  - SOR-25：规范化之后作为 key 会碰撞。
- **数值**：
  - SOR-27：只有工作区根的 profile 生效；需要回绕时用显式的 `wrapping_*`。
  - SOR-28：金额用了 u32/u64；`len()-1`；除以零。
  - SOR-29：负的费率或分配参数。
  - SOR-30：费率在低精度资产上取整为 0。
- **调用与代币**：
  - SOR-32：参见 §2。
  - SOR-33：多个库包之间错误码冲突。
  - SOR-36：循环里某个市场 panic 会拖垮整个健康检查。
  - SOR-37/38：路由池子的白名单；中间结果按余额差核对；可升级的适配器和不可升级的消费方；flash receiver 必须 `require_auth`。
  - SOR-39：手续费收集方用自己的余额垫付。
  - SOR-40：clawback 把 vault 的余额清零。
  - SOR-41：自定义预言机的 decimals；1e9 精度基数。
  - SOR-42：参见 §2；`todo!()`；零金额转账 panic。
  - SOR-43：belief_price；多跳只用一个价格。
- **事件与依赖**：
  - SOR-46：`set_admin` 事件要同时带新旧值。
  - SOR-47：用分支名固定 git 依赖；没审计过的验证器作为非可选 feature 被链接进来。
- **common**：
  - W3-03/16：角色集中在同一个地址。
  - W3-22/23：gulp、donate、sync 路径。
  - W3-26：recipient 是合约自己。
  - W3-40/73：base reserve 防不了女巫；粉尘抵押。
  - W3-74/86：批量请求的不变量要在每一步都成立。
  - W3-77/78：治理的时间窗。
  - W3-88：跨链限流的语义两侧要一致。
  - W3-75：双边流程需要超时处理。

## 6. 协议页（`refs/proto-*.md`，只写 Soroban 实现细节，原理引用 common）

| 页 | 要点 |
|---|---|
| proto-lending | `submit(Vec<Request>)` 批量入口要和 flash 入口一致；每一步和最终状态都要满足不变量；Dutch 清算、坏账和利息拍卖；拍卖期间冻结用户操作；backstop、q4w 队列和排放；b/d 汇率的舍入方向；头寸数上限 |
| proto-amm | 路由的鉴权方式（`require_auth` + 直接转账）；pair 能被直接调用；TWAP 需要显式回绕；U256 不变量运算；放大系数边界；手续费舍入；按 token 读取 decimals；质押奖励卫星合约 |
| proto-oracle | SEP-40 消费方：新鲜度和 resolution、`None`、14 位小数、多源中位数、熔断；提供方：部分更新、交叉价格、TWAP 的时间戳选择（SOR-45） |
| proto-vault | 零份额和零资产的舍入、`max_*` 和实际行为一致、每条 mint 路径都检查上限、clawback 和冻结、策略汇报（只用 OZ vault 和公开资料，不碰 holdout） |
| proto-bridge | 同时校验来源链和来源地址；approve 和 execute 的幂等；返回 `Val`；事件大小；入站消息能恢复；限流放在 temporary 时要显式设 TTL；跨链地址格式（strkey 还是 hex） |
| proto-smart-wallet | 汇总 SOR-58..63；代付手续费和 relayer（SOR-54/56）；passkey-kit/OZ accounts 的实现差异 |
| proto-governance | 代币持有者能撤换理事会；升级提案受限；proposer 要认证；投票期不能为 0；quorum 用检查点；用 ledger 计时；instance 的 TTL |
| proto-rwa | SEP-8 审批服务；OZ RWA：合规 hook 要覆盖所有 mint、burn、recovery、transfer_from 路径，强制转账，部分冻结，身份登记；`authorized` 只在 transfer 上检查 |

## 7. 方法镜头的条目分配

- **授权树镜头**：SOR-01..10、15..17、49..63、64..68。
- **存储生命周期与精度镜头**：SOR-18..30、69..74。
- **原有 4 个视角**：
  - 资金与代币：SOR-36..43、78..82。
  - 升级与外部调用：SOR-11..14、31..35、47、75..77、83..88。

## 8. 规模

- SOR：48 → 88 条（新增 40 条，修正 13 条）。
- common：94 → 98 条。
- 协议页：Soroban 新增 8 页。
- 补充检查：约 45 处。

和 Q6 定的 80–90 条一致。

## 9. Changes made while writing (P2)

- W3-98 was not created: W3-13 already covers thin-liquidity collateral; the case is an "Also check" on W3-13, and SOR-82 points there. common has 97 items.
- SOR-12/13: the new code runs once the current contract function returns, so an upgrader contract can call `upgrade` then `migrate` in one root invocation (source: CAP-85, sdk `deploy.rs`); the plan's "separate invocation" wording was wrong.
- SOR-10: `authorize_as_current_contract` entries last only for the contract's next sub-call (auth.rs 1698-1722), not the whole frame.
- SOR-60: the current host rejects high-S signatures for both curves explicitly; duplicate `require_auth` on one address in a frame fails at simulation.
- SOR-83/85: `poseidon_permutation` reduces `U256` inputs mod p silently (new); BN254 G2 points are only checked inside `pairing_check`.
- `stellar contract build` is required from SDK 28 (not 30).
- Shared rules: severity.md (a stuck liquidation or shared health check is a solvency issue, not admin-recoverable liveness) and sec-audit Step 4 (check that "self-harm" cannot be the counterparty), from the baseline misses on bench soroban-3.
- Coverage matrix: [sec-web3-soroban-coverage.md](sec-web3-soroban-coverage.md).
