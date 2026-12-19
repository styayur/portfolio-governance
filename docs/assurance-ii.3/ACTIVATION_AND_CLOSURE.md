# Assurance II.3 · Activation & Closure

## 业务执行

|范围|实测|结论|
|---|---|---|
|OmniRoute-PS|[18](https://github.com/styayur/OmniRoute-PS/pull/18) 合并后 [PowerShell CI](https://github.com/styayur/OmniRoute-PS/actions/runs/50468632299) 成功，[独立任务](https://github.com/styayur/OmniRoute-PS/actions/runs/50468871570) 成功|专用 App 发起，核对摘要并封存回执|
|ripple|[20](https://github.com/styayur/ripple/pull/20) 合并后 [CI](https://github.com/styayur/ripple/actions/runs/50468763189) 成功|[独立任务](https://github.com/styayur/ripple/actions/runs/50469629295) 成功，回执已验证|
|codex-mode-switcher|[21](https://github.com/styayur/codex-mode-switcher/pull/21) 单独推广原生准入模板，[主分支测试](https://github.com/styayur/codex-mode-switcher/actions/runs/50467945332) 成功|保留 Pester、静态分析、构建验证及 CodeQL|
|Skimmer-Scraper|[130](https://github.com/styayur/Skimmer-Scraper/pull/130) 仅调整四个本地 tarball 的版本过滤。文件、锁和 tarball SHA-512 相符|两个必需检查与[合并后 CI](https://github.com/styayur/Skimmer-Scraper/actions/runs/50468952745) 通过。非必需 CodeQL 汇总为 neutral，提示四个配置未找到。托管 npm 仍失败|

整改 PR 由交互式施工按精确 HEAD 合并。Dependabot 父 PR 由仓库原生策略合并，两类均未计入中央 L3。未发起部署或发行。

### 真实托管更新器

[原故障](https://github.com/styayur/Skimmer-Scraper/actions/runs/49815705836) 指向本地依赖的注册表 404。新配置生效后，[Actions 更新器](https://github.com/styayur/Skimmer-Scraper/actions/runs/50468960039) 成功，[npm 更新器](https://github.com/styayur/Skimmer-Scraper/actions/runs/50468960152) 创建了 [分组更新](https://github.com/styayur/Skimmer-Scraper/pull/132)，仍对相同四个名称执行网络查询。故障没有关闭。未改为完全忽略依赖，防止影响安全修复。参见 [Dependabot 版本与安全更新区别](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/manage-your-dependency-security/controlling-dependencies-updated)。其他仓库的 npm 别名、Cargo unknown_error、安全版本冲突以及安装验收失败均不符合重跑条件。

[132 的原 CI](https://github.com/styayur/Skimmer-Scraper/actions/runs/50469223776) 阻止了许可证清单过期的构建。使用可信主分支生成器，仅以候选锁文件作为数据，复现原失败后两次生成并独立核验 125 个条目、32 个版本变化及 LF 归一化摘要。许可证表达式、路径及可选标志均未改变。[修复 133](https://github.com/styayur/Skimmer-Scraper/pull/133) 只修改 licenses/DEPENDENCIES.json，经 [CI](https://github.com/styayur/Skimmer-Scraper/actions/runs/50470671322) 与安全检查后合入固定的 Dependabot 分支，远端字节一致。[父 PR 新 CI](https://github.com/styayur/Skimmer-Scraper/actions/runs/50471675319) 全部成功，仓库原生自动合并在 1c2f4a4b6bc205dee761a0b0f6de5db9d33667f8 完成。主分支锁文件和许可证清单的字节再次匹配。未发现同提交 push CI，已按仓库入口启动[固定提交验证](https://github.com/styayur/Skimmer-Scraper/actions/runs/50472790936)。没有重跑或豁免原失败作业。属于人工协助修复。

## 调度与恢复边界

专用调度身份的注册、安装和临时令牌已分别实测。只安装于上表前两库，Actions 写、Metadata 读，无其他仓库或组织权限，无订阅事件。先使用仅元数据的令牌核对完整集合，再为单个目标签发短期令牌，使用后立即撤销。目标作业只有 Actions、Contents 只读，禁止接收 App 私钥、治理签名能力或账户凭据。

控制器每日 UTC 03:47 和 15:47 发现最新 push，核对当前 main 和执行器内容摘要，完成预占和回执后签发十分钟票据。独立工作流重新验证 App bot ID、签名、受众、仓库、事件、操作、有效期、尝试和 HEAD。控制器根据操作键查找唯一运行，核对实际发起者、分支、工作流、结论及作业摘要。未确认请求保留预占，后续轮询对账，不自动重发。两次独立调度回执均匹配。第三轮重复事件命中两次，未重新签发、派发或扣除预算。最新密文备份完成离线解密、回执及损坏校验。受运行队列延迟影响，签名到期时拒绝执行。

L1 每日 UTC 02:27、08:27、14:27、20:27 检查两库，已执行 Shadow 与 ARMED 轮询。只处理最近 24 小时内最新 main push，限定已审查 CI 文件和完整固定作业集合。唯一失败作业必须没有分配 Runner、没有执行步骤、具有来自 GitHub Actions 的唯一且完全匹配的托管接单失败注解。测试、代码、安全、许可证、权限或未知错误均拒绝。五分钟签名绑定预占、事件、任务及操作，受全局熔断与每天一次的共享预算约束。独立后续轮询只认可目标 App 发起的第二次尝试及同一 SHA，失败锁定，结果不明保持待确认。已有受控预算消耗未重置。尚无真实符合条件的自然重跑，标记 ACTIVE_WAITING_NATURAL_EVENT，恢复率及 MTTR 为 UNKNOWN。

## 权限与信任

|所有者任务|状态|
|---|---|
|保留 all 并核验公开令牌范围|COMPLETED_BY_CODEX|
|Administration Read-only|COMPLETED_WITH_OWNER_INTERACTION|
|Code scanning alerts Read-only|COMPLETED_WITH_OWNER_INTERACTION|
|Dependabot alerts Read-only|COMPLETED_WITH_OWNER_INTERACTION|
|专用 App 注册、安装、配置|COMPLETED_WITH_OWNER_INTERACTION|
|调度令牌和真实远端回执核验|COMPLETED_BY_CODEX|
|五条历史差异定向处置|BLOCKED_BY_TOOL|
|脱敏支持草稿|COMPLETED_BY_CODEX|
|独立根签名长期保管|PENDING_OWNER_ACTION|

所有者指定 Audit 继续使用 all 安装。工作流只给核准的 [42 个公开库](../../policy/observation-scope.json) 签发令牌，注册私钥的潜在权限仍覆盖安装集合。不得将短期令牌范围解释为安装隔离。Secret scanning 冻结。[权限边界变更](https://github.com/styayur/portfolio-governance/pull/84) 在签发前拒绝三项权限超出只读或 Secret scanning 获批。

|手动 Audit|注册与安装|拒读次数|公开清单|
|---|---|---|---|
|[初始](https://github.com/styayur/portfolio-governance/actions/runs/50467416816)|三项均无|283|42 个 ID 匹配|
|[Administration](https://github.com/styayur/portfolio-governance/actions/runs/50468875278)|Administration 只读|159|42 个 ID 匹配|
|[再次核验](https://github.com/styayur/portfolio-governance/actions/runs/50469776666)|同上|159|42 个 ID 匹配|
|[边界变更后](https://github.com/styayur/portfolio-governance/actions/runs/50470408971)|同上|159|42 个 ID 匹配|
|[Administration 复核](https://github.com/styayur/portfolio-governance/actions/runs/50471696860)|同上|159|42 个 ID 匹配|
|[Code scanning](https://github.com/styayur/portfolio-governance/actions/runs/50474136933)|Administration、Code scanning alerts 只读|79|42 个 ID 匹配|
|[Dependabot](https://github.com/styayur/portfolio-governance/actions/runs/50505777682)|Administration、Code scanning alerts、Dependabot alerts 只读|42|42 个 ID 匹配|

按 portfolio-inventory.denied 统计，拒读从 283 降到 159、79，再到 42，累计减少 241。剩余 42 次拒读对应冻结的 Secret scanning 读取。最新运行中 Administration、Code scanning alerts、Dependabot alerts 的注册与安装权限均为只读，Secret scanning 注册与安装均为无；安装选择仍为 all，有效令牌范围和公开清单均匹配。整体结论仍为 failure，证据 PARTIAL。318 条工作流记录中治理证据已验证 162、部分验证 139、不适用 17。Secret scanning 保持冻结。

42 库中，37 库的 Dependabot 告警读取成功，开放告警合计 0。其余 5 库没有可用计数：已归档的 TinySTT、TinyTTS 返回该接口不适用于归档库；gtk-rs-core、sherpa-onnx、three-mesh-bvh 三个 fork 返回未启用 Dependabot 告警。这些仓库未改动安全设置，不计入零告警结论。

36 库告警 API 返回成功，开放代码扫描告警合计 0。34 库取得当前提交分析，Skimmer-Scraper 和 petite-grace 的当前分析计数为 0。另 6 库没有可用告警计数。用所有者只读会话独立复查，已归档的 TinySTT、TinyTTS 返回未启用扫描，gtk-rs-core、mzkpi、sherpa-onnx、three-mesh-bvh 返回未找到分析。这些仓库不计入零告警结论。

调度 App 的单库只读令牌能看到有效检查来源，未能验证历史版本稳定，绕过字段不可见。令牌已撤销。所有者身份独立复核 ripple 规则 26763122，历史版本 57594811，配置摘要与 [II.2](../assurance-ii.2/L3_PRODUCTION_EVIDENCE.md) 相同。无开放候选，未配置所有者根签名，返回 DENY_NO_OWNER_GRANT。中央合并 0。无业务修复写身份，生产自主修复 PR 0。

自然 Projects [50457113012](https://github.com/styayur/portfolio-governance/actions/runs/50457113012) 成功。Watchdog、私有状态、恢复和独立调度尚无新增自然样本。Audit、Pilot 及两项 Cargo 最新自然记录未刷新。手动触发与配置变化触发均独立计数。历史差异仍须定向处置，脱敏草稿保留在受限环境。

|维度|状态|
|---|---|
|RUNTIME_HEALTH|AUTOMATION_DEGRADED|
|GOVERNANCE_EVIDENCE|PARTIAL|
|AUTONOMY_MATURITY|AUTONOMY_L2_SANDBOX_VERIFIED|
|SECURITY_POSTURE|PARTIAL|
