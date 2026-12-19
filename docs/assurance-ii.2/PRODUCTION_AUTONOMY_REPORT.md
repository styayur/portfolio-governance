# 生产自治报告 · 2026-12-19

[验收结论](FINAL_ACCEPTANCE.md)记录四维状态。重点进展为两库业务 CI 的远端签名观察与自动回执。权限阻塞仍影响安全判断和生产写操作。以下为 Audit 时点的 314 条工作流，健康 126、降级 107、失败 7、待定 2、缺证 55、不适用 17。工作流行数不等于独立故障数。新增可复用工作流另列能力，不将后续 push 计入早前快照。

本批普通整改合并包括 [中央 82](https://github.com/styayur/portfolio-governance/pull/82)、[ripple 19](https://github.com/styayur/ripple/pull/19)、[OmniRoute-PS 17](https://github.com/styayur/OmniRoute-PS/pull/17)、[ipa-first-tts 24](https://github.com/styayur/ipa-first-tts/pull/24) 及 [mzk 17](https://github.com/styayur/mzk/pull/17)。后两库保留各自 Windows、Linux、安全和原有构建门禁，新增独立模板测试。合并后参见 [ipa CI](https://github.com/styayur/ipa-first-tts/actions/runs/50464574002) 与 [mzk CI](https://github.com/styayur/mzk/actions/runs/50464578503)。

## 公开仓库

运行列依次为健康、降级、失败、待定、缺证、不适用。治理列为受权限限制的工作流数。安全统一为 PARTIAL。原生列只表示观察到 HEAD 守卫或本轮已核对的统一版本，不能推断无人合并成功。全部业务 L1/L2/L3 写操作关闭。归档或派生仓库不进入试点。

|仓库|运行|治理受限|原生|本轮能力|
|---|---|---|---|---|
|calligra|5/2/0/0/1/0|8|HEAD|清单观察|
|codeforge-engine|4/4/0/0/2/0|10|HEAD|清单观察|
|codex-mode-switcher|4/2/0/0/1/0|7|HEAD|清单观察|
|developer-security-workspace|4/4/0/0/4/0|12|HEAD|清单观察|
|fitimart|3/4/1/0/4/0|12|HEAD|清单观察|
|gitpad-plus|5/2/0/0/1/0|8|统一|清单观察|
|glyphibe|3/3/0/0/1/0|7|HEAD|清单观察|
|gtk-rs-core|0/0/0/0/0/0|0|未核实|排除|
|ipa-first-tts|4/1/0/0/1/0|6|统一|本批模板推广|
|Jielliuq|3/0/0/0/2/0|5|HEAD|清单观察|
|LGXT-Assistant|8/6/0/0/4/0|18|HEAD|清单观察|
|local-context-engine|1/4/1/0/2/0|8|HEAD|清单观察|
|musical-spinningtop|3/3/0/0/1/0|7|HEAD|清单观察|
|mzk|2/1/1/0/1/0|5|统一|本批模板推广|
|mzkpi|1/0/0/0/0/0|1|未核实|清单观察|
|Nickspeare|4/2/0/0/3/0|9|HEAD|清单观察|
|ogleans|4/1/0/0/2/0|7|统一|清单观察|
|OmniRoute-PS|4/1/0/0/1/0|6|统一|签名观察已实测|
|OPin|5/0/0/0/0/0|5|未核实|清单观察|
|pearlite727|3/1/0/0/1/0|5|HEAD|清单观察|
|petite-grace|1/4/0/0/2/0|7|HEAD|清单观察|
|portfolio-governance|4/1/1/1/0/0|7|未核实|中央审计与同步|
|publishing-workbench|3/3/0/0/2/0|8|HEAD|清单观察|
|purqiek|3/1/0/0/1/0|5|未核实|清单观察|
|rhizomaybor|4/3/1/0/2/0|10|HEAD|清单观察|
|ripple|3/1/0/1/1/0|6|统一|签名观察已实测|
|sherpa-onnx|0/0/0/0/0/3|0|未核实|排除|
|siny|4/0/0/0/1/0|5|未核实|清单观察|
|Skimmer-Scraper|2/29/1/0/2/0|34|HEAD|清单观察|
|styayur|2/5/0/0/1/0|8|HEAD|清单观察|
|styayur.github.io|3/2/0/0/1/0|6|HEAD|清单观察|
|terics|4/6/0/0/2/0|12|HEAD|清单观察|
|three-mesh-bvh|0/0/0/0/0/0|0|未核实|排除|
|TinySTT|0/0/0/0/0/7|0|HEAD|排除|
|TinyTTS|0/0/0/0/0/7|0|HEAD|排除|
|trucli|3/1/0/0/1/0|5|未核实|清单观察|
|V2Wpro|2/1/0/0/1/0|4|HEAD|清单观察|
|vextessera|4/5/1/0/1/0|11|HEAD|清单观察|
|whinset|4/1/0/0/3/0|8|统一|清单观察|
|wumen|2/1/0/0/0/0|3|未核实|清单观察|
|wutnet|5/1/0/0/1/0|7|HEAD|清单观察|
|zakruor|3/1/0/0/1/0|5|未核实|清单观察|

私有范围仅在受限位置按库保留。控制面已验证受控恢复和只读观察，隔离修复试点保持关闭，其余未纳入。
