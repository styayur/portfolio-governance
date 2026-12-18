# 运行验收索引

2026-12-18。初审和预检见 [台账](PR_MERGE_LEDGER.md)。[项目](PROJECT_SYNC_VERIFICATION.md)、[白名单](ARTIFACT_REDACTION_VERIFICATION.md)、[人工门禁](MANUAL_PERMISSION_GATE.md) 和 [Canary](CANARY_EVENT_EVIDENCE.md) 单独验收。未取得运行证据时保持 AUTOMATION_DEGRADED。

- Calligra 已核实 [主分支验证](https://github.com/styayur/calligra/actions/runs/50288410855)、[Pages](https://github.com/styayur/calligra/actions/runs/50288411045)、[Web](https://github.com/styayur/calligra/actions/runs/50288420425)、[API](https://github.com/styayur/calligra/actions/runs/50288420763) 与 [Actions 更新](https://github.com/styayur/calligra/actions/runs/50288420541)。
- GitPad Plus [CI](https://github.com/styayur/gitpad-plus/actions/runs/50288696586) 和 [根工作区](https://github.com/styayur/gitpad-plus/actions/runs/50288704814) 分开验收。
- mzk 和 developer-security-workspace 由既有本库工作流完成授权合并，未观察到普通 push CI，分别以 [mzk](https://github.com/styayur/mzk/actions/runs/50289233229) 和 [Tauri](https://github.com/styayur/developer-security-workspace/actions/runs/50289248778) 的主分支手动运行验收。不可替代托管 Cargo 更新器。
- 计划任务按每条 Cron、配置时区和类别独立验证。未知语法报告 UNKNOWN_SCHEDULE。policy/disabled-workflows.json 仅依据明确批准逐库逐路径维护，默认无例外。保留原 90 项缺证和 75 项退化历史。授权版本表保持空白，页面无独立批准版本时为 DEPLOYMENT_VERSION_UNVERIFIED。

按实际合并提交逐库执行正常 revert PR。禁止重置主分支。涉及 Pages 的回滚也需要独立发布授权。项目变更先查逐项回读，禁止批量覆盖或删除人工记录。最终运行状态按提交 SHA 查询，合并前报告不预填未来结果。
