# Portfolio Governance

维护 [styayur](https://github.com/styayur) 公开仓库的策略、审计工具和 CI 检查。

[English](README.md) · [仓库接入](docs/repository-admission.md) · [文档规范](docs/documentation.md) · [自动化](docs/automation.md) · [贡献指南](CONTRIBUTING.md)

## 合并规则

`ACTIVE` 与 `LOW_ACTIVITY` 采用相同的[维护规则](docs/native-governance-lifecycle.md)。各仓库自行运行 CI，并由 GitHub 规则集约束合并。符合条件的所有者变更以及 Dependabot 补丁和次版本更新可使用原生自动合并。工作流、CODEOWNERS 和 Dependabot 配置变更需由维护者合并。本仓库在 `self-governance.yml` 中运行 CodeQL。

## 审计记录

维护者可通过 GitHub Projects 访问受限的 Styayur Portfolio 看板。公开清单排除私有项目。工作流在 `evidence/` 下生成证据，状态包括 `PASS`、`FAIL`、`BLOCKED`、`NOT_APPLICABLE` 和 `NOT_VERIFIED`。评分不能覆盖安全阻塞、证据缺失、平台不可用、付费服务未授权或实测失败。

[旧版 Evidence Gate](evidence/retired/reusable-portfolio-gate.yml) 仅供解读历史记录。保留原生检查和历史证据，不要恢复旧版门禁、强制模型审核或 CodeForge 自动化依赖。

[安全报告](SECURITY.md) · [MIT 许可](LICENSE)
