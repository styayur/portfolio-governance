# 运行时施工台账 · 2026-12-18

七库默认分支均为 main，初审均为 DRAFT、可合并、无自动合并、无审查意见、当前身份可推送。均为单提交且 base 等于分支 HEAD。13 个必需上下文均在候选提交通过。未指定来源的规则另行核实实际来源为 GitHub Actions 15368。未使用管理员绕过。

## [calligra #103](https://github.com/styayur/calligra/pull/103)

- 初审 [差异](https://github.com/styayur/calligra/compare/3f78eb0a5731a520f4dc652d37a1b70284cadf0c...73af957a733d5bb3f6c4ef150978471ccd1ecbc1) 共 2 个文件。base 3f78eb0a5731a520f4dc652d37a1b70284cadf0c，HEAD 73af957a733d5bb3f6c4ef150978471ccd1ecbc1。
- 必需检查 api (规则未锁定来源), web (规则未锁定来源)。
- 主分支 push 定义 ci.yml, pages.yml。另核对平台 CodeQL 和依赖检查。所有者已单独授权本次合并触发的 Pages，测试 PR 不得触发部署。
- DRAFT → REVIEW_READY → ACCEPTED → [MERGED](https://github.com/styayur/calligra/commit/2a990df50bfe0fc378fa9917f65f3e906ac2816c)。

## [gitpad-plus #44](https://github.com/styayur/gitpad-plus/pull/44)

- 初审 [差异](https://github.com/styayur/gitpad-plus/compare/55c46d3b81fc7c73a0d92a7f169546efacb16cbb...e3c3542a956ff1095565a60df80d7962f486aa81) 共 1 个文件。base 55c46d3b81fc7c73a0d92a7f169546efacb16cbb，HEAD e3c3542a956ff1095565a60df80d7962f486aa81。
- 必需检查 windows-build (15368), portable (15368)。
- 主分支 push 定义 ci.yml。另核对平台 CodeQL 和依赖检查。未发现生产发布路径。
- DRAFT → REVIEW_READY → ACCEPTED → [MERGED](https://github.com/styayur/gitpad-plus/commit/14df90efdf50f075f1f93ded01bf399819fe63e5)。

## [mzk #16](https://github.com/styayur/mzk/pull/16)

- 初审 [差异](https://github.com/styayur/mzk/compare/9f04b4d3a1c4004682ec72c207ea3a7d4db0059a...d444d6035a9fdd76cb896e824461b5a6ce3ad1be) 共 2 个文件。base 9f04b4d3a1c4004682ec72c207ea3a7d4db0059a，HEAD d444d6035a9fdd76cb896e824461b5a6ce3ad1be。
- 必需检查 verify (windows-latest, x86_64-pc-windows-msvc, windows-x86_64) (15368), verify (ubuntu-latest, x86_64-unknown-linux-gnu, linux-x86_64) (15368)。
- 主分支 push 定义 ci.yml。另核对平台 CodeQL 和依赖检查。未发现生产发布路径。
- DRAFT → REVIEW_READY → ACCEPTED → [MERGED](https://github.com/styayur/mzk/commit/a90476a4657660578eaa0b6a0b1b5af2e5fe9aba)。

## [developer-security-workspace #73](https://github.com/styayur/developer-security-workspace/pull/73)

- 初审 [差异](https://github.com/styayur/developer-security-workspace/compare/890ed80e8a2cc46adf7cd7cc9bb812eb87c202c5...ccd7a46dd6c13d0b8410f36a427079e686b1c5f3) 共 2 个文件。base 890ed80e8a2cc46adf7cd7cc9bb812eb87c202c5，HEAD ccd7a46dd6c13d0b8410f36a427079e686b1c5f3。
- 必需检查 frontend-core (ubuntu-latest) (规则未锁定来源), frontend-core (windows-latest) (规则未锁定来源)。
- 主分支 push 定义 ci.yml, dependencies.yml, glib-security.yml。另核对平台 CodeQL 和依赖检查。未发现生产发布路径。
- DRAFT → REVIEW_READY → ACCEPTED → [MERGED](https://github.com/styayur/developer-security-workspace/commit/7be1959b4c700208dbd8abea9955cdbf9a27039e)。

## [ogleans #50](https://github.com/styayur/ogleans/pull/50)

- 初审 [差异](https://github.com/styayur/ogleans/compare/263879be9aceab5a37b320c1fe995a903ec2b826...32aad82957c62b1857d14eeeb03865ae2dc23681) 共 2 个文件。base 263879be9aceab5a37b320c1fe995a903ec2b826，HEAD 32aad82957c62b1857d14eeeb03865ae2dc23681。
- 必需检查 verify (15368)。
- 主分支 push 定义 architecture.yml, ci.yml。另核对平台 CodeQL 和依赖检查。未发现生产发布路径。
- DRAFT → REVIEW_READY → ACCEPTED → [MERGED](https://github.com/styayur/ogleans/commit/568b267333d9fabf4025bc8fec7894e541fb0a13)。

## [whinset #36](https://github.com/styayur/whinset/pull/36)

- 初审 [差异](https://github.com/styayur/whinset/compare/9095f32ff344f81be7ce3ba128bd92d6d7d189b4...79abe794768c6756491d84a91286da957d24564c) 共 2 个文件。base 9095f32ff344f81be7ce3ba128bd92d6d7d189b4，HEAD 79abe794768c6756491d84a91286da957d24564c。
- 必需检查 windows-powershell (规则未锁定来源), powershell-core (规则未锁定来源)。
- 主分支 push 定义 test.yml。另核对平台 CodeQL 和依赖检查。所有者已单独授权本次合并触发的 Pages，测试 PR 不得触发部署。
- DRAFT → REVIEW_READY → ACCEPTED → [MERGED](https://github.com/styayur/whinset/commit/9152efbfc8c7e8880e62292116343e3ab82730e9)。

## [portfolio-governance #73](https://github.com/styayur/portfolio-governance/pull/73)

- 初审 [差异](https://github.com/styayur/portfolio-governance/compare/0297d09030bb24d4acf4ad15878544c9ab9ba0a2...a5f6b99b8544c7b076f647d34bb61db71423e51b) 共 17 个文件。base 0297d09030bb24d4acf4ad15878544c9ab9ba0a2，HEAD a5f6b99b8544c7b076f647d34bb61db71423e51b。
- 必需检查 test (15368), security CodeQL (15368)。
- 主分支 push 定义 self-governance.yml。另核对平台 CodeQL 和依赖检查。未发现生产发布路径。
- 候选加固和门禁检查见 PR 时间线。最终状态以运行验收记录为准。
