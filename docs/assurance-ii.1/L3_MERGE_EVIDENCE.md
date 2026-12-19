# 条件合并准入

[真实 Pilot 运行](https://github.com/styayur/portfolio-governance/actions/runs/50450482892)的两个目标均返回 live_bypass_visibility_incomplete。规则集版本一致和当前调用者不能绕过，都不能证明没有其他绕过主体。[GitHub 官方规则接口](https://docs.github.com/en/rest/repos/rules#get-a-repository-ruleset)说明，读取 bypass_actors 需要调用者对该规则集具有写权限。不能为此给自治控制器授予管理写权限。

[看门狗加固](https://github.com/styayur/portfolio-governance/pull/80) 区分隐藏、可见且空、有绕过主体和不确定。范围、路径、同源 HEAD、必需检查来源、授权、预算和持久锁任一缺证即停止。中央没有写入白名单，不允许凭所有者 CLI 结果替代工作流身份。

中央 L3 尝试与成功均为 0。真实合法候选合并、过期 HEAD、错误提供者、撤销、存储中断、重复写与主分支联合验收未完成。仓库原生模板的回放和人工主持的合并分别记录。
