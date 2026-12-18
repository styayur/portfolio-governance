# Native auto-merge 分批记录

北京时间 2026-12-19 首次枚举 42 个公开库、313 个工作流。中央看门狗合并后 Audit 观测 314 项。31 份源码命中 HEAD 校验标记，按 SHA-256 分为试点 2、常规模板 27、独立变体 2。相对[历史清单](../assurance-i/TEMPLATE_INVENTORY.json)新增 TinySTT 和 TinyTTS。字符串命中仅用于筛选，不能证明策略完整。Glyphibe 和个人站点保持原策略。

- [Whinset #38](https://github.com/styayur/whinset/pull/38) 的 8976970648b766c5dca860d0d2a2d1cce5be3a05 已通过[主分支手动 PowerShell 回归](https://github.com/styayur/whinset/actions/runs/50335337709)。本轮没有另行触发 Pages。
- [ogleans #53](https://github.com/styayur/ogleans/pull/53) 只在验证文档增加现有回放命令。HEAD b84d2422029ba8900d87de48203c5ea47378283d，[原生准入](https://github.com/styayur/ogleans/actions/runs/50335430154) 于 16:13:51 UTC 启用，verify 仍在等待。16:17:40 UTC 由 Actions 原生 squash 为 53e85fd0a8e3af1252f37e75dfcc5ba53949eaf9。[CodeQL](https://github.com/styayur/ogleans/actions/runs/50336239146)、[手动 CI](https://github.com/styayur/ogleans/actions/runs/50336372683)和[手动架构验证](https://github.com/styayur/ogleans/actions/runs/50336380597)均通过。无新增部署。未观测到相同 SHA 的独立 push CI。
- 第 1 批仅 [GitPad Plus #46](https://github.com/styayur/gitpad-plus/pull/46)。非 Fork、未归档、默认只读、禁止 Actions 批准、无 Pages。保护要求 portable 和 windows-build，来源 15368。仅 CI 监听 main push，候选上传、签名和发行限手动。固定原作者及 Dependabot ID、登录名和元数据来源，保留 patch/minor 边界，元数据失败停止，检查新旧文件名、完整分页、目标分支、两次 HEAD 与 base。8 项本地回放通过，[工作流变更被明确拒绝自动合并](https://github.com/styayur/gitpad-plus/actions/runs/50337605314)。后续批次暂停，任何异常先停止，再通过普通 PR revert 本批 squash。

第 1 批 HEAD fa063743d0b2b66744c4654859b93077fdb4c0c6 的八项检查通过。按专项授权复核后正常 squash 为 81e226057e33855863727ea1e49c17dcf7b24cf4。[主分支 CI](https://github.com/styayur/gitpad-plus/actions/runs/50339740886) 和 [CodeQL](https://github.com/styayur/gitpad-plus/actions/runs/50339740046) 均已通过，主分支模板原文摘要与两试点相同。旧签名部署 ID 8248591179 未变。
