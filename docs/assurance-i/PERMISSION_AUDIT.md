# 权限核查

[手动运行 49979588422](https://github.com/styayur/portfolio-governance/actions/runs/49979588422) 的 app-permissions.json 记录安装授权为 checks、issues、actions、contents、metadata、pull_requests 只读及 repository_projects 写。审计令牌只请求其中五项只读，排除 checks、项目写入。普通 CLI 调用安装列表返回 403，无法证明此后授权未变化。

完整审计的 39 库样本出现 265 次权限拒绝。仓库枚举、文件读取及校验可运行，完整安全和控制证据仍为 BLOCKED_MANUAL。以下仅申请 Read-only，先由所有者确认仍缺失。

|GitHub App 仓库权限|受影响字段|影响|
|---|---|---|
|Administration|protection 39、actions_permissions 39、codeql_default_setup 37|可读控制配置及规则，涉及治理细节|
|Code scanning alerts (security_events)|code_scanning、codeql_analyses 各 37|可见告警和扫描结果|
|Dependabot alerts (vulnerability_alerts)|dependabot 37|暴露依赖风险详情|
|Secret scanning alerts|secret_scanning 39|可能读取高度敏感的泄露内容|

所有者可在 GitHub Settings → Developer settings → GitHub Apps → 对应 App → Permissions & events 审阅。再到 Settings → Applications → Installed GitHub Apps → Configure 确认安装范围及变更。只选已授权的公开审计目标。Discussions 在本次错误表中为零，按需复核开启讨论的仓库，暂不申请。不要新增写权限。

**启用安全告警读取前必须先处理产物边界。** 原实现已去掉 secret 字段，但 raw-github.json 仍可能包含其他告警详情，公开产物不得包含原始告警、敏感字段或凭据。本 PR 将三类告警列表替换为统计，先验收脱敏结果再评估授权。不得以此报告作为直接扩权批准。

Pilot 使用独立的 github.token。改变 App 权限不会自动改变该身份。先在隔离环境验证只读 Administration 能否返回完整 bypass_actors，再单独审查试点身份及其两库范围。保留观察模式和所有准入检查。
