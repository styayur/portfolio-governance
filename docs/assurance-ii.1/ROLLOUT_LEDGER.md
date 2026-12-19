# Native Auto-merge 推广记录

本轮起始扫描 31 份带 HEAD 校验的模板。排除两份归档模板，核对其余 29 个候选的实际工作流、主分支、Actions 权限、保护和当前检查。保留 Glyphibe 分支例外和站点策略。首批两库均无部署记录、未归档、非 Fork、没有待处理 PR，保留原作者和依赖更新来源限定，未改变发布路径。

|仓库|准入与合并|合并后检查|
|---|---|---|
|ripple|[#18](https://github.com/styayur/ripple/pull/18)，fc5e217|[CI](https://github.com/styayur/ripple/actions/runs/50451279245)、[CodeQL](https://github.com/styayur/ripple/actions/runs/50451279122)成功|
|OmniRoute-PS|[#16](https://github.com/styayur/OmniRoute-PS/pull/16)，d8463b3|[PowerShell](https://github.com/styayur/OmniRoute-PS/actions/runs/50451283552)、[CodeQL](https://github.com/styayur/OmniRoute-PS/actions/runs/50451283302)成功|

两库均先校验既有模板准确摘要，回放八项隔离测试。反向应用补丁后 Git 树与各自基线一致。PR 不自动合并自己的工作流修改，复核后正常 squash，最终模板摘要一致。合并后部署记录仍为零。出现回归时停止后续推广，以本批 squash 的普通 revert PR 回退。后续候选存在部署、签名、发布、定制策略或检查异常，未组成下一批经过同等审查的低风险集合。
