# 受控自治上线报告 · 2026-12-19

**限定试点已运行，未全面启用。** 本轮重新枚举 42 个公开仓库、314 个注册工作流和主分支规则。初始开放 PR 分布于三个仓库。核对中央 #75–#78 及两个原生试点，保留上轮合并验收。新增两套独立私有环境，敏感资源名、身份详情、执行编号和原始异常均不进入本报告。

|维度|判定|依据|
|---|---|---|
|RUNTIME_HEALTH|AUTOMATION_DEGRADED|中央检查与项目只读规划通过，Audit 和 Pilot 仍失败|
|GOVERNANCE_EVIDENCE|PARTIAL|有效令牌范围修正，安全读取和 bypass 证据仍不足|
|AUTONOMY_MATURITY|AUTONOMY_L2_SANDBOX_VERIFIED|受控 L1 重跑一次，L2 创建一个真实隔离 Draft，中央 L3 合并为零|
|SECURITY_POSTURE|PARTIAL|当前公开源和定向日志已处置，历史编辑差异仍可访问，安装范围仍过宽|

## 实际能力

[托管状态](PERSISTENT_STATE_RUNTIME_EVIDENCE.md)已跨运行持久化，使用独立回执和受限备份。[恢复](L1_RECOVERY_EVIDENCE.md)与[修复](L2_REPAIR_EVIDENCE.md)均有真实平台结果。两项业务生产执行数仍为零。[合并](L3_MERGE_EVIDENCE.md)维持只读拒绝。详情见[矩阵](AUTONOMY_ACTIVATION_MATRIX.md)和[联合验收](FINAL_ACCEPTANCE.md)。

[中央 #79](https://github.com/styayur/portfolio-governance/pull/79) 收紧令牌后，安装本身仍为 all，工作流令牌按核准公开集合签发并回读成功。[中央 #80](https://github.com/styayur/portfolio-governance/pull/80) 单独报告规则绕过字段的可见性。[模板推广](ROLLOUT_LEDGER.md)只覆盖两库。无管理绕过、保护弱化、正式发行、标签、出版或新增生产部署。当前结论限本轮操作记录。

## 长期运行

受限状态工作流每六小时计划一次，记录四个中央任务最近自然事件、状态变化和运行成本样本。受控恢复由 workflow_run 驱动，定时任务负责补充观察和待决对账。相同状态不重复发出摘要警告。尚未验证平台故障时独立于 GitHub 的外部告警。

Projects 12 月 19 日 09:43 北京时间的窗口仍需确认真实事件。Watchdog、Audit、Pilot 下次计划窗口分别为 12 月 20 日 00:17、21 日 09:23、22 日 10:31。两个 Cargo 托管更新器仍只见修复前失败 49435108316 和 49434956361，已安排从 2027 年 1 月 1 日 09:00 起记录真实动态任务。手动 dispatch 与 schedule 分列，不重复触发生产动作。
