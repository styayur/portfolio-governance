# L1 业务核验

|对象|当前主分支 CI|生产恢复|
|---|---|---|
|ripple|[50463585547](https://github.com/styayur/ripple/actions/runs/50463585547) 成功|观察中，写入未启用|
|OmniRoute-PS|[50463589695](https://github.com/styayur/OmniRoute-PS/actions/runs/50463589695) 成功|观察中，写入未启用|

只看最新已完成 main push，不能推断两次轮询间的全部故障。两库没有已验收的短期重跑身份或可信基础设施故障信号。生产准入 0。测试、安全、许可、权限、代码错误、未知以及仅有日志文本的失败全部拒绝。无法标记 ACTIVE_WAITING_NATURAL_EVENT。

[受控恢复](../assurance-ii.1/L1_RECOVERY_EVIDENCE.md)的一次成功独立保留，未计入本期业务分母。重新读取当日受控预算已消费 1。跨运行去重和恢复检查点独立验证。没有第二个自然日证据。
