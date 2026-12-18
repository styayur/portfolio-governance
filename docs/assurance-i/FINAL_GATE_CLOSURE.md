# 联合验收 · 2026-12-18

**AUTOMATION_DEGRADED**。本次复核沿用 [运行索引](RUNTIME_ACCEPTANCE.md)，最新计数见 [结构化记录](CLOSURE_EVIDENCE.json)。七个原始 PR 均合并，13/13 必需检查实际来源为 GitHub Actions 15368。原主分支 CI 为 7/7。Calligra、GitPad Plus 托管更新通过，两个 Cargo 仍待实测，ogleans 仅证实启用，Whinset 正向通过，中央仍缺完整证据。

## 真实运行

- [#74](https://github.com/styayur/portfolio-governance/pull/74) 合并为 82da0740177c03de3633451bcd636ddbd21985fe。[主分支 CI](https://github.com/styayur/portfolio-governance/actions/runs/50320614145) 通过。只读确认最多三次，不重发 mutation。分页连接延迟是可能解释，未证实缓存根因。
- Projects 手动 5/6 成功。50321437369 在目标集合变动期间阻断，尝试 0，无法从脱敏日志断定失败分支。50321596329 重规划后，[50321790968](https://github.com/styayur/portfolio-governance/actions/runs/50321790968) 新增、确认、读回各 1，保留 318。[复查](https://github.com/styayur/portfolio-governance/actions/runs/50321999492) 保留 319，变更 0。没有真实空字段，仅隔离模拟覆盖初始化和人工字段保护。
- [Whinset #38](https://github.com/styayur/whinset/pull/38) 仅 VALIDATION.md 注释。opened 后 50320864552 于 UTC 14:58:04 启用原生合并，两个必需检查均排队。50320864630 通过后 github-actions[bot] 于 15:00:52 合并为 8976970648b766c5dca860d0d2a2d1cce5be3a05。[Pages](https://github.com/styayur/whinset/actions/runs/50321552088) 成功，部署 8666377260。入口与部署源码及变更前字节一致。未对交互做完整回归，未观察到该 SHA 的独立 push PowerShell 运行。
- [生产记录](PRODUCTION_EVIDENCE.json) 覆盖 17 个 Pages 和 Unified Site。18/18 入口可达。Whinset 入口与授权部署一致，版本标签指向更早提交。Skimmer 的 sourceCommit、部署和 v0.17.0 一致，批准来源未知。其余 16 个版本未证实。建议在构建中加入提交、构建摘要和审批关联，禁止用 main 代替授权。

## 仍需门禁

[附件事件](SECURITY_ARTIFACT_INCIDENT.md) 已限制公开下载，源记录和外部副本未关闭。App 变更 0。50291504487 覆盖 42 库、313 项工作流、283 次拒绝。安装范围仍待确认。50291687591 使用独立 github.token 只读观察，中央和 trucli 的主分支 CI 通过，规则版本 57592422、57594788，均无法核实 bypass，准入 BLOCKED。

两项 Cargo 最新已见旧失败 49435108316、49434956361，不能用于判断修复后解析。北京时间 12 月 19 日 09:43、21 日 09:23、22 日 10:31 和 2027 年 1 月 1 日 09:00 分别验收 Projects、Audit、Pilot、Cargo。沿用现有调度。用 python scripts/review_windows.py 取只读快照，再核对实际事件、提交、日志、附件、回读和准入。未登记额外任务。

按关键效果统计，19 个附件移除、1 次专项中央合并、1 次项目新增、1 次原生合并及 1 次授权 Pages。未观测到额外生产操作或人工权限变更。候选策略未部署，见 [授权与回滚](AUTONOMOUS_OPERATIONS_POLICY.md) 和 [推广限制](CANARY_PROMOTION_PLAN.md)。独立复审未完成。
