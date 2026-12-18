# 自治启用报告 · 2026-12-19

**AUTOMATION_DEGRADED** · **AUTONOMY_OBSERVE_ONLY**。新增长期写入覆盖率 0/2。[能力矩阵](AUTONOMY_CAPABILITY_MATRIX.md)与[验收结论](FINAL_ACCEPTANCE.md)区分真实运行、隔离验证和未知项。

## 实际效果

复核原七项整改及 #74 均已合并。[#75](https://github.com/styayur/portfolio-governance/pull/75) 经静态策略审查和专项源码复核，以精确 HEAD 411f2c4 正常 squash 到 b872952。六项检查通过，主分支 [50336689268](https://github.com/styayur/portfolio-governance/actions/runs/50336689268) 成功。恢复只接受同一受信任作业、当前提交和故障后的已验证重跑。普通审计不提供这些完整证明，不能自动关单。

中央每日 16:17 UTC 的 Assurance watchdog 已注册，[手动运行](https://github.com/styayur/portfolio-governance/actions/runs/50336731846)识别历史 Audit 缺证和 Pilot 降级。它与主审计分开调度，仍共用 Actions 故障域。其余存储、权限、预算、隐私等信号仅有隔离判定逻辑。通知去重仅隔离验证，未发外部消息或创建 Issue。原生合并试点和首批推广见[分批记录](TEMPLATE_PROMOTION_LEDGER.md)。

|本轮生产指标|数量|
|---|---|
|中央 L1 / L2 / L3 实际执行|0 / 0 / 0|
|自动恢复成功 / 失败|0 / 0|
|自动修复 PR / 中央自主合并|0 / 0|
|新增原生自动合并|1，ogleans #53|
|观察到的所有者临时介入 / 真实持久熔断|0 / 0|
|本轮未经授权操作|0，限本次操作记录|

人工授权仍为部署受限状态与写身份的前置条件。缺证拒绝不算真实熔断。没有恢复样本，成功率及 MTTR 不可计算。无新增生产部署、发行、标签或出版。18 个公开入口内容 SHA-256 与继承基线相同，不能证明全部生产版本授权。

## 调度与运行证据

|中央工作流|最近自然事件|合并后手动事件|下一计划时间，北京|
|---|---|---|---|
|Projects|50246088290 成功|50336741379 只读保留 319，尝试 0|12 月 19 日 09:43|
|Audit|49326526372 失败|50336721838 部分证据|12 月 21 日 09:23|
|Pilot|50259172828 失败|50336752713 两库 bypass 缺证|12 月 22 日 10:31|
|Watchdog|尚无|50336731846 成功并警告|12 月 20 日 00:17|

继承 Projects 50321790968 的新增与读回，不重复写。Cargo 自然窗口为 2027 年 1 月 1 日 09:00，mzk 49435108316 和 developer-security-workspace 49434956361 均早于修复。计划时间不保证实际启动时间。

## 成本样本

[统计脚本](../../scripts/assurance_cost.py) 对中央、ogleans、Whinset、GitPad Plus 四库按创建时间抽取 2026-12-18 16:11–16:35 UTC 的全部运行。22 次运行、22 次尝试、重跑占比 0%，已结束作业累计 3,773 秒，17 个附件共 108,762,737 字节。本次统计自身用 48 次 REST 读取。并行作业时长可叠加，非账单分钟。此窗口不覆盖后续主分支验收。没有生产状态存储开销，账户全部 API 请求与实际货币成本未知。

## 复验

[第二次看门狗手动运行](https://github.com/styayur/portfolio-governance/actions/runs/50340718547) 在中央 #78 开放期间产出一项真实影子拒绝，缺少有效范围、检查来源、预算、授权、持久锁等证据。eligible 和 execute 均为 false。它没有推断运行时权限或绕过原生审查。GitPad Plus 首批推广合并后的主分支检查通过，仍停止后续扩展。

本轮由交互会话执行的专项变更包括一处获授权的正文脱敏、中央加固与范围核验、试点文档 PR 和首批模板推广。它们不计入无人值守写入。377 项本地测试通过。Windows 环境另装 tzdata 补充 UTC 时区库，未修改项目依赖。

[真实安装范围探针](https://github.com/styayur/portfolio-governance/actions/runs/50339782526) 返回 MISMATCH，须先完成[安装边界核对](SECURITY_AND_PERMISSION_BOUNDARY.md)。四项新增只读权限均未获得，Pilot 仍使用独立工作流身份。
