# Canary 事件记录

[ogleans PR 运行](https://github.com/styayur/ogleans/actions/runs/50288444033) 和 whinset 的 Windows PowerShell 检查均已在日志确认执行八组 Python 回放。包括资格前后换头、OID 写失败、重试次数、关闭、草稿、已启用、作者、Fork、Dependabot、改名、分页、权限、目标变化及新 synchronize。命令断言限定 squash、auto 和 match-head-commit，不允许管理绕过。

首库 [main CI](https://github.com/styayur/ogleans/actions/runs/50289367422)。实际事件取自独立测试 PR 的 opened、ready_for_review 和 synchronize，要求逐个核对 SHA、enable 日志及最终状态。未观察到的竞态不作为真实复现。whinset 连接分支型 Pages，测试变更必须命中敏感路径拒绝条件并关闭，不合并到 main。未授权推广。

## 真实事件 · 2026-12-18

|测试 PR|opened（Draft）|ready_for_review|synchronize|结果|
|---|---|---|---|---|
|[ogleans #51](https://github.com/styayur/ogleans/pull/51)|[跳过](https://github.com/styayur/ogleans/actions/runs/50290085551)|[旧 HEAD 退出](https://github.com/styayur/ogleans/actions/runs/50290088290)|[新 HEAD 拒绝](https://github.com/styayur/ogleans/actions/runs/50290100976)|6aa47744706cf5b9b4d11fc1d92c5c6559fe6663 → 91c1b97452e1bf0411aac34edd6c820660c51b3c，关闭未合并|
|[whinset #37](https://github.com/styayur/whinset/pull/37)|[跳过](https://github.com/styayur/whinset/actions/runs/50290181489)|[旧 HEAD 退出](https://github.com/styayur/whinset/actions/runs/50290185549)|[新 HEAD 拒绝](https://github.com/styayur/whinset/actions/runs/50290199883)|a9f293ee88adeebefe6b65d16dbd068d6ac46e60 → d136acb96aad3686dc49b3103fa70473e2827abc，关闭未合并|

两个 ready 日志均为 Superseded，新 HEAD 均重新评估并命中 trust_root。真实竞态发生在写前，写时 OID 错误仅在隔离测试重放。两库当前源码在 CI 实际执行八组测试，包含 [whinset 主分支](https://github.com/styayur/whinset/actions/runs/50290110246)。

[ogleans #52](https://github.com/styayur/ogleans/pull/52) 以 482b7fefa8924f1f63c795745a3e8b00ff95180c 实测 [原生启用](https://github.com/styayur/ogleans/actions/runs/50290363693)。verify 尚在排队和执行时已观察到 auto_merge 非空，随后关闭，确认未合并。whinset 的 Pages 授权仅覆盖 #36，未对临时 PR 测试可实际合入 main 的正向操作。两个试点均未更改保护规则。暂缓其他仓库推广，保留 glyphibe 的发行分支例外。
