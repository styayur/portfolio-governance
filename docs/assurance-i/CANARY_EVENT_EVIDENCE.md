# Canary 事件记录

[ogleans PR 运行](https://github.com/styayur/ogleans/actions/runs/50288444033) 和 whinset 的 Windows PowerShell 检查均已在日志确认执行八组 Python 回放。包括资格前后换头、OID 写失败、重试次数、关闭、草稿、已启用、作者、Fork、Dependabot、改名、分页、权限、目标变化及新 synchronize。命令断言限定 squash、auto 和 match-head-commit，不允许管理绕过。

首库 [main CI](https://github.com/styayur/ogleans/actions/runs/50289367422)。实际事件取自独立测试 PR 的 opened、ready_for_review 和 synchronize，要求逐个核对 SHA、enable 日志及最终状态。未观察到的竞态不作为真实复现。whinset 连接分支型 Pages，测试变更必须命中敏感路径拒绝条件并关闭，不合并到 main。未授权推广。
