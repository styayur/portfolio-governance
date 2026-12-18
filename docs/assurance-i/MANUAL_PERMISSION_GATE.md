# 人工权限门禁

请账户所有者在 Settings → Applications → Installed GitHub Apps 中核对由 PORTFOLIO_APP_CLIENT_ID 指定的中央安装，先确认 App 与公开仓库范围，再在开发者设置审查下列最小读取能力。未经批准不得调整。安装详情不可由普通 OAuth 身份替代。当前安装历史证据和逐项拒绝次数见 [权限审计](PERMISSION_AUDIT.md)。

|候选只读能力|受阻 GET API|风险|
|---|---|---|
|Administration|branches/{branch}/protection、actions/permissions、code-scanning/default-setup|可读治理配置|
|Code scanning alerts|code-scanning/alerts、code-scanning/analyses|暴露扫描结果|
|Dependabot alerts|dependabot/alerts|暴露漏洞与组件信息|
|Secret scanning alerts|secret-scanning/alerts|原始响应可能含凭据|

可先仅审批 Administration 验证控制面，其余逐项按实际拒绝批准。首选只覆盖当前授权公开库，不扩大安装范围，不申请写入或 Discussions。脱敏测试见 [公开产物验收](ARTIFACT_REDACTION_VERIFICATION.md)。授权后用现有工作流重新手动收集，再与下一次真实定时触发比较，核对拒绝数、HEAD、分析数、覆盖数量及产物字段。任何缺口保留 PARTIAL 或 BLOCKED。Pilot 的 github.token 仍须单独评估 bypass_actors，禁止借用账户身份替代。

当前仓库 App 客户端变量与既有注册证据相符，对应 styayur-portfolio-governor-actions。安装权限以每次受信任工作流读到的 installation.permissions 为准。

[候选实际安装读取](https://github.com/styayur/portfolio-governance/actions/runs/50289900297) 显示上表四项均为 none，当前样本 42 个公开仓库，283 次权限拒绝。请所有者按表逐项决定只读范围。公开报告不列出排除对象或任何告警内容。
