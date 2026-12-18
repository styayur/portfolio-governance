# 安全和权限边界

[中央 Audit](https://github.com/styayur/portfolio-governance/actions/runs/50336721838) 实际安装读权限中 Administration、Code scanning、Dependabot、Secret scanning 仍全部缺失。283 次读取被拒，42 库的当前分析数量未知。不能从单个 PR CodeQL 结果推断账户覆盖。公开输出六文件及新日志的目标模式检查无命中。旧源仍有残余风险，保全和处置位置仅私下交付，不得宣称缓存或下载已撤回。

按[权限门禁](../assurance-i/MANUAL_PERMISSION_GATE.md)逐项核对安装，先 Administration，再 Code scanning 和 Dependabot。每次由真实工作流核对范围、拒绝数、证据和输出。Secret scanning 继续冻结。Pilot 使用独立 github.token，不得借用账户身份补写结论。

生产写入前须批准专用受限存储及独立安装。状态服务仅获单库 Contents 写权限，重试服务仅获选定验证库 Actions 写权限，修复服务仅获沙箱 Contents 与 Pull requests 写权限。禁止管理写、工作流写、账户范围 PAT、修改保护或自行解锁。启用任何合并前另行核验规则和独立审核。当前没有新身份。
