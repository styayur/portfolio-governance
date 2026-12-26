# Portfolio Governance

[English](README.md) · [仓库准入](docs/repository-admission.md) · [原生治理](docs/native-governance-lifecycle.md) · [运维](docs/automation.md) · [贡献指南](CONTRIBUTING.md) · [安全](SECURITY.md) · [MIT](LICENSE)

这里维护 [styayur](https://github.com/styayur) 公开仓库的治理策略、测试与审计工具。各产品自行负责 CI、安全检查、发布和部署。GitHub 规则集约束当前 PR 提交的必需检查。各仓库可按自身条件启用原生自动合并。工作流和权限变更由维护者审核。

## 日常维护

- 新仓库准入或更名时，核对[公开仓库清单](policy/observation-scope.json)中的名称和数字 ID。每周审计一次，每天检查运行时间、结果和制品是否有效。
- 每天将公开仓库的开放事项同步到受限的 Portfolio 看板。手动触发时留空摘要可预览变更。App 令牌仅覆盖已审核的公开仓库，写入看板使用独立凭据。
- 运行 `python -m pip install -r requirements-dev.txt` 和 `python -m pytest -q`。自检包含 Python、JavaScript 和 Actions 的 CodeQL 分析。Dependabot 维护工作流和 Python 依赖。

## 历史边界

Evidence Gate、强制 AI 审核、CodeForge 检查和中央自动修复实验均已退役。[归档工作流](evidence/retired/)、自动化目录和历次 Assurance 报告仅供追溯。私有状态、凭据及原始审计数据不得进入本仓库。
