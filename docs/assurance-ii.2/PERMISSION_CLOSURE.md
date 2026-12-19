# 权限核验

[中央变更 82](https://github.com/styayur/portfolio-governance/pull/82) 上线后，[手动 Audit](https://github.com/styayur/portfolio-governance/actions/runs/50463124784) 实测 App JWT 注册、安装和短期令牌。工作流运行失败，已读取保留的脱敏产物。

|权限|注册 / 安装|实际结果|
|---|---|---|
|Administration|none / none|保护证据不全|
|Code scanning alerts|none / none|当前分析未取得|
|Dependabot alerts|none / none|告警未知|
|Secret scanning alerts|none / none|继续冻结|

安装为 all，核准集合检查 NOT_SELECTED。短期令牌 Effective scope MATCH，公开清单 MATCH。公开范围为 [42 个 ID](../../policy/observation-scope.json)。匹配结果不能证明安装已收窄。使用同一 portfolio-inventory.denied 口径，前值 283，现值 283，变化 0。314 条工作流记录中 297 条治理证据受限，17 条不适用。拒读数与工作流数口径不同。

所有者登录清单已集中交付。先限定 selected，再依次恢复表中前三项只读，每一步独立运行 Audit 并核验身份、范围、拒读、分析和告警字段。禁止管理写入。四个已知对象正文重新核验均未命中，历史差异仍有五条待定向清除，具体位置不公开。参见[历史处置](../assurance-ii.1/SECURITY_INCIDENT_CLOSURE.md)。
