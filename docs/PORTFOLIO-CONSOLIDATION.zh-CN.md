# 公开治理整合验收

2026-12-26 UTC · **CONSOLIDATION_BLOCKED**

治理入口已统一。Project 同步已消化积压，兼容站已部署。仍有公开仓库 PR 被产品检查阻塞，定期审计的权限和健康检查未通过，两篇旧文章在目标站不可用。本文只列可公开的结果。受限资源的标识、工作流、回执、备份与恢复材料保存在访问受控的本地验收记录中。

## 范围与架构

核对了 46 个公开仓库的默认分支、工作流注册与调用、开放事项及生效规则。44 个未归档公开仓库的生效分支规则在两次采样间一致。9 个活跃公开仓库没有返回生效的规则集条目。未配置规则的仓库也纳入比较，规则不变不代表每个项目都已充分覆盖。

| 公开入口 | 基线 | 验收提交 | 职责 |
| --- | --- | --- | --- |
| [portfolio-governance](https://github.com/styayur/portfolio-governance) · MIT | [e59baf9](https://github.com/styayur/portfolio-governance/commit/e59baf99818602bb86b43b1edf27e2ffee73bdd7) | [c5bf1ac](https://github.com/styayur/portfolio-governance/commit/c5bf1ac0a64d4e31c4f018dc950a235d95be8ed5) | 准入、审计、看板、原生合并规范与治理测试 |
| [styayur.github.io](https://github.com/styayur/styayur.github.io) · GPL-3.0 | [037cee9](https://github.com/styayur/styayur.github.io/commit/037cee92bc43ca5e7f7a2cc6aa87bc5329720d6f) | [82a4de4](https://github.com/styayur/styayur.github.io/commit/82a4de49ab1da37542f8082ed021d88f4a8dfa1a) | main 根目录发布的 HTTPS 兼容入口，项目站独立部署 |

治理仓库原先同时包含旧门禁安装器、依赖试验和 PR 影子评估。现由[原生规则](native-governance-lifecycle.md)约束合并，各产品负责测试、安全与发布。[准入](repository-admission.md)时核对公开 ID 和名称。历史 Assurance 报告、automation 目录内的锁文件与模型只用于追溯和回归，不能据此启用旧任务。未移植私有代码、历史或测试夹具。

## 工作流处置

| 文件或服务 | 处置 | 验收依据 |
| --- | --- | --- |
| self-governance.yml | KEEP | PR、main 推送与手动自检，保留三类 CodeQL 分析和汇总检查 |
| portfolio-audit.yml | KEEP | 每周与手动只读采集，只上传白名单摘要 |
| project-sync.yml | SIMPLIFY | 每日同步。手动预览分批处理积压，每次最多 20 项和 20 个字段，手动写入前比对摘要，写后回读 |
| assurance-watchdog.yml | SIMPLIFY | 每日检查同步与审计的时效和制品，移除 PR 采样及 checks 和 pull-requests 读取权限 |
| 中央 native-automerge.yml | RETIRE | 仅观察两个仓库，旧[运行](https://github.com/styayur/portfolio-governance/actions/runs/51762670855)没有提案。原文件移至[历史证据](../evidence/retired/dependency-pilot.yml)，停止每周两次采样 |
| compatibility.yml | KEEP | 兼容路径、固定域、参数和无脚本回退。关闭检出凭据持久化 |
| Pages 的 native-automerge.yml | KEEP | 同仓 PR 元数据判断，不检出提议代码。敏感变更走维护者合并 |
| GitHub 托管的 Dependabot、依赖图、Pages、CodeQL | KEEP | 保留原生服务。文件名带 agentic 的两个在用产品扫描仍运行 CodeQL |
| 历史调用模板、Evidence Gate、AI 审核、CodeForge 门禁 | HISTORICAL | [只读记录](../evidence/retired/)。此前已停用的兼容站 Agentic 工作流保持停用 |

## 合并与验证

- 治理 [#92](https://github.com/styayur/portfolio-governance/pull/92) · [568e2a8](https://github.com/styayur/portfolio-governance/commit/568e2a86feb44018558c1d74b582f0594eb57c80) 修复三个更名（AnamaAura、cdswitch、compoto）和四个新增公开 ID，移除旧安装器与影子执行路径。[主线自检](https://github.com/styayur/portfolio-governance/actions/runs/51972982905)通过。
- 治理 [#93](https://github.com/styayur/portfolio-governance/pull/93) · [14255ff](https://github.com/styayur/portfolio-governance/commit/14255ff6a30d4757d8a82151e5cd330d57a55839) 处理积压。[初次预览](https://github.com/styayur/portfolio-governance/actions/runs/51972992967)因超限未写入。[第一批](https://github.com/styayur/portfolio-governance/actions/runs/51974650894)和[第二批](https://github.com/styayur/portfolio-governance/actions/runs/51975789454)共 29 次写入全部确认并回读。[复查](https://github.com/styayur/portfolio-governance/actions/runs/51976290339)没有剩余变更。
- 治理 [#94](https://github.com/styayur/portfolio-governance/pull/94) · [c5bf1ac](https://github.com/styayur/portfolio-governance/commit/c5bf1ac0a64d4e31c4f018dc950a235d95be8ed5) 退役中央试验，按 Skimmer 当前导入映射检查 8 个依赖包的来源、路径和 SHA-512。[自检](https://github.com/styayur/portfolio-governance/actions/runs/51975646923)和[监控](https://github.com/styayur/portfolio-governance/actions/runs/51975662910)通过。监控成功仅说明完成观察。
- Pages [#19](https://github.com/styayur/styayur.github.io/pull/19) · [deaf189](https://github.com/styayur/styayur.github.io/commit/deaf189823bc2c805daf6cd10f1ffd3003cde1eb) 增加回归断言。[#20](https://github.com/styayur/styayur.github.io/pull/20) 修复无脚本入口，已通过[主线验证](https://github.com/styayur/styayur.github.io/actions/runs/51974122463)、[代码扫描](https://github.com/styayur/styayur.github.io/actions/runs/51974121960)与[部署](https://github.com/styayur/styayur.github.io/actions/runs/51974121214)。

下游仅修正 AGENTS.md，逐项比对 PR 文件、提交与默认分支。保留所有产品测试及发布配置。

| 下游 PR | 提交 | 结果 |
| --- | --- | --- |
| [calligra #110](https://github.com/styayur/calligra/pull/110) | [baba54a](https://github.com/styayur/calligra/commit/baba54ae35c93ce41ff11a260cf1190064ca07f5) | [API 依赖安全与 Web 依赖审计失败](https://github.com/styayur/calligra/actions/runs/51972889105) |
| [cdswitch #25](https://github.com/styayur/cdswitch/pull/25) | [28063a8](https://github.com/styayur/cdswitch/commit/28063a8c7a5fdb8b2d03c27d827a9be7e0e26b75) | 已合并，[主线 CI 通过](https://github.com/styayur/cdswitch/actions/runs/51975414363) |
| [fitimart #73](https://github.com/styayur/fitimart/pull/73) | [298121a](https://github.com/styayur/fitimart/commit/298121afac81e2e03b52b60c382f43cd86e39a1d) | [购买测试的 .wallet-value 匹配两个元素](https://github.com/styayur/fitimart/actions/runs/51972959155) |
| [glyphibe #77](https://github.com/styayur/glyphibe/pull/77) | [43df263](https://github.com/styayur/glyphibe/commit/43df26371f7c48845b14ee89c43716f99718b9a5) | 已合并，[PR 重试通过](https://github.com/styayur/glyphibe/actions/runs/51972990518)，[主线手动验证](https://github.com/styayur/glyphibe/actions/runs/51976868688)的扩展联网测试未找到 helpers.py |
| [ipa-first-tts #25](https://github.com/styayur/ipa-first-tts/pull/25) | [4b0a33e](https://github.com/styayur/ipa-first-tts/commit/4b0a33e92e2738c8a0f951d558c1a0b942d53eac) | 已合并，[主线 CI 通过](https://github.com/styayur/ipa-first-tts/actions/runs/51975416614) |
| [musical-spinningtop #35](https://github.com/styayur/musical-spinningtop/pull/35) | [aafe379](https://github.com/styayur/musical-spinningtop/commit/aafe3790a365095d6fdb558918abac82600d224d) | 已合并，[主线 CI 通过](https://github.com/styayur/musical-spinningtop/actions/runs/51975424004) |
| [mzk #18](https://github.com/styayur/mzk/pull/18) | [6cc0527](https://github.com/styayur/mzk/commit/6cc0527d56744e8f3c13c88d9b0bf2e5cca0cba2) | 已合并，[主线 CI 通过](https://github.com/styayur/mzk/actions/runs/51975425805) |
| [Nickspeare #48](https://github.com/styayur/Nickspeare/pull/48) | [dd8a363](https://github.com/styayur/Nickspeare/commit/dd8a36323acf0d3a5f57932fd2eea39c05514c6d) | 已合并，产品 CI 不提供同提交手动入口 |
| [OmniRoute-PS #19](https://github.com/styayur/OmniRoute-PS/pull/19) | [73f0e29](https://github.com/styayur/OmniRoute-PS/commit/73f0e291be08a9480850e648b1efeadebbad265c) | 已合并，[主线 CI 通过](https://github.com/styayur/OmniRoute-PS/actions/runs/51975224976) |
| [ripple #21](https://github.com/styayur/ripple/pull/21) | [4cf6b3a](https://github.com/styayur/ripple/commit/4cf6b3a8e10765703764ee613e2dc44aa6c6229f) | 已合并，[主线 CI 通过](https://github.com/styayur/ripple/actions/runs/51975175706) |
| [terics #47](https://github.com/styayur/terics/pull/47) | [6fbfb5d](https://github.com/styayur/terics/commit/6fbfb5db016953ee46e21b32e43ad880cda5dcd8) | [工作台可见性和移动端触控测试失败](https://github.com/styayur/terics/actions/runs/51973210034) |
| [whinset #48](https://github.com/styayur/whinset/pull/48) | [27b710f](https://github.com/styayur/whinset/commit/27b710fa225d21b111ff57e7e71b2312e80507c3) | 已合并，[主线 CI 通过](https://github.com/styayur/whinset/actions/runs/51975432754) |
| [wutnet #22](https://github.com/styayur/wutnet/pull/22) | [9e65929](https://github.com/styayur/wutnet/commit/9e65929ebc58bbcf14c28d857c5de67858c4a916) | 已合并，产品 CI 不提供同提交手动入口 |

## 审计与安全边界

[首次恢复采集](https://github.com/styayur/portfolio-governance/actions/runs/51972988547)核对了公开 ID 和实际令牌范围，覆盖 46 库、337 条工作流记录。App 安装选择为 all，工作流令牌限定在已审核的公开仓库。管理、代码扫描及依赖告警在注册、安装和请求三层均为只读。密钥告警在三层均为 none，46 次拒绝均符合冻结策略。未把缺失结果计作零。

[第二次采集](https://github.com/styayur/portfolio-governance/actions/runs/51975656642)在退役后观察了 336 条记录，其中 144 条健康、110 条降级、57 条缺证、17 条不适用、8 条失败。三组特殊依赖源全部核验成功。CodeQL 覆盖判定为 30 成功、9 缺证、5 错误、2 不适用。冻结的 46 次拒绝仍然存在，工作流的采集和健康检查均失败。23 个 Pages 项目没有满足中央版本标记核验条件。下文的兼容站部署结论以 GitHub 部署记录和浏览器实测为依据。

本地用独立授权逐库读取开放密钥告警数量，46 库均为 0。Gitleaks 8.30.1 对两个公开入口的历史及变更扫描未检出凭据。保留 Secret Scanning、推送保护、Dependabot 和原生门禁。中央审计和同步任务限定 main，Project 写入使用独立凭据。没有提交原始日志、认证材料或未脱敏的清单。

## 匿名线上验证

Chrome 159 使用独立匿名上下文。下列记录区分初始文档、浏览器导航和目标站的 HTTP 响应。浏览器片段不进入服务器请求。

| 输入 | 实测行为 |
| --- | --- |
| / 与 /index.html | Pages 200，脚本导航至固定主站，主站 302 至 /zh/ 后 200 |
| /projects/ 与 /writing/ | Pages 404，404.html 在客户端保留路径，主站 301、302 后 /zh/ 返回 200 |
| /feed.xml | Pages 404，浏览器导航后主站同路径 200 |
| /writing/architecture-of-memory/ 与 /writing/garden-log-001/ | Pages 404 后浏览器已到主站同路径，目标仍 404。原文可用性未通过 |
| /calligraphy-studio/ | 200，脚本导航至 /calligra/ 200。无尾斜杠入口先收到 Pages 301 |
| 中文编码、保留字符、重复参数、外部 URL 参数与片段 | 路径按编码转发，参数和片段保留，未跳往参数指定的域。虚构路径在主站返回 404，无循环 |
| 禁用 JavaScript | 根与缺页经静态回退到主站，Calligra 入口保留可读说明、文档和演示链接 |
| /calligra/、/OPin/、/Jielliuq/ | 各自首响应 200，浏览器留在相应项目路径，正文可读 |

## 量化比较

按两处公开入口的 main 上已注册、可执行的自定义 YAML 计数，排除动态服务。脚本统计治理库 scripts 与 automation/scripts 中的 Python 和 CommonJS 文件。检查数按活跃公开仓库生效规则中的上下文条目计。

| 指标 | 前 | 后 | 变化 |
| --- | ---: | ---: | ---: |
| 活跃公开入口 / 归档公开入口 | 2 / 0 | 2 / 0 | 0 |
| 活跃自定义工作流 | 7 | 6 | −1 |
| 含定时触发的工作流 | 4 | 3 | −1 |
| 额外中央依赖观察机制 | 1 | 0 | −1 |
| 治理脚本 | 45 | 36 | −9 |
| 活跃产品直接调用中央可复用工作流 | 0 | 0 | 0 |
| 观察清单失配或缺失的公开 ID | 7 | 0 | −7 |
| 仍要求旧门禁的活跃产品指南 | 13 | 3 | −10 |
| 本地 pytest 用例 | 381 | 387 | +6 |
| 非中央仓库的 native-automerge 工作流 | 29 | 29 | 0 |
| 生效 Required Checks 条目 | 81 | 81 | 0 |

## 验收矩阵

| 编号 | 结果 | 依据 |
| --- | --- | --- |
| A01、A02、A03、A04、A05、A06 | PASS | 两个公开入口职责分离，试验停止，必要的受限恢复独立保留，未新增服务或仓库 |
| B01 | FAIL | 账户审计仍报告部分采集及健康检查失败 |
| B02 | PASS | 两批回读一致，复查无待同步项 |
| B03、B04、B05、B06 | PASS | 已在 10 个下游 PR 观察到原生合并，依赖策略未改，公开清单和令牌双重校验通过，保留任务已列明 |
| B07 | NOT_VERIFIED | 未见本次重复写入，无法证明所有外部调度均不存在重复 |
| C01、C02 | PASS | 公开仓库规则和检查条目一致，受限仓库规则 API 的平台限制单列于本地记录 |
| C03 | FAIL | 两处入口通过，账户仍有缺证或错误的扫描 |
| C04、C05、C06 | PASS | 差异及泄漏扫描未见新增公开敏感数据，App 授权未改 |
| C07 | PASS | 审计与同步只在 main 运行，元数据作业不检出 PR，CodeQL 使用无构建模式 |
| C08 | PASS | 归档前核对消费者和回执，保留恢复链并在线复核 |
| D01、D02 | PASS | 更名来源、Project 和受限恢复轮询已实际运行。未触发真实事故重试。审计完整性见 B01 |
| D03 | NOT_VERIFIED | 检查了可见工作流、自动化与本机计划任务，外部未接入调度无法穷举 |
| D04、D05 | PASS | 分支、证据与 Git 历史可追溯，独立恢复和完整性检查通过 |
| D06 | NOT_APPLICABLE | 没有跨仓样本迁移 |
| E01、E03、E04、E05、E06、E07 | PASS | 首页、演示、参数、独立项目、主站和部署 SHA 已实测 |
| E02 | FAIL | 两个文章路径的主站终点仍不可用 |
| F01 | BLOCKED | 产品原生检查仍阻止部分 PR 合并 |
| F02 | FAIL | 两处入口主线通过。glyphibe 手动验证的联网测试失败，Nickspeare 和 wutnet 缺少同提交的完整产品 CI |
| F03 | NOT_VERIFIED | 阻断项未全部消除，未证明所有失败均早于本轮 |
| F04、F05、F06 | PASS | 双语说明一致，脚本和定时任务减少，归档有依赖核查与恢复记录 |

## 收尾与回滚

1. 在各产品维护范围内解决表中失败检查，区分 glyphibe 的主线联网测试和其余三个未合并 PR，复核最新提交并按原规则合并。禁止跳过失败检查。本次使用逐提交差异检查与托管 CI 复核，未取得独立人工批准。两个公开入口的规则集均要求经 PR 合并，最低批准数为 0。
2. 维持密钥告警冻结，由所有者决定是否调整审计授权边界和相应的代码限制。核对缺失的默认分支扫描与失败任务，重新运行审计并检查制品。不得仅凭任务启动判定健康。
3. 由主站维护者核对两篇文章的公开去向。没有确认替代地址前保留原路径，不把缺页伪装成内容恢复。
4. 回滚时按受影响 PR 逆序提交 revert，经原规则与检查后合并。先核对当前公开 ID，避免恢复旧清单。Pages 回滚后比对部署 SHA 并重测上述路由。Project 已写入的事项先核对实际状态，不重放写入或批量删除。实验文件仅供取证，恢复 Git 历史不需要重启退役任务。
