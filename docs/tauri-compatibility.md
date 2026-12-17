# Tauri 桌面兼容性矩阵

检查时间 2026-12-17 16:18 +0800。38 个活跃默认分支中有 8 个桌面应用。按 Cargo、npm、pnpm 清单及锁文件、Tauri 配置和工作流筛查。排除 3 个归档库。所有变更均在独立草稿 PR，未授权合并、发布或部署。

**6 个应用的 CI 已通过，2 个应用阻塞。8 个草稿均不建议直接合并。** Glyphibe 的原生打包证据过期，Skimmer 的安装器执行已取消。其余应用需要各自的桌面验收和安全复核。

## 原生依赖与编译器

版本依次为 tauri、tauri-build、wry。MSRV 是声明下限，实际下限只以对应工具链的 CI 为准。

| 仓库 | 基线 | 候选 | Rust MSRV |
|---|---|---|---|
| [codeforge-engine](https://github.com/styayur/codeforge-engine/pull/98) | 2.12.7 / 2.7.6 / 0.57.4 | 2.13.1 / 2.8.1 / 0.58.2 | 1.90 → 1.94 |
| [developer-security-workspace](https://github.com/styayur/developer-security-workspace/pull/71) | 2.12.2 / 2.7.2 / 0.57.0 | 2.13.1 / 2.8.1 / 0.58.2 | 未声明 → 1.94 |
| [glyphibe](https://github.com/styayur/glyphibe/pull/72) | 2.12.5 / 2.7.4 / 0.57.4 | 2.13.1 / 2.8.1 / 0.58.2 | 工作区 1.98 → 1.98 |
| [local-context-engine](https://github.com/styayur/local-context-engine/pull/59) | 2.12.7 / 2.7.6 / 0.57.4 | 2.13.1 / 2.8.1 / 0.58.2 | 桌面 1.82 → 1.92 |
| [publishing-workbench](https://github.com/styayur/publishing-workbench/pull/34) | 2.13.0 / 2.8.0 / 0.58.2 | 2.13.1 / 2.8.1 / 0.58.2 | 未声明 → 1.92 |
| [rhizomaybor](https://github.com/styayur/rhizomaybor/pull/60) | 2.12.5 / 2.7.4 / 0.57.1 | 2.13.1 / 2.8.1 / 0.58.2 | 未声明 → 1.94 |
| [Skimmer-Scraper](https://github.com/styayur/Skimmer-Scraper/pull/128) | 2.12.7 / 2.7.6 / 0.57.3 | 2.13.1 / 2.8.1 / 0.58.2 | 未声明 → 1.92 |
| [vextessera](https://github.com/styayur/vextessera/pull/99) | 2.12.7 / 2.7.6 / 0.57.4 | 2.13.1 / 2.8.1 / 0.58.2 | 1.77 → 1.92 |

Tauri 2.13 和 Wry 0.58 需要 Rust 1.92，dialog 2.9 和 fs 2.8 需要 1.94。开发者需升级旧编译器并重建桌面缓存。未改变安装标识、存储格式或签名。CodeForge 的工作区 CI 同步验证 1.94。Glyphibe 保留 1.98.1 CI。其余沿用仓库 stable 策略。参考 [Rust 发布记录](https://blog.rust-lang.org/releases/) 和 [Tauri 依赖更新指南](https://v2.tauri.app/develop/updating-dependencies/)。

## JavaScript 锁定版本

按 API、CLI、dialog、opener 排列。横线表示没有该包。

| 仓库 | 基线 | 候选 |
|---|---|---|
| codeforge-engine | 2.12.4 / 2.12.4 / 2.8.4 / — | 2.13.0 / 2.13.1 / 2.9.0 / — |
| developer-security-workspace | 2.12.5 / 2.13.0 / 2.8.4 / 2.7.3 | 2.13.0 / 2.13.1 / 2.9.0 / 2.7.3 |
| glyphibe | 2.12.4 / 2.12.4 / — / — | 2.13.0 / 2.13.1 / — / — |
| local-context-engine | 2.12.5 / 2.12.6 / — / — | 2.13.0 / 2.13.1 / — / — |
| publishing-workbench | 2.13.0 / 2.13.1 / — / — | 2.13.0 / 2.13.1 / — / — |
| rhizomaybor | 2.12.4 / 2.12.4 / 2.8.4 / — | 2.13.0 / 2.13.1 / 2.9.0 / — |
| Skimmer-Scraper | — / 2.12.6 / — / — | — / 2.13.1 / — / — |
| vextessera | 2.12.5 / 2.12.6 / — / — | 2.13.0 / 2.13.1 / — / — |

## 原生插件（含间接依赖）

| 仓库 | 基线 | 候选 |
|---|---|---|
| codeforge-engine | dialog 2.8.4, fs 2.7.1 | dialog 2.9.0, fs 2.8.0 |
| developer-security-workspace | dialog 2.8.4, opener 2.7.2, fs 2.7.1 | dialog 2.9.0, opener 2.7.3, fs 2.8.0 |
| glyphibe | dialog 2.8.4, fs 2.7.1 | dialog 2.9.0, fs 2.8.0 |
| local-context-engine | global-shortcut 2.4.1 | global-shortcut 2.4.1 |
| publishing-workbench | — | — |
| rhizomaybor | dialog 2.8.4, fs 2.7.1 | dialog 2.9.0, fs 2.8.0 |
| Skimmer-Scraper | — | — |
| vextessera | — | — |

## 验证范围与风险

- 本机 Rust 1.100.1、Node 24.19.0、npm 11.17.0。8 个锁图通过离线 Cargo 元数据解析和配套检查。逐库在临时副本把原生版本改回 2.12.7，8 次均被检查拒绝。Windows 本地 cargo test 均因缺少 MSVC link.exe 受阻。仓库自身的 Actions 独立运行。
- 8 个 npm 或 pnpm 审计复扫无已知漏洞。cargo audit --no-fetch 使用本地 RustSec 缓存，8 项退出码为零，仍有撤回版本及无人维护警告。没有添加忽略规则。
- 每库保留独立锁文件。Dependabot 将 Tauri 补丁分组，小版本由配套 PR 迁移。检查拒绝重复 JS 解析、清单与锁不一致以及核心或插件的主次版本错配。安全更新仍需单独评估。
- [RUSTSEC-2024-0429](https://rustsec.org/advisories/RUSTSEC-2024-0429.html) 修复已进入 GLib 0.22.11。保留 0.18.5 回补及来源测试。新版运行图不使用旧补丁。旧测试通过不能证明全部本地 FFI 和所有权加固等效，合入前逐项审查。
- [CLI 2.13.1 的 NSIS 实现](https://github.com/tauri-apps/tauri/blob/tauri-cli-v2.13.1/crates/tauri-bundler/src/bundle/windows/nsis/mod.rs) 引入 nsis_tauri_utils 0.6.1。Windows Defender 对下载的 ZIP 报告 Trojan:Win32/Suschil!rfn。处置成功，未执行，记录显示不活跃。上游声明的 ZIP SHA-256 为 83aede92017ac290a7f2bd606b01950cab2c0e88093d5f2dc9d2ae83bd94db96。无法完成本机归档比对，告警不构成上游受污染的结论。冻结相关安装包使用，待独立核验来源、各架构 DLL 摘要、许可与误报结论。不得绕过防护。
- 静态复核显示 8 库均配置 CSP。7 库有 JSON capability 文件，均未声明 remote。Local Context Engine 未见独立 capability 目录。Skimmer 保留全局 API 和主窗口命令白名单。尚需逐库验证真实窗口、文件操作、授权与拒绝 IPC、退出重启、安装升级和卸载。浏览器检查与 Rust 单元测试各自独立记录。

## 实际测试摘录

- CodeForge 的 TypeScript 和 Vite 构建通过。前端 semver 修复只覆盖 typescript-estree 的 7.x 链。[漏洞通告](https://github.com/advisories/GHSA-rfgr-cjwv-66j6)。
- Developer Security Workspace 的本地 Vitest 默认进程池超时，单线程工作池重试通过 18 项。远端 Linux 和 Windows 另行执行。Glyphibe 通过 24 项前端测试，许可清单通过，原生打包清单仍阻塞。
- Local Context Engine 本地前端构建通过。Publishing Workbench 的前端 10 项通过。文件导入和读取共用限长读取，独立 GNU Rust 测试覆盖目录、缺失文件、恰好 2 MB 的 Unicode、超限 1 字节及非法 UTF-8。需继续核查路径授权。
- Skimmer 本地 429 项通过、1 项跳过，Linux 原生作业通过。因安全告警取消 [Windows 安装器执行](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405517)。Vextessera 本地通过 53 个搜索金标用例、1395 项语言解析和 13 组知识测试。刷新 443 个 Rust 构建依赖和 118 个 npm 生产依赖的许可记录。
- Rhizomaybor 本地补入已有 7-Zip 路径并改用单线程池后 154 项通过，另有 8 个 Node 测试通过。Vextessera 的 [46 项 Rust 测试](https://github.com/styayur/vextessera/actions/runs/50006157583/job/154144054753) 含网页查看窗口不得获得应用 IPC，1 项忽略。Local Context Engine 的 Windows 测试覆盖管道路径、权限拒绝和游标保留。
- 8 个应用的远端提交和本地候选逐文件比对一致。全部通过前端构建。治理仓库本地 pytest 通过 341 项。回滚前核对最新合并方式，PR 检查页将随提交更新。
- 真实窗口自动化未执行。宿主策略阻止了 WebView 调试和窗口控制脚本。没有将应用编译、浏览器运行或非交互式测试记为桌面实测。未改变授权边界，也未运行受告警影响的本机安装器。

## 逐库检查与后续行动

### codeforge-engine · CI 通过，等待独立验收

[草稿 #98](https://github.com/styayur/codeforge-engine/pull/98) · [基线 8e4cc1cd22](https://github.com/styayur/codeforge-engine/commit/8e4cc1cd2272594927b4471418666a56223309ae) · [完整差异](https://github.com/styayur/codeforge-engine/compare/8e4cc1cd2272594927b4471418666a56223309ae...0dc642967856c01827bdba6b7b83dbb445a5a207) · [检查页](https://github.com/styayur/codeforge-engine/pull/98/checks)

候选 [0dc642967856c01827bdba6b7b83dbb445a5a207](https://github.com/styayur/codeforge-engine/commit/0dc642967856c01827bdba6b7b83dbb445a5a207)。在 #95 之上拆取 #96、#97 的桌面部分，修正 dialog 对旧 API 的覆盖。ESLint 解析器的 semver 从 7.8.5 升至 7.8.6。保留 #89 Genesis G1 分支，合入前重新联调并完成人工验收。

成功 16 项，未结束 0 项。跳过和中性结果不计成功。 已通过的主要作业包括 [Rust 1.94 MSRV](https://github.com/styayur/codeforge-engine/actions/runs/50003912017/job/154136570721)、[ubuntu-latest](https://github.com/styayur/codeforge-engine/actions/runs/50003912017/job/154136569984)、[windows-latest](https://github.com/styayur/codeforge-engine/actions/runs/50003912017/job/154136569749)、[frontend-audit](https://github.com/styayur/codeforge-engine/actions/runs/50003911404/job/154136569049)、[secret-scan](https://github.com/styayur/codeforge-engine/actions/runs/50003911404/job/154136568923)、[cargo-audit](https://github.com/styayur/codeforge-engine/actions/runs/50003911404/job/154136568772)、[pairing](https://github.com/styayur/codeforge-engine/actions/runs/50003911287/job/154136568447)、[optimized-regression](https://github.com/styayur/codeforge-engine/actions/runs/50003911221/job/154136566961)。

### developer-security-workspace · CI 通过，等待独立验收

[草稿 #71](https://github.com/styayur/developer-security-workspace/pull/71) · [基线 2f6db416f7](https://github.com/styayur/developer-security-workspace/commit/2f6db416f712f0758a2132ef820324ad718437fa) · [完整差异](https://github.com/styayur/developer-security-workspace/compare/2f6db416f712f0758a2132ef820324ad718437fa...66ef346178740266ae0b8afa297afaf23873e783) · [检查页](https://github.com/styayur/developer-security-workspace/pull/71/checks)

候选 [66ef346178740266ae0b8afa297afaf23873e783](https://github.com/styayur/developer-security-workspace/commit/66ef346178740266ae0b8afa297afaf23873e783)。修复 opener 引入的重复 API。分别检查运行时和旧回补。SARIF 目录穿越拒绝、扩展审批与工作区路径测试通过，仍需真实桌面权限验收。

成功 10 项，未结束 0 项。跳过和中性结果不计成功。 已通过的主要作业包括 [frontend-core (windows-latest)](https://github.com/styayur/developer-security-workspace/actions/runs/50003148750/job/154134135275)、[frontend-core (ubuntu-latest)](https://github.com/styayur/developer-security-workspace/actions/runs/50003148750/job/154134134713)、[optimized-regression](https://github.com/styayur/developer-security-workspace/actions/runs/50003148849/job/154134076788)、[audit](https://github.com/styayur/developer-security-workspace/actions/runs/50003148741/job/154134076145)、[pairing](https://github.com/styayur/developer-security-workspace/actions/runs/50003148757/job/154134076046)。

### glyphibe · 阻塞

[草稿 #72](https://github.com/styayur/glyphibe/pull/72) · [基线 2de968ce2a](https://github.com/styayur/glyphibe/commit/2de968ce2ada11e8a16aee0ecf42a366f84b6c4c) · [完整差异](https://github.com/styayur/glyphibe/compare/2de968ce2ada11e8a16aee0ecf42a366f84b6c4c...a52b6e8380eac0808013def646e1c06dcb6b001c) · [检查页](https://github.com/styayur/glyphibe/pull/72/checks)

候选 [a52b6e8380eac0808013def646e1c06dcb6b001c](https://github.com/styayur/glyphibe/commit/a52b6e8380eac0808013def646e1c06dcb6b001c)。保留 #70、#71 顺序，未合并 #64、#69 整组。独立纳入 GLib 回归图。[再生成任务](https://github.com/styayur/glyphibe/actions/runs/50003328842) 产物经 SHA-256 校验，本地复核 762 包通过。原生工具清单仍绑定旧 CLI，NSIS 插件需重新核验。#71 合入后再生成清单。

成功 12 项，未结束 0 项。跳过和中性结果不计成功。 已通过的主要作业包括 [Rust (ubuntu-latest)](https://github.com/styayur/glyphibe/actions/runs/50004261201/job/154137804897)、[Frontend and graph E2E](https://github.com/styayur/glyphibe/actions/runs/50004261201/job/154137804874)、[Rust (macos-latest)](https://github.com/styayur/glyphibe/actions/runs/50004261201/job/154137804846)、[Browser extension (WASM, parity, E2E)](https://github.com/styayur/glyphibe/actions/runs/50004261201/job/154137804752)、[Rust (windows-latest)](https://github.com/styayur/glyphibe/actions/runs/50004261201/job/154137804638)、[Optimized GLib source regression (Linux)](https://github.com/styayur/glyphibe/actions/runs/50004261201/job/154137804314)、[pairing](https://github.com/styayur/glyphibe/actions/runs/50004261196/job/154137731649)。 需处理 [Windows desktop build (failure)](https://github.com/styayur/glyphibe/actions/runs/50004261201/job/154137804652)、[Dependency and license audit (failure)](https://github.com/styayur/glyphibe/actions/runs/50004261201/job/154137804098)。

### local-context-engine · CI 通过，等待独立验收

[草稿 #59](https://github.com/styayur/local-context-engine/pull/59) · [基线 01bd433175](https://github.com/styayur/local-context-engine/commit/01bd433175b628f46455decda753547e7f8cde1e) · [完整差异](https://github.com/styayur/local-context-engine/compare/01bd433175b628f46455decda753547e7f8cde1e...d15f7c7477b635fae44b9a8dce318330da53503d) · [检查页](https://github.com/styayur/local-context-engine/pull/59/checks)

候选 [d15f7c7477b635fae44b9a8dce318330da53503d](https://github.com/styayur/local-context-engine/commit/d15f7c7477b635fae44b9a8dce318330da53503d)。其余 workspace 仍为 1.82。Windows workspace 与桌面检查已通过，尚需验证热键、窗口显隐、索引文件访问和 IPC 拒绝路径。

成功 10 项，未结束 0 项。跳过和中性结果不计成功。 已通过的主要作业包括 [pairing](https://github.com/styayur/local-context-engine/actions/runs/50002223785/job/154131018847)、[Rust workspace](https://github.com/styayur/local-context-engine/actions/runs/50002223595/job/154131018821)、[Desktop shell](https://github.com/styayur/local-context-engine/actions/runs/50002223595/job/154131018408)、[optimized-regression](https://github.com/styayur/local-context-engine/actions/runs/50002223497/job/154131018234)。

### publishing-workbench · CI 通过，等待独立验收

[草稿 #34](https://github.com/styayur/publishing-workbench/pull/34) · [基线 22f8e814e9](https://github.com/styayur/publishing-workbench/commit/22f8e814e9d85a2588c0a5b413049acfbe9e1683) · [完整差异](https://github.com/styayur/publishing-workbench/compare/22f8e814e9d85a2588c0a5b413049acfbe9e1683...bd9846bfbedf4d27ca5c86e246aabe5d5f5d997b) · [检查页](https://github.com/styayur/publishing-workbench/pull/34/checks)

候选 [bd9846bfbedf4d27ca5c86e246aabe5d5f5d997b](https://github.com/styayur/publishing-workbench/commit/bd9846bfbedf4d27ca5c86e246aabe5d5f5d997b)。原先已在 2.13，更新原生补丁和 Wry，固定 JS 解析。修复 Prettier 检查。Windows 第二身份 ACL 隔离与 MCP 冒烟测试通过。保留真实出版流程验收。

成功 9 项，未结束 0 项。跳过和中性结果不计成功。 已通过的主要作业包括 [windows](https://github.com/styayur/publishing-workbench/actions/runs/50005457456/job/154141730147)、[optimized-regression](https://github.com/styayur/publishing-workbench/actions/runs/50005457345/job/154141729619)、[pairing](https://github.com/styayur/publishing-workbench/actions/runs/50005457357/job/154141729256)、[windows](https://github.com/styayur/publishing-workbench/actions/runs/50005452973/job/154141714405)。

### rhizomaybor · CI 通过，等待独立验收

[草稿 #60](https://github.com/styayur/rhizomaybor/pull/60) · [基线 5eca6bd38e](https://github.com/styayur/rhizomaybor/commit/5eca6bd38eca83bba30a3ebeb957695da92278f9) · [完整差异](https://github.com/styayur/rhizomaybor/compare/5eca6bd38eca83bba30a3ebeb957695da92278f9...e94241cffb14b07c43830232e509721610124843) · [检查页](https://github.com/styayur/rhizomaybor/pull/60/checks)

候选 [e94241cffb14b07c43830232e509721610124843](https://github.com/styayur/rhizomaybor/commit/e94241cffb14b07c43830232e509721610124843)。与 #58、#59 的类型和渲染器拆分保持独立。Windows 文件测试含父路径拒绝，Web 8 + 154 项通过。Pages 随 main 发布，未经授权保持草稿，不分发安装包。

成功 10 项，未结束 0 项。跳过和中性结果不计成功。 已通过的主要作业包括 [verify](https://github.com/styayur/rhizomaybor/actions/runs/50002293496/job/154131252226)、[pairing](https://github.com/styayur/rhizomaybor/actions/runs/50002293633/job/154131251345)、[optimized-regression](https://github.com/styayur/rhizomaybor/actions/runs/50002293534/job/154131250975)、[windows](https://github.com/styayur/rhizomaybor/actions/runs/50002293441/job/154131250475)。

### Skimmer-Scraper · 阻塞

[草稿 #128](https://github.com/styayur/Skimmer-Scraper/pull/128) · [基线 f00079fee9](https://github.com/styayur/Skimmer-Scraper/commit/f00079fee95e728c41efec7fbfca545233f16d30) · [完整差异](https://github.com/styayur/Skimmer-Scraper/compare/f00079fee95e728c41efec7fbfca545233f16d30...97484a9be366b18c00c3c59a7b2ce4bc410e2cb6) · [检查页](https://github.com/styayur/Skimmer-Scraper/pull/128/checks)

候选 [97484a9be366b18c00c3c59a7b2ce4bc410e2cb6](https://github.com/styayur/Skimmer-Scraper/commit/97484a9be366b18c00c3c59a7b2ce4bc410e2cb6)。保留 #121、#124。122 条依赖许可已再生成。Linux 308 个构建及运行包仅一份 GLib，Windows 271 个包无 GLib。迭代器测试同时覆盖旧回补和新版。冻结正式发布及安装器生命周期。

成功 17 项，未结束 0 项。跳过和中性结果不计成功。 已通过的主要作业包括 [Typecheck, unit tests, build, browser tests](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154145256236)、[Chromium shard 6/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675560)、[Chromium shard 2/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675457)、[Chromium shard 1/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675455)、[Chromium shard 4/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675367)、[Chromium shard 9/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675285)、[Chromium shard 7/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675222)、[Cross-repository flight records and release bytes](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675204)、[Recheck preserved Phase 1 evidence](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675112)、[Chromium shard 10/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675098)、[Chromium shard 5/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135675065)、[Chromium shard 3/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135674993)、[Chromium shard 8/10](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405516/job/154135674946)、[Cargo and npm lockfile audits](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405573/job/154134926090)、[Linux GTK3 desktop and native tests](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405573/job/154134925668)、[pairing](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405510/job/154134925163)。 需处理 [windows (cancelled)](https://github.com/styayur/Skimmer-Scraper/actions/runs/50003405517/job/154134924842)。

### vextessera · CI 通过，等待独立验收

[草稿 #99](https://github.com/styayur/vextessera/pull/99) · [基线 f933e3819c](https://github.com/styayur/vextessera/commit/f933e3819c906d8bd060b6bdada7df6a49eb2932) · [完整差异](https://github.com/styayur/vextessera/compare/f933e3819c906d8bd060b6bdada7df6a49eb2932...deb1a9771567f3559a8864725f01e8b1983a59c6) · [检查页](https://github.com/styayur/vextessera/pull/99/checks)

候选 [deb1a9771567f3559a8864725f01e8b1983a59c6](https://github.com/styayur/vextessera/commit/deb1a9771567f3559a8864725f01e8b1983a59c6)。独立于 #96、#97、#98 和 JSXGraph 变更。分开验证 GLib 路径，按新 MSRV 将搜索变体去重改为 is_none_or。检索与渲染作业通过，仍需人工核对许可。main 自动部署 Pages，继续冻结。

成功 15 项，未结束 0 项。跳过和中性结果不计成功。 已通过的主要作业包括 [Runtime contracts (macos-latest)](https://github.com/styayur/vextessera/actions/runs/50006157583/job/154144054948)、[ManimGL real OpenGL render](https://github.com/styayur/vextessera/actions/runs/50006157583/job/154144054767)、[Core logic (Rust tests + clippy)](https://github.com/styayur/vextessera/actions/runs/50006157583/job/154144054753)、[Frontend (type-check + build)](https://github.com/styayur/vextessera/actions/runs/50006157583/job/154144054741)、[Retrieval quality and TS/Rust parity](https://github.com/styayur/vextessera/actions/runs/50006157583/job/154144054715)、[Runtime contracts (windows-latest)](https://github.com/styayur/vextessera/actions/runs/50006157583/job/154144054702)、[Runtime contracts (ubuntu-latest)](https://github.com/styayur/vextessera/actions/runs/50006157583/job/154144054693)、[Windows desktop compile](https://github.com/styayur/vextessera/actions/runs/50006157583/job/154144054449)、[optimized-regression](https://github.com/styayur/vextessera/actions/runs/50006157757/job/154144054428)、[pairing](https://github.com/styayur/vextessera/actions/runs/50006157642/job/154144053798)。

## 回滚

未合并时关闭对应草稿即可。合并后按仓库回退整个合并或 squash 提交，含锁文件、构建配置、许可记录和工作流，按上表基线重新验证。保留已有安全回补。Pages 站点的回退同样需要部署授权。不要改写 Genesis 历史或重打标签。
