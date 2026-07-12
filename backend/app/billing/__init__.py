"""第八阶段：计费 / 支付子包（Creem）。

包含：
- 套餐定义与同步到 SQLite
- Creem checkout / webhook 客户端
- 订阅状态同步服务

设计原则：
- 未配置 Creem 时禁止伪造 Pro 状态
- webhook 事件 id 幂等
- 套餐限制以 plans 表为准
"""
