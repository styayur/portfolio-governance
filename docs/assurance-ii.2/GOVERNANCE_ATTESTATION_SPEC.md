# 限时授权格式

实现见 [governance_gate.cjs](../../scripts/governance_gate.cjs)。grant 为 UTF-8 JSON 对象，递归按键名排序，数组保持顺序，使用 JSON.stringify 紧凑编码。签名独立存放，Ed25519 对上述字节签名并用标准 Base64 编码。仅使用 verifier 预置的所有者公钥。测试私钥只存在于测试进程。

|字段|约束|
|---|---|
|repository、branch、ruleset|1433866493、main、26763122|
|version、configuration|读取前后 history 同一正整数版本。SHA-256 覆盖 id、source、source_type、target、enforcement、updated_at、conditions、rules、bypass_actors|
|bypass、revoked|显式空数组和 false。实时独立账本还要批准同一 grant 摘要，未撤销且未停机|
|executor|与固定正整数 ID 和实际执行身份相同|
|policy、kind、path|ii2-ripple-docs-1、docs、docs/COMMUNITY_READINESS.md。仅已存在单文件修改|
|start、end|UTC 秒，左闭右开，最长一小时。实时状态和规则最多 60 秒|

操作 ID 绑定仓库、PR 编号、HEAD、策略。核验器要求有效预占、未用、剩余预算、完整文件、无改名、可信工作流和四个唯一的同 HEAD 成功检查。适配器提供的事实不能来自 PR 自报。当前没有生产信任根、授权或实时签名服务。
