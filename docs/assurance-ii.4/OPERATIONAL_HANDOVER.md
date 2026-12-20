# 常态运维移交 · Assurance II.4

2026-12-20 UTC。接续 [II.3](../assurance-ii.3/ACTIVATION_AND_CLOSURE.md)。运行责任归现有 GitHub Actions、仓库原生门禁和受限账本。本文和 [能力及逐库快照](AUTONOMY_STATUS.json) 是移交基线。后续以在线账本、工作流回执与审计制品为准。例外见[风险登记](RESIDUAL_RISK_REGISTER.md)与[所有者操作](OWNER_EXCEPTION_RUNBOOK.md)。

## 运行指标

|口径|结果|解释|
|---|---|---|
|已授权跨库执行|4/4，100%|12 月 19 日 UTC 账本内四次预占均有核验回执，包含受控运行。七次重复命中未重复消费。仅代表这一类授权工作|
|自然调度成功率|8/8，100%|12 月 19 日 UTC 实际出现且完成的 schedule 首次尝试。[Projects Sync](https://github.com/styayur/portfolio-governance/actions/runs/50457113012)、[Watchdog](https://github.com/styayur/portfolio-governance/actions/runs/50531906683) 各一，受限日志三、恢复轮询二、跨库观察一。未发生的调度不入分母|
|人工介入|上述样本人工重跑 0/8|许可证人工修复另计，II.3 #133、II.4 #138 各一次。本轮变更由人工授权施工，未计入自主修复。全组合人工介入率缺少统一分母|
|自然 L1 恢复|无合格事件|成功率和 MTTR 均为未知。空轮询和历史受控试验不算业务恢复|

上述自然样本不代表全组合健康。最近一次自然 [Audit](https://github.com/styayur/portfolio-governance/actions/runs/49326526372) 和 [Pilot](https://github.com/styayur/portfolio-governance/actions/runs/50259172828) 仍失败。没有为避免红灯改变门禁。

## 能力矩阵

|状态|证据边界|
|---|---|
|OBSERVE_ONLY|Pilot、两个 Cargo 更新器与权限漂移观察|
|SANDBOX_VERIFIED|L2 隔离修复已验证|
|PRODUCTION_ARMED|ripple、OmniRoute-PS 的 L1 和定时加密备份已启用|
|ACTIVE_WAITING_NATURAL_EVENT|首个合格恢复、新事件独立派发、下一日实际预算消费和第八代覆盖轮换|
|PRODUCTION_VERIFIED|Projects、Watchdog、受限日志、双库轮询、独立回执及仓库原生自动合并已有生产实证|
|BLOCKED|完整审计、Pilot 绕过证据、中央 L3、无写身份的生产 L2|
|NOT_APPLICABLE|已归档 TinySTT、TinyTTS 的当前代码扫描|

## 自动验收与处置

受限日志每天 UTC 00:11、06:11、12:11、18:11 观察，记录运行 ID、SHA、首次尝试、状态、预算余额依据与备份代际。状态变化产生 Actions 注解。日志只确认自身先前已完成的任务。恢复轮询在 02:27、08:27、14:27、20:27，独立观察在 03:47、15:47，加密备份在 04:21。时间是计划值，须允许平台排队。跨日复核见前日一次共享预算、四次观察和新日零消费。现有三代备份仍在填槽。12 月 20 日 04:50 UTC 新版日志首次自然运行成功，跨日预算核对通过。此记录独立于前一完整 UTC 日。

[审计修复 #88](https://github.com/styayur/portfolio-governance/pull/88) 通过 381 项本地测试及托管检查。[实测](https://github.com/styayur/portfolio-governance/actions/runs/50575844141) 确认 Administration、Code scanning alerts、Dependabot alerts 在注册、安装、请求中均为 read。Secret scanning 三处均为 none。只有三层证据齐全时才归为策略冻结。42 库中 28 库扫描证据完整、8 库缺证、4 库 API 错误、2 库不适用。318 个工作流观察中 118 健康、119 降级、57 无证、17 不适用、7 失败。该快照早于业务修复合并。

[local-context-engine #61](https://github.com/styayur/local-context-engine/pull/61) 沿用 ripple 的既有模板，合并后字节摘要一致。保留 Rust workspace、Desktop shell、原生安全检查与标签发布边界。此次选择已有自动合并且变更前无待合并候选的仓库。工作流自身经精确 HEAD 普通合并，中央 L3 执行次数为零。

## Skimmer-Scraper

[旧配置](https://github.com/styayur/Skimmer-Scraper/actions/runs/50468960152) 在解析阶段排除了四个本地 tarball，随后仍查询包名并返回 404。[第一版 #134](https://github.com/styayur/Skimmer-Scraper/pull/134) 改为私有工作区，原始包与锁一致，真实[更新器](https://github.com/styayur/Skimmer-Scraper/actions/runs/50579869366) 又把四个工作区路径当作注册表名称并返回 405。创建分组 PR 不代表更新成功。

[第二版 #136](https://github.com/styayur/Skimmer-Scraper/pull/136) 在 a97daff9 改用 Node 包内 imports。三代 Jielliuq 和 V2Wpro stream 保留原始 tarball 与 SHA-512，通过安装脚本校验名称、来源、许可证、版本、导出映射和外部依赖。注册表锁保留 118 项，三份嵌套的 three-mesh-bvh 0.10.0 合并到根 0.10.1。许可证清单分别绑定锁与归档清单摘要，共 122 项。没有忽略本地依赖名或关闭安全更新。

本地安装与独立目录离线 npm ci、完整依赖树、构建、npm audit、类型检查、429 项单测、23 项发行测试和 5 项 Chromium 回归通过。原有单测跳过 1 项。托管 [CI](https://github.com/styayur/Skimmer-Scraper/actions/runs/50580779352) 十个 Chromium 分片及[安全检查](https://github.com/styayur/Skimmer-Scraper/actions/runs/50580779320) 成功。CodeQL 汇总 neutral 提示四项配置缺失，仍计为缺证。不作真机性能结论。

[常规更新](https://github.com/styayur/Skimmer-Scraper/actions/runs/50581805255) 识别已有分组，未发出注册表请求。[分组复核](https://github.com/styayur/Skimmer-Scraper/actions/runs/50581806172) 有 145 次注册表 GET，内部名称命中为零。两次均成功，属配置变化触发。机器人关闭 #135 并创建 [#137](https://github.com/styayur/Skimmer-Scraper/pull/137)。其新锁触发清单过期，使用可信生成器复现后提出[单文件修复 #138](https://github.com/styayur/Skimmer-Scraper/pull/138)。19 个版本变化，路径、许可证、可选标志与原始归档摘要不变。

旧模板在子 PR 检查完成前将 #138 合入机器人分支。子 PR [CI](https://github.com/styayur/Skimmer-Scraper/actions/runs/50582085520) 最终成功。父 PR 新提交触发三项 action_required，逐字节核对后人工批准执行。[父 CI](https://github.com/styayur/Skimmer-Scraper/actions/runs/50582262339) 和[安全检查](https://github.com/styayur/Skimmer-Scraper/actions/runs/50582262283) 成功，原生自动合并得到 71f2a4a8，锁和清单均与候选一致。该案例计为人工协助与原生合并，不计入自主 L2 或中央 L3。

[主分支固定提交验证](https://github.com/styayur/Skimmer-Scraper/actions/runs/50583858852) 成功。针对子 PR 过早合并，[#139](https://github.com/styayur/Skimmer-Scraper/pull/139) 将自动合并限定为受保护 main，工作流自身仍须普通合并。经 [CI](https://github.com/styayur/Skimmer-Scraper/actions/runs/50583796390) 与[安全检查](https://github.com/styayur/Skimmer-Scraper/actions/runs/50583796368) 后合入 588611a7。线上模板摘要与 ripple 一致。后续锁文件变化仍需要独立清单验收。

## 移交边界

Assurance II 系列工程已结束。五条历史编辑的低风险已由所有者接受，其余例外和轮换由常态运维接管。只有重大治理故障、长期自治失效或明确的新能力需求才重启 Assurance 工程。
