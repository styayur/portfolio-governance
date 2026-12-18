# 根因和证据

## 中央治理

[审计](https://github.com/styayur/portfolio-governance/actions/runs/49979588422) 的 39 份 CodeQL 当前提交分析均不可得。错误集中在权限，未见该样本限流或分页错误。REST 集合校验总数及重复 ID，归档例外只适用于明确停用或不适用。讨论仅采最近 20 条及前 50 个分类。历史样本不是最新账户枚举。校验和上传成功不消除 PARTIAL。

[真实定时 Pilot JSON](https://github.com/styayur/portfolio-governance/actions/runs/50259172828/artifacts/17208219960) 中两库 main_ci 均 PASS。复审 HEAD、规则内容及版本一致，中央 57592422，trucli 57594788。账户身份读到空 bypass_actors，运行身份 actors_visible=false、no_bypass=null。observe_repository 因 live_bypass_visibility_incomplete 置 PARTIAL 和 admission_status=BLOCKED。零候选正常，不能证明无绕过。HOLD_ONLY 要求有候选且全部属于明确拒绝类别。中央 test、security CodeQL 及 trucli Windows checks、Dependency audit 等检查来源为 GitHub Actions 15368。保留独立的检查来源及规则版本约束。

## 原生合并

[Skimmer #124](https://github.com/styayur/Skimmer-Scraper/actions/runs/50030013314)、[ogleans #49](https://github.com/styayur/ogleans/actions/runs/50097188608)、[whinset #35](https://github.com/styayur/whinset/actions/runs/50098103489) 的日志均出现 expected head oid 不匹配。旧文件资格和事件 SHA 在写前未绑定到同一快照。无法判定具体推送者。30 个活跃同名文件中 28 个同模板，glyphibe 有发行前缀限制，中央为观察器。两个 Canary 保留原作者、文件及版本门禁，检查重命名和分页总数。写前再次读取状态，旧 SHA 退出，新 synchronize 全量重评。只对明确竞态有限重试，权限错误失败。并发组仍按 PR 串行。

## 依赖更新

|证据|根因及处置|
|---|---|
|[Skimmer](https://github.com/styayur/Skimmer-Scraper/actions/runs/49815705836)|jielliuq、aperture、continuity 和 v2w-stream 均为 file:vendor 压缩包，registry_error。实测四份锁定路径和 SHA-512 一致。|
|[local-context-engine](https://github.com/styayur/local-context-engine/actions/runs/49434958155)|native 是 TypeScript 7.0.2 的别名，old 由 typescript6 引入并锁定 6.0.3。向别名发起注册表请求失败。|
|[rhizomaybor](https://github.com/styayur/rhizomaybor/actions/runs/50030193500)|@muyajs/core 工作区链接 vendor/muya-core，版本 0.2.0-security.1。注册表请求路径返回 405。|
|[Fitimart](https://github.com/styayur/fitimart/actions/runs/49438459565)|当时可解析上限 11.0.8，最低修复 11.0.10。当前 typescript-estree 的 override 和锁定版本 11.0.12，另有 3.1.5 分支。开放 Dependabot 告警为零，未重跑更新器。|
|[calligra](https://github.com/styayur/calligra/actions/runs/49434956046)|路径已不存在，移除该条目。|
|[gitpad-plus SDK](https://github.com/styayur/gitpad-plus/actions/runs/49435107800) 和 [插件](https://github.com/styayur/gitpad-plus/actions/runs/49435107775)|pnpm 拒绝从工作区子目录更新，保留根配置，两个 importer 都在根锁中。|
|[mzk](https://github.com/styayur/mzk/actions/runs/49435108316) 和 [developer-security-workspace](https://github.com/styayur/developer-security-workspace/actions/runs/49434956361)|注册表可访问，更新器在验证 anyhow、blake3 等包时失败。两份 CRLF 锁文件不匹配 [上游 LF 正则](https://github.com/dependabot/dependabot-core/blob/40e4b064e277b0666084d091e644b3e100cb21c0/cargo/lib/dependabot/cargo/file_updater/lockfile_updater.rb)。仅规范换行，待托管更新器证实。|
|[CodeForge Monaco](https://github.com/styayur/codeforge-engine/actions/runs/49994430110)|0.57.0 绑定清理器补丁。单独升级会使补丁失效，保持阻塞。更新须重做补丁、锁文件及 XSS 回归。|

每周由 styayur 复核 special-sources.json 和上游发布。Skimmer 分别核对 Jielliuq、V2Wpro 对应版本和来源，重新生成压缩包并核对摘要。TypeScript 核对实际包和两套工具链，执行 check:toolchain。Muya 核对上游差异、本地安全补丁及 typecheck。每次以独立 PR 提交来源、锁和原生测试。中央只核验一致性，不能证明上游已无漏洞。保持 registry_error 可见，不发布内部组件或添加忽略。

## 其他历史失败

[CodeForge 扫描](https://github.com/styayur/codeforge-engine/actions/runs/50088605896) 为三个提交对象误报，已由 #100 处理。[Nickspeare](https://github.com/styayur/Nickspeare/actions/runs/42497318254) 当时 gh 缺 GH_TOKEN。[petite-grace](https://github.com/styayur/petite-grace/actions/runs/43198320879) 的 Agent 退出 1，日志不能证明服务端根因。后两项未匹配当前注册工作流，未恢复旧发布或 Agent。
