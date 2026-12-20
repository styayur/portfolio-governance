# 残余风险登记

2026-12-20 UTC。按风险排序。当前复核点与逐库状态保存在 [AUTONOMY_STATUS.json](AUTONOMY_STATUS.json)。

|等级|风险与现状|控制措施及关闭条件|
|---|---|---|
|P0|Audit App 安装选择仍为 all。签发范围限制无法消除安装覆盖当前及未来仓库的风险|实测令牌为清单内 42 个公开 ID。保持发令前后核验、最小只读和 Secret scanning 冻结。选择范围无法持久保存时由所有者单独联系 Support|
|P0|[审计](https://github.com/styayur/portfolio-governance/actions/runs/50575844141) 为 PARTIAL，采集和健康观察均失败|保留原退出码。42 次主动冻结、0 次意外权限拒绝。Secret scanning 42 个未知。Dependabot 37 个可读零告警、5 个未知。代码扫描 36 个可读零告警、6 个未知|
|P0|当前提交扫描证据不足|Skimmer-Scraper、petite-grace 无当前分析。purqiek、wumen、zakruor 语言部分覆盖。developer-security-workspace、gitpad-plus、vextessera 有分析但完整判据未满足。gtk-rs-core、mzkpi、sherpa-onnx、three-mesh-bvh API 证据出错。TinySTT 和 TinyTTS 已归档，不适用|
|P1|[Pilot](https://github.com/styayur/portfolio-governance/actions/runs/50259172828) 两库规则绕过信息不完整|保留 PARTIAL 和失败结论。中央 L3 拒绝，无可信授权时不得替代签名。L2 无业务写身份|
|P1|[mzk](https://github.com/styayur/mzk/actions/runs/49435108316) 及 [developer-security-workspace](https://github.com/styayur/developer-security-workspace/actions/runs/49434956361) 托管 Cargo 报 unknown_error|每月 1、15 日 01:00 UTC 按目录和周期跟踪。下一周期从 2027-01-01 开始，24 小时无样本告警。dynamic 仅作候选，须核验触发原因、提交、尝试次数及日志|
|P1|另有 npm 更新器异常。local-context-engine、glyphibe 等历史别名查询出现 404，codeforge-engine、rhizomaybor 的更新失败也需按当前锁重验。fitimart 历史 minimatch 安全更新无法解析，复查开放告警为零|不能用零告警推断更新器恢复。编译器双版本、编辑器依赖与本地归档的来源不同，先验证工具链兼容性，保留安全更新。遇到当前可利用告警优先处置|
|P1|尚无符合条件的真实基础设施恢复，跨日新预算消费及第八代轮换未实证|等待自然事件，保留预占。账本与备份大小随历史增长，监视写入限制和代际连续性。独立检查日志自身停摆及告警送达|
|P3（低）|四个已脱敏对象的五条历史编辑仍存在。四条仅涉及普通私有仓库标识，另一条含无授权参数的运行链接及非敏感测试说明。未发现凭据值、个人隐私、保密源码、敏感业务数据或其他实质性安全风险|2026-12-20 所有者接受残余风险，状态为 `OWNER_ACCEPTED_RESIDUAL_RISK`。保留正文脱敏及[19 个附件、18 份日志的删除记录](../assurance-ii.1/SECURITY_INCIDENT_CLOSURE.md)。仅新证据显示实质性暴露时重开|

## 已复核的旧故障

[calligra](https://github.com/styayur/calligra/actions/runs/50288420425) 已按 /apps/web 更新，[gitpad-plus](https://github.com/styayur/gitpad-plus/actions/runs/50288704814) 已按 pnpm 根目录更新。两项后续托管运行成功。vextessera 的 [main 失败](https://github.com/styayur/vextessera/actions/runs/50454111700) 是原生 WebView 场景未完成。[后续标签运行](https://github.com/styayur/vextessera/actions/runs/50471255374) 成功，不能替代原 SHA。没有重发版本或重跑验收。
