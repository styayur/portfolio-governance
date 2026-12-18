# 运行验收索引

2026-12-18。初审和预检见 [台账](PR_MERGE_LEDGER.md)。[项目](PROJECT_SYNC_VERIFICATION.md)、[白名单](ARTIFACT_REDACTION_VERIFICATION.md)、[人工门禁](MANUAL_PERMISSION_GATE.md) 和 [Canary](CANARY_EVENT_EVIDENCE.md) 单独验收。未取得运行证据时保持 AUTOMATION_DEGRADED。

- Calligra 已核实 [主分支验证](https://github.com/styayur/calligra/actions/runs/50288410855)、[Pages](https://github.com/styayur/calligra/actions/runs/50288411045)、[Web](https://github.com/styayur/calligra/actions/runs/50288420425)、[API](https://github.com/styayur/calligra/actions/runs/50288420763) 与 [Actions 更新](https://github.com/styayur/calligra/actions/runs/50288420541)。
- GitPad Plus [CI](https://github.com/styayur/gitpad-plus/actions/runs/50288696586) 和 [根工作区](https://github.com/styayur/gitpad-plus/actions/runs/50288704814) 分开验收。
- mzk 和 developer-security-workspace 由既有本库工作流完成授权合并，未观察到普通 push CI，分别以 [mzk](https://github.com/styayur/mzk/actions/runs/50289233229) 和 [Tauri](https://github.com/styayur/developer-security-workspace/actions/runs/50289248778) 的主分支手动运行验收。不可替代托管 Cargo 更新器。
- 计划任务按每条 Cron、配置时区和类别独立验证。未知语法报告 UNKNOWN_SCHEDULE。policy/disabled-workflows.json 仅依据明确批准逐库逐路径维护，默认无例外。保留原 90 项缺证和 75 项退化历史。授权版本表保持空白，页面无独立批准版本时为 DEPLOYMENT_VERSION_UNVERIFIED。

按实际合并提交逐库执行正常 revert PR。禁止重置主分支。涉及 Pages 的回滚也需要独立发布授权。项目变更先查逐项回读，禁止批量覆盖或删除人工记录。最终运行状态按提交 SHA 查询，合并前报告不预填未来结果。

## 主分支核验

四个 A 批次和两个 B 批次均已合并并通过主分支 CI。GitPad Plus 的根 pnpm、NuGet 和 GitHub Actions 托管任务均成功。Calligra 三个保留目标均成功，已下载两库六份日志。mzk 和 developer-security-workspace 的 cargo metadata --locked、换行与 TOML 验证通过，另已核实 [GLib](https://github.com/styayur/developer-security-workspace/actions/runs/50289272650)、[安全检查](https://github.com/styayur/developer-security-workspace/actions/runs/50289260791)。未观察到新提交上的托管 Cargo 更新，保持 HOSTED_UPDATER_PENDING。原计划每月 1 日和 15 日新加坡时间 09:00，下个窗口 2027-01-01 09:00。可由管理员在 Insights → Dependency graph → Dependabot 对指定 manifest 选择 Check for updates。

17 个 Pages 入口及 Unified Site 共 18 个浏览器上下文均返回 200 并显示正文。16 个加载外部静态资源，7 个验证页内导航。无生产版本标识与独立批准的完整对照。仅 Calligra 和 [whinset](https://github.com/styayur/whinset/actions/runs/50290109193) 发生所有者明确授权的合并部署。

真实定时验收尚未覆盖本轮新版本。UTC 计划分别为 Projects 每日 01:43（下次 12 月 19 日）、Portfolio Audit 每周一 01:23（12 月 21 日）、Pilot 周二和周五 02:31（12 月 22 日）。核验实际 schedule、当前提交、产物、权限拒绝、同步写入回读和试点准入。调度延迟按相邻间隔一半与六小时的较小值判断，窗口内的手动运行不替代计划任务。

中央候选手动审计如实记录 PARTIAL，283 次拒绝，白名单导出和上传成功。工作流健康因控制面权限缺口、未证实版本等保持非零退出。此项不等同于治理自检失败，不能据此判定恢复。保持 AUTOMATION_DEGRADED。

后续结果见 [自主运行验收](FINAL_GATE_CLOSURE.md)，后续记录优先。
