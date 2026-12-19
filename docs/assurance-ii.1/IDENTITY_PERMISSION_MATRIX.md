# 执行身份及权限

|角色|真实身份与范围|证据与限制|
|---|---|---|
|Audit Reader|原有安装的短期令牌，限定[核准的公开 ID](../../policy/observation-scope.json)|[实测](https://github.com/styayur/portfolio-governance/actions/runs/50450474967)安装为 all，签发后精确匹配 42 库，283 次拒绝。42 库当前 CodeQL 分析数量未知|
|State Writer|专用私有库每作业 GITHUB_TOKEN，Contents 写，Actions、Checks、Issues 读|仅单库。独立回执作业只有 Contents 读和 Issues 写|
|Recovery Executor|受控验证库单作业 GITHUB_TOKEN，Actions 写，Contents、Issues、Checks 读|仅失败任务重跑路径。平台的 Actions 写权限比单一接口更宽|
|Repair Executor|独立私有试点。分支作业 Contents 写，测试作业 Contents 读，Draft 作业 Pull requests 写及 Contents 读|读回作业无写权限。测试后关闭创建与批准开关|
|Merge Controller|只读 Watchdog 与独立 Pilot|无新合并令牌，无管理写，无法获取绕过名单时拒绝|

依据托管作业启动权限及实际 API 结果。各 GITHUB_TOKEN 都有元数据读取权，按作业隔离，底层同属 GitHub Actions，未宣称五个独立注册的 App。没有逐项破坏性越权试验。原安装授权范围仍比工作流令牌宽，必须由所有者在管理页改为选定仓库。禁止向执行器分发账户 PAT、审核私钥或管理权限。

[Projects 手动只读运行](https://github.com/styayur/portfolio-governance/actions/runs/50450478953)确认相同的精确范围，保留 319 项，写入 0 次。先按 ID 核对安装，再顺序批准 Administration、Code scanning alerts、Dependabot alerts 的只读权限。每步均须用实际 Audit 回读。Secret scanning 继续冻结。
