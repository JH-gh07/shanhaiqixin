# OPC Contract（冻结契约）

本目录是前后端、Agent、Skill、设备统一通信的 JSON Schema 契约。客户端只依赖 Contract，不依赖服务器内部实现。

## 字段口径（统一约定）

以下口径在初版全链路统一，避免多处定义分叉：

| 语义 | 字段 | 取值 |
|---|---|---|
| 时长 | `duration_sec` | 整数，单位秒 |
| 音量 | `volume_pct` | 整数 0～100 |
| 强度 | `intensity_pct` | 整数 0～100 |
| 目标 | `goal` | `relax` / `sleep_prepare` / `focus` / `refresh` / `daily_wellness` |
| 时段 | `period` | `early_morning` / `morning` / `noon` / `afternoon` / `evening` / `late_night` |
| 场景 | `scene.type` | `home` / `office` / `hotel` / `outdoor` / `travel` / `other` |
| 能量/压力 | `energy` / `tension` | 整数 1～5 |
| 分类 | `category` | `sound` / `movement` / `aroma` / `food` / `light` |

转换只在输入或适配边界进行；内部一律使用上述统一口径。

## 状态枚举

- Plan：`draft` / `ready` / `completed` / `cancelled` / `failed`
- Execution：`pending` / `running` / `paused` / `completed` / `cancelled` / `failed`
- Execution Step：`pending` / `running` / `completed` / `skipped` / `failed`

Plan 与 Execution 严格分离，各用各的状态枚举。

## 文件

| 文件 | 作用 |
|---|---|
| context.schema.json | Context 数据结构 |
| protocol.schema.json | Protocol 规则与匹配结果 |
| skill.schema.json | Skill 能力描述 |
| plan.schema.json | Agent 输出的方案 |
| execution.schema.json | 执行过程与步骤 |
| feedback.schema.json | 用户反馈 |
| knowledge-source.schema.json | 离线知识原件清单、恢复与安全元数据（不属于客户端运行时契约） |
| knowledge-object.schema.json | 可回溯到 Child Chunk 且必须经过审核的原则、食材、节气、食谱与安全对象 |
