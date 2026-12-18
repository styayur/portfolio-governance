# 回归记录

2026-12-18，中央 python -m pytest -q 共 349 项通过。覆盖权限拒绝、分页、保护规则、同步缺项、返回身份、告警脱敏、计划超期、子目录失败、发布标识和供应链摘要。历史清单配合实时 Actions 读取演练产生 302 行，此样本未覆盖新仓库。特殊来源独立逐库实读均通过。无新代码真实 schedule 验收。

- ogleans、whinset 各执行 python tests/test_native_automerge.py，四组隔离回放通过。模拟写前变更、写时竞态、已关闭或已启用、重试耗尽、重命名敏感文件、拒绝访问及不完整列表。草稿的 enable 跳过，不能认定实时合并通过。
- Gitleaks v8.24.3 对 54a4d343 历史树命中 EXECUTION_STATE.md 第 4、12、14 行。9c04c55 为提交对象，另两个 SHA 与 [49823809124](https://github.com/styayur/codeforge-engine/actions/runs/49823809124) 和 [49819450264](https://github.com/styayur/codeforge-engine/actions/runs/49819450264) 的 head_sha 一致。当前 0bd1b37 全历史 94 次提交零命中。stdin 输入合成 sgp_ 前缀及 40 位测试值、合成 GitHub 格式值，分别命中 sourcegraph-access-token 和 github-pat。无真实密钥。
- mzk 在原锁上 cargo update -p anyhow --precise 1.0.105 成功，已撤回实验版本变化。原始和 LF 文本使用 Ruby 匹配包条目，0 → 192。两库锁文件规范化前后 TOML 全等，cargo metadata --locked --no-deps 通过。mzk 本机 MSVC 缺 link.exe，Windows GNU 最终锁测试 27 通过、2 忽略。未复现完整托管容器。
- calligra 和 gitpad-plus 以解析后的 YAML 对照原配置，只有失效或重复目标移除。Gitpad 根工作区和多文档锁中已确认两个 importer。各 PR 检查链接见台账。
- 分别重新请求用户仓库、分支、工作流、默认分支运行、检查、规则、环境、部署、发行、告警和产物。公开样本 42 个仓库 HEAD 均无变化。默认分支每库上限 100，跨分支补充 50，标签、发行、部署分别取最近 5 个，产物至多 100。存储字节为样本值。HTTP 错误码单列，404 不作为无保护的证明。
- 11:00 UTC 使用当前账户身份只读执行 dependency_governance.py，两库均 PASS，绕过名单可见。与工作流令牌的 PARTIAL 对照支持权限可见性判断，不替代托管定时验收。
