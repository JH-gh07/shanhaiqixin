# OPC 身心疗愈 Demo：模块化能力、状态模拟、设备接入与 Music Skill 设计

## 1. 文档目标

本文档整理当前 Demo 中已经讨论清楚的四类设计：

1. Skill / 领域能力如何模块化、可插拔；
2. 用户状态与手表数据如何进入系统，并如何做高保真模拟；
3. 不同硬件、不同协议如何通过 Adapter 可插拔接入；
4. Music Skill 如何完成离线分析、在线检索、Agent 选择与执行。

核心原则是：

> **核心主干稳定，领域模块独立扩展；外部设备与数据源通过 Adapter 接入；所有模块通过明确 Schema 通信。**

当前整体闭环统一为：

```text
手机 / 手表 / 用户主动输入 / 环境
                ↓
          Context Adapter
                ↓
             Context
                ↓
           State Engine
                ↓
        structured_state
                ↓
        Protocol / Constraints
                ↓
              Agent
         Goal + Planner
                ↓
           Skill Registry
                ↓
              Plan
                ↓
        Execution Manager
                ↓
      Executor / Device Adapter
                ↓
    音乐 / 动作 / 香氛 / 灯光 / 内容
                ↓
       Feedback / Memory
                ↓
          下一轮 Context
```

这里各层职责固定：

```text
Context
= 当前客观输入是什么

State Engine
= 当前用户状态如何解释

Protocol
= 什么情况下优先什么、避免什么

Agent
= 当前选什么、怎么组合、怎么排序、参数怎么设

Skill
= 系统具有什么标准化领域能力

Execution
= 如何真正执行

Adapter
= 如何把统一系统协议翻译成具体平台或设备协议

Feedback / Memory
= 执行效果如何、下一次如何调整
```

---

# 2. 总体模块化原则

当前不需要把五音、功法、香嗅、食养全部同时做深。

第一阶段可以：

```text
Music     = 深度实现
Movement  = 最小可运行
Aroma     = 最小可运行
Food      = 最小可运行
```

但必须先把“模块如何接入系统”定死。

目标是：

```text
现在细化 Music
        ↓
未来新增 Aroma / Movement / Food
        ↓
只增加模块内部实现
        ↓
Agent / Plan / Execution 主干基本不改
```

因此系统应采用：

> **Plugin + Registry + Schema + Validator**

而不是在核心代码中写大量：

```python
if skill_type == "music":
    ...
elif skill_type == "aroma":
    ...
elif skill_type == "food":
    ...
```

新增能力应当等价于：

```text
复制模块模板
↓
填写 manifest
↓
实现模块内部逻辑
↓
声明 input / output schema
↓
注册
↓
系统可用
```

---

# 3. Skill Plugin Specification

## 3.1 统一目录结构

建议：

```text
plugins/
└── skills/
    ├── music/
    ├── movement/
    ├── aroma/
    └── food/
```

每个 Skill 模块保持一致的外壳：

```text
music/
├── manifest.yaml
├── schema.py
├── service.py
├── selector.py
├── executor.py
├── resources/
└── tests/
```

后续 Aroma：

```text
aroma/
├── manifest.yaml
├── schema.py
├── service.py
├── selector.py
├── executor.py
├── resources/
└── tests/
```

真正固定的是模块外壳和 Contract，模块内部实现可以完全不同。

例如：

```text
Music
→ librosa / Essentia / 音乐索引 / Ranking

Aroma
→ 配方数据库 / 香型规则 / 香薰参数

Movement
→ 动作库 / 视频 / 姿态识别

Food
→ 节气内容 / 食材规则 / 推荐
```

Agent 不需要知道内部细节。

---

## 3.2 manifest：模块自描述

Music：

```yaml
id: music_relax
category: music

capabilities:
  - recommend_music
  - play_music

inputs:
  - user_state
  - goal
  - duration
  - available_devices

outputs:
  - recommendation
  - execution_request

output_schema: schemas/music_output.schema.json
```

Aroma：

```yaml
id: aroma_relax
category: aroma

capabilities:
  - recommend_aroma
  - control_diffuser

inputs:
  - user_state
  - goal
  - duration
  - available_devices

outputs:
  - recommendation
  - execution_request

output_schema: schemas/aroma_output.schema.json
```

Agent 看到的主要是：

```text
Skill ID
Capability
Input
Constraint
Output Type
```

而不是模块内部实现。

---

## 3.3 统一 Skill Interface

所有 Skill 至少遵守：

```python
class Skill:
    def metadata(self):
        ...

    def can_handle(self, context):
        ...

    def plan(self, context):
        ...

    def execute(self, params):
        ...
```

含义：

```text
metadata()
→ 这个 Skill 是谁、能做什么

can_handle()
→ 当前 Context 是否适合使用

plan()
→ 基于 Context 生成本 Skill 的具体参数

execute()
→ 将合法参数交给执行层
```

---

## 3.4 统一输入外壳

不同 Skill 可关注不同字段，但统一从同一个 Context / Plan Contract 中取数据。

例如：

```json
{
  "context": {},
  "goal": "relax",
  "duration_min": 20,
  "available_devices": []
}
```

避免某个 Skill 自己定义：

```json
{"hr": 82}
```

另一个又要求：

```json
{"heartRate": "82bpm"}
```

所有公共字段应由统一 Schema 定义。

---

## 3.5 输出：统一外壳 + Typed Payload

不同 Skill 的业务结果肯定不同，不应该强制所有输出内容长得完全一样。

正确方式是：

> **统一外壳，payload 按 Skill 类型定义。**

统一外壳：

```json
{
  "skill_id": "music_relax",
  "skill_type": "music",
  "status": "success",
  "output_version": "1.0",
  "payload": {}
}
```

### Music 输出

```json
{
  "skill_id": "music_relax",
  "skill_type": "music",
  "status": "success",
  "output_version": "1.0",
  "payload": {
    "track_id": "M032",
    "volume": 0.3,
    "duration_min": 20,
    "fade_in_sec": 5
  }
}
```

### Aroma 输出

```json
{
  "skill_id": "aroma_relax",
  "skill_type": "aroma",
  "status": "success",
  "output_version": "1.0",
  "payload": {
    "aroma_profile": "relax",
    "intensity": 20,
    "duration_min": 15
  }
}
```

### Movement 输出

```json
{
  "skill_id": "breathing_relax",
  "skill_type": "movement",
  "status": "success",
  "output_version": "1.0",
  "payload": {
    "exercise_id": "breathing_01",
    "duration_min": 8,
    "breath_cycle_sec": 10
  }
}
```

因此统一的是：

```text
skill_id
skill_type
status
output_version
payload
```

差异全部留在 typed payload。

---

## 3.6 Schema Validator

每个 Skill 在 `manifest.yaml` 中声明自己的输出 Schema：

```yaml
output_schema: schemas/music_output.schema.json
```

执行链：

```text
Skill 返回结果
↓
读取该 Skill 的 output_schema
↓
Validator 校验
↓
合法
→ 进入 Execution Mapper

不合法
→ 拒绝执行 / 记录错误 / 必要时重新规划
```

这样新增模块不会导致系统中的 JSON 越来越乱。

版本字段：

```json
{
  "output_version": "1.0"
}
```

用于后续：

```text
music_output v1
music_output v2
```

避免修改一个字段后直接破坏旧代码。

---

## 3.7 Skill Output 与设备 Command 分离

Skill 只描述领域结果，不应该直接关心设备协议。

Music Skill：

```json
{
  "track_id": "M032",
  "volume": 0.3
}
```

Execution Mapper 再转换成：

```json
{
  "device_id": "speaker_01",
  "action": "play_audio",
  "parameters": {
    "track_id": "M032",
    "volume": 0.3
  }
}
```

Aroma Skill：

```json
{
  "aroma_profile": "relax",
  "intensity": 20
}
```

转换：

```json
{
  "device_id": "diffuser_01",
  "action": "set_aroma",
  "parameters": {
    "profile": "relax",
    "intensity": 20
  }
}
```

统一调用链：

```text
Skill
↓
Skill-specific Output
↓
Schema Validator
↓
Execution Mapper
↓
统一 Command
↓
Device Adapter
↓
真实设备 / 模拟设备
```

---

## 3.8 Skill Registry 与自动注册

建议：

```text
Skill Registry
↓
扫描 plugins/skills/*
↓
发现 manifest.yaml
↓
校验
↓
注册 capability
```

第一版也可以手动：

```python
registry.register(MusicSkill())
registry.register(AromaSkill())
registry.register(MovementSkill())
```

后续逐步改成自动发现。

第一阶段其他模块可以使用 Stub：

```text
Aroma Skill
→ 返回固定但合法的 recommendation

Movement Skill
→ 返回预置呼吸练习

Food Skill
→ 返回预置食养建议
```

只要它们遵守相同 Contract，Agent 就可以正常编排。

---

# 4. 用户状态输入、State Engine 与高保真模拟

## 4.1 原则：模拟数据，不直接模拟结论

Wearable Simulator 不应该直接输出：

```json
{
  "state": "tired"
}
```

而应该模拟真实手表可能提供的数据：

```json
{
  "timestamp": "2026-10-02T22:30:00",
  "heart_rate": 84,
  "resting_hr": 66,
  "hrv": 31,
  "hrv_baseline": 48,
  "sleep": {
    "duration_hours": 5.6,
    "baseline_hours": 7.2
  },
  "steps_today": 10342,
  "recent_activity": {
    "type": "walking",
    "minutes_ago": 35
  }
}
```

再由 State Engine 输出：

```json
{
  "arousal": "elevated",
  "fatigue": "high",
  "recovery": "low",
  "sleep_debt": "moderate",
  "confidence": 0.82
}
```

职责必须分开：

```text
Wearable Simulator
= 模拟“测到了什么”

State Engine
= 判断“这些数据意味着什么”

Agent
= 基于状态决定“现在应该做什么”
```

---

## 4.2 User Profile 与 Current State 分离

必须区分：

```text
User Profile
≠
Current State
```

例如：

```json
{
  "profile": {
    "resting_hr_baseline": 64,
    "hrv_baseline": 52,
    "sleep_baseline": 7.4
  },
  "current": {
    "hr": 82,
    "hrv": 33,
    "sleep_last_night": 5.5
  }
}
```

判断时优先看：

```text
当前值
vs
个人基线
```

而不是：

```text
HR > 80 = 紧张
```

---

## 4.3 第一版用户状态输入

建议最小输入：

```text
Heart Rate
HRV
Sleep Duration
Steps
Recent Workout
Time
+
用户主观输入
```

主观输入建议保留：

```text
你现在更希望：

○ 放松一下
○ 准备睡觉
○ 恢复精神
○ 集中注意力
○ 活动身体
○ 我不确定
```

以及：

```text
现在感觉如何？

精力   ○○○●○
压力   ○○○○●
困倦   ○○○●○
```

原因是手表只能观察部分生理信号，不能单独区分：

```text
兴奋地看比赛
vs
紧张地准备答辩
```

---

## 4.4 手表可用数据

可考虑：

| 数据 | 对 OPC 的价值 |
|---|---|
| 当前/近期心率 | 当前激活程度辅助信息 |
| 静息心率 | 建立个人基线 |
| HRV | 恢复状态辅助指标 |
| 睡眠时间 | 核心恢复输入 |
| 睡眠阶段 | 辅助判断恢复 |
| 呼吸率 | 呼吸训练/放松反馈 |
| 步数 | 今日活动量 |
| 运动记录 | 是否刚运动 |
| Active Energy | 今日身体负荷 |
| 血氧 | 可记录，不作为第一版核心决策 |
| 腕温/体温 | 长周期趋势 |
| 时间 | 时辰与生活节律输入 |
| 久坐/活动 | 当前行为状态 |

现有接入方向：

```text
Apple
→ HealthKit

Android
→ Health Connect

Fitbit
→ Fitbit Web API

Garmin
→ Garmin Health API
```

第一版不要求全部接入；模拟器与真实 Provider 都应该输出同一套内部 Observation / Context Schema。

---

## 4.5 状态模板

Demo 可以预置：

| 状态模板 | HR | HRV | 睡眠 | 活动 | 系统期望状态 |
|---|---:|---:|---:|---|---|
| 正常放松 | 接近基线 | 接近基线 | 正常 | 中等 | stable |
| 加班疲劳 | 略高 | 偏低 | 少 | 久坐 | fatigue + tension |
| 刚运动完 | 明显高 | 暂时变化 | 正常 | 高 | physical_activation |
| 睡眠不足 | 正常/略高 | 偏低 | 明显不足 | 普通 | low_recovery |
| 午后困倦 | 正常 | 正常/略低 | 正常 | 低 | low_energy |
| 紧张状态 | 偏高 | 偏低 | 正常 | 低 | high_arousal |
| 深夜疲劳 | 略高 | 偏低 | 前夜不足 | 中等 | fatigue + sleep_pressure |
| 恢复良好 | 接近基线 | 较高 | 充足 | 中等 | good_recovery |

但 UI 选中“紧张状态”后，不直接给 Agent：

```text
user = 紧张
```

而是：

```text
选择“紧张状态”
↓
加载对应生理时间序列
↓
Wearable Simulator
↓
HR / HRV / Sleep / Steps ...
↓
State Engine
↓
structured_state
↓
Agent
```

---

## 4.6 连续时间序列

模拟不要只生成一次性快照。

例如：

```text
22:30 HR 86   HRV 30
22:31 HR 85   HRV 31
22:32 HR 83   HRV 32
22:33 HR 84   HRV 31
22:34 HR 82   HRV 34
```

Agent 开始执行：

```text
呼吸
+
低刺激音乐
+
灯光降低
```

用户状态可以按照趋势逐渐变化：

```text
22:35 HR 81   HRV 34
22:38 HR 78   HRV 37
22:42 HR 75   HRV 40
```

注意：干预只改变趋势，不应该硬编码成：

```text
播放音乐
→ HR 必然 -10
```

更自然的是：

```text
干预
+
用户基线
+
当前疲劳
+
用户配合
+
环境
+
随机扰动
→ 新状态
```

---

## 4.7 不完美传感器数据

模拟器必须允许：

```text
丢点
延迟
异常值
设备未佩戴
信号质量低
```

例如：

```json
{
  "heart_rate": null,
  "reason": "wearable_signal_lost"
}
```

或：

```json
{
  "heart_rate": 138,
  "quality": "low_confidence"
}
```

State Engine 不应因一个异常点立即改变用户状态。

---

## 4.8 双模拟环境

Demo 实际上同时模拟两个世界：

```text
                 Demo Simulator
                      │
          ┌───────────┴───────────┐
          ↓                       ↓
   User / Wearable            Smart Space
      Simulator                Simulator
          ↓                       ↓
 HR / HRV / Sleep          灯 / 音箱 / 香薰
 Steps / Activity           空调 / 加湿器
          │                       │
          └──────────┬────────────┘
                     ↓
                  Context
                     ↓
                State Engine
                     ↓
                   Agent
                     ↓
                 Skills
                     ↓
                Execution
                     ↓
          两边状态继续发生变化
```

因此 Demo 不是简单的“假硬件”，而是在模拟：

> **用户生理状态 + 环境状态 + 智能设备 + Agent 干预**

---

# 5. Context 更新与 Agent 触发策略

## 5.1 Context 可以持续变化，但 Agent 不持续调用

推荐三类触发机制同时存在：

```text
低频周期评估
+
关键事件即时触发
+
用户主动重新评估
```

建议默认：

| 层级 | 周期 | 行为 |
|---|---:|---|
| 数据采集 | 5～15 min | 更新 HR、活动、环境等；不调用 Agent |
| 状态评估 | 1 h | 汇总最近趋势，判断是否发生有意义变化 |
| Agent 完整重规划 | 最快 2～4 h 一次 | 只有状态明显变化才执行 |
| 用户主动刷新 | 随时 | 点击后立即重新评估 |
| 关键事件 | 即时 | 场景、目标、关键设备变化等 |

例如：

```text
09:00
HR/HRV 有一点变化
→ 不重新规划

10:00
状态稳定
→ 不重新规划

11:00
持续久坐 + 精力下降
→ 参数微调

12:30
进入午间 + 用户主动选择“有点困”
→ Agent 重新规划
```

---

## 5.2 用户主动重新评估

前端：

```text
当前状态
最近更新：10:32

[ 重新评估 ]
```

点击：

```text
读取最新数据
↓
State Engine
↓
比较旧状态
↓
Need Replan?
```

如果变化不明显：

```text
当前方案仍适合，无需调整
```

如果显著：

```text
Agent Replan
```

按钮建议叫：

> **重新评估**

而不是“重新生成”。

---

## 5.3 关键事件即时触发

以下事件不等待下一小时：

```text
用户主动改变目标
relax → sleep

场景改变
office → home

运动结束

用户明确反馈：
“现在很累”
“音乐不合适”

关键设备离线

当前执行失败
```

流程：

```text
Event Trigger
↓
State Engine
↓
Need Replan?
↓
必要时 Agent Replan
```

---

## 5.4 Demo / Simulation 入口

模拟功能不要放首页。

正常用户页面：

```text
首页
├── 当前状态
├── 今日方案
├── 重新评估
└── 执行
```

模拟功能放：

```text
我的
↓
设置
↓
开发 / 演示模式
```

示例：

```text
演示模式

[启用模拟环境]

虚拟时间速度
○ 实时
○ 1 min = 10 min
○ 1 min = 1 h

用户状态
○ 自动演化
○ 加班疲劳
○ 睡眠不足
○ 运动后
○ 放松状态

环境
○ 自动变化
○ 自定义

设备
☑ 音箱
☑ 灯光
☑ 香薰
☑ 空调

[ 推进 1 小时 ]
[ 推进 3 小时 ]
[ 进入下一场景 ]
```

“推进时间”比“随机模拟”更自然。

例如：

```text
10:00
↓ 推进 3 小时
13:00

期间：
步数增加
HR 变化
疲劳变化
温度变化
用户可能工作 / 进食
节气保持不变
昨晚睡眠保持不变
```

最后：

```text
13:00
State Engine 重新评估
```

---

## 5.5 自动演示模式

可以设定：

```text
现实 10 秒
=
模拟 30 分钟
```

演示：

```text
09:00
状态正常
↓
11:00
久坐 + 精力下降
↓
Agent 轻量调整
↓
14:00
午后疲劳
↓
Agent 重新规划
↓
18:00
场景切换到家
↓
生成晚间方案
```

现场演示可以使用固定随机种子，开发测试使用随机种子：

```text
Demo Mode
→ seed 固定
→ 可复现、不容易翻车

Natural Mode
→ seed 随机
→ 每次略有不同
```

---

# 6. Device Plugin 与设备可插拔

## 6.1 原则

设备不要直接写进业务逻辑，而是：

> **驱动插件 + 统一接口 + Device Registry**

建议：

```text
devices/
├── registry.py
├── base.py
├── speaker/
│   ├── mock.py
│   ├── bluetooth.py
│   └── home_assistant.py
├── light/
│   ├── mock.py
│   ├── matter.py
│   └── mqtt.py
└── diffuser/
    ├── mock.py
    ├── mqtt.py
    └── ble.py
```

---

## 6.2 统一 DeviceAdapter

```python
class DeviceAdapter:
    def discover(self):
        ...

    def get_capabilities(self):
        ...

    def get_state(self):
        ...

    def execute(self, command):
        ...
```

智能灯无论底层是 BLE、Matter、MQTT 还是 Simulator，对系统统一暴露：

```json
{
  "device_id": "light_01",
  "type": "light",
  "capabilities": [
    "power",
    "brightness",
    "color_temperature"
  ]
}
```

Agent / Execution Manager 发出的统一 Command：

```json
{
  "device_id": "light_01",
  "action": "set_brightness",
  "value": 30
}
```

底层 Adapter 翻译：

```text
MatterLightAdapter
→ Matter 指令

MQTTLightAdapter
→ MQTT topic + payload

BLELightAdapter
→ GATT write

MockLightAdapter
→ 修改模拟设备状态
```

---

## 6.3 Device Registry

```text
Device Registry
├── light_01
├── speaker_01
├── diffuser_01
└── watch_01
```

记录：

```text
设备是谁
设备类型
是否在线
有哪些 capability
使用哪个 adapter
当前状态
```

例如：

```json
{
  "device_id": "light_01",
  "adapter": "matter",
  "status": "online",
  "capabilities": [
    "power",
    "brightness"
  ]
}
```

新增设备只做三件事：

```text
1. 实现 Adapter
2. 声明 capabilities
3. 注册到 Device Registry
```

Agent、Skill、Execution Manager 原则上不修改。

---

## 6.4 新增设备示例：智能窗帘

```text
curtain/
└── matter.py
```

Capability：

```text
open
close
set_position
```

注册：

```json
{
  "device_id": "curtain_01",
  "type": "curtain",
  "capabilities": [
    "open",
    "close",
    "set_position"
  ]
}
```

系统即可使用。

因此设备可插拔可以概括成：

```text
统一 Device Schema
↓
统一 Capability
↓
Device Registry
↓
不同 Adapter Plugin
```

最终目标：

> **增加一种设备 = 增加一个插件，而不是修改整个系统。**

---

# 7. Music Skill 专项设计

Music 是第一阶段深度实现模块。

Music 内部负责：

```text
音乐资产
↓
离线分析
↓
Profile
↓
Index
↓
检索 / 过滤 / Ranking
↓
Music Skill Output
↓
Audio Execution
```

Music 不负责重新定义用户状态；它只消费已经生成好的：

```text
structured_state
+
goal
+
duration
+
preference
+
available_audio_device
```

---

## 7.1 音乐性质与用户音乐需求是两个问题

问题 A：

> 这首音乐本身是什么性质？

由：

```text
Music Analyzer
```

负责。

问题 B：

> 当前用户应该听什么性质的音乐？

由：

```text
Agent + Music Skill
```

负责。

不要让 Agent 临时分析每一首音乐。

---

## 7.2 离线音乐分析

每首音乐提前分析一次。

可提取：

| 特征 | 含义 |
|---|---|
| BPM | 快慢 |
| RMS / Loudness | 声音能量、响度 |
| Onset Rate | 节奏事件密度 |
| Beat Loudness | 鼓点/节拍冲击 |
| Spectral Centroid | 明亮/尖锐程度的声学代理 |
| Dynamic Range | 动态变化大小 |
| Vocal / Instrumental | 是否人声 |
| Key / Scale | 调式 |
| Tags | ambient、calm、energetic、meditation 等 |
| 五音标签 | 宫商角徵羽 |
| 场景标签 | 睡前、工作、冥想、呼吸等 |

工具：

```text
Essentia
→ BPM / beat / beat loudness 等

librosa
→ RMS / spectral centroid 等
```

Profile 示例：

```json
{
  "track_id": "music_032",
  "bpm": 62,
  "loudness": 0.31,
  "onset_rate": 0.18,
  "brightness": 0.24,
  "instrumental": true,
  "intensity": 0.23,
  "tags": [
    "calm",
    "ambient",
    "sleep"
  ],
  "traditional_tags": {
    "five_tone": "羽",
    "source": "expert_annotation"
  }
}
```

必须区分：

```text
声学属性
→ 自动分析

五音 / 传统功用
→ 专家标注 + 来源记录 + 人工审核

场景 / 情绪标签
→ 模型辅助 + 人工标注
```

不能因为：

```text
BPM = 60
```

就自动推出：

```text
五音 = 羽
```

---

## 7.3 Agent 产生目标音乐画像

用户 Context：

```text
HR 比个人基线偏高
HRV 比个人基线偏低
刚结束工作
22:30
主观输入：“脑子停不下来”
目标：“准备睡觉”
```

Agent 不直接选具体歌曲，而先产生：

```json
{
  "goal": "down_regulation",
  "target_music": {
    "intensity": [0.15, 0.35],
    "bpm": [55, 75],
    "onset_rate": "low",
    "brightness": "low_to_medium",
    "vocal": "prefer_instrumental",
    "duration": 20
  }
}
```

然后：

```text
Music Library
↓
按 target_music 过滤
↓
候选 20 首
↓
结合历史偏好 / 场景 / 最近播放情况重排
↓
Top 3
↓
选择最终 Track
```

因此：

```text
Agent
↓
目标音乐画像
↓
Music Skill
↓
Music Retriever
↓
Music Ranker
↓
Track ID
```

而不是把整个音乐库塞进 LLM Prompt。

---

## 7.4 两级选择

第一层：硬条件过滤。

例如睡眠：

```text
BPM 50–75
低强度
低节奏密度
无突发响度变化
偏低刺激
```

从：

```text
10000 tracks
↓
300 tracks
```

第二层：个性化 Ranking：

```text
用户历史偏好
+
最近播放情况
+
当前场景
+
传统标签
+
Feedback
```

得到：

```text
Top 20
↓
Top 3
↓
最终 Track
```

---

## 7.5 Track-level 与 Segment-level Profile

不能假设一首音乐从头到尾强度完全一致。

可进一步支持：

```json
{
  "track": "032",
  "global": {
    "intensity": 0.32
  },
  "segments": [
    {
      "start": 0,
      "end": 90,
      "intensity": 0.20
    },
    {
      "start": 90,
      "end": 180,
      "intensity": 0.28
    },
    {
      "start": 180,
      "end": 250,
      "intensity": 0.62
    }
  ]
}
```

睡眠场景可以排除后段突然变强的曲目。

第一版可先只做 Track-level，后续再升级 Segment-level。

---

## 7.6 Music Resource 目录

```text
server/data/resources/music/
├── raw/
│   ├── M001_xxx.mp3
│   └── ...
├── metadata/
│   ├── tracks.csv
│   └── download_manifest.json
├── profiles/
│   ├── M001.json
│   └── ...
└── index/
    └── music_index.json
```

职责：

```text
raw/
→ 原始音频

metadata/
→ 名称、作者、来源、License、下载状态等

profiles/
→ 离线分析结果

index/
→ Music Skill 在线检索索引
```

---

## 7.7 当前数据集状态

当前：

```text
120 条元数据
```

其中：

```text
50 条 FMA CC0
→ 可进入离线分析

50 条 Freesound
→ 完整文件需要登录
→ 暂缓，不使用试听预览代替原始文件

20 条 Musopen
→ 作品本身公版
→ 具体录音 License 需要逐条复核
→ 暂缓
```

当前资源层：

```text
server/data/resources/music/
├── raw/                 # 当前已安装 50 条 FMA CC0 MP3
├── metadata/
│   ├── tracks.csv       # 120 条元数据与授权来源
│   └── download_manifest.json
├── profiles/            # 待离线分析
└── index/               # 待生成 music_index.json
```

安装入口：

```bash
python3 scripts/install_music_dataset.py
```

脚本只自动下载来源页确认 CC0、且可以从 FMA 官方文件域名取得的曲目。

Freesound 与 Musopen 条目在：

```text
download_manifest.json
```

中标记：

```text
deferred
```

不使用试听预览或“作品公版”替代具体授权证明。

下一步：

```text
raw/*.mp3
↓
离线分析
↓
profiles/<track_id>.json
↓
构建 index/music_index.json
↓
Music Skill 检索测试
```

---

## 7.8 可用外部来源 / API

| 用途 | 方案 | 用法 |
|---|---|---|
| 天气 | Open-Meteo | 温度、湿度、天气 |
| Apple 健康 | HealthKit | iPhone / Apple Watch |
| Android 健康 | Health Connect | Android / Wear OS 聚合 |
| Fitbit | Fitbit Web API | Fitbit 数据 |
| 音乐元数据 | MusicBrainz | 歌手、歌曲、发行信息 |
| 音乐标签 | Last.fm | tag、相似内容 |
| 开放音乐 | Jamendo | 搜索、音乐、标签 |
| 音频分析 | Essentia | 本地分析 |
| 音频特征 | librosa | Python 本地分析 |

Music 第一版优先：

```text
本地合法音乐文件
+
Essentia / librosa
+
自己的 music_index.json
```

这样不依赖实时第三方 Audio Feature API。

---

# 8. Skill 编排与执行展示

假设 Context：

```text
22:30
刚结束工作
睡眠不足
压力主观评分 4/5
目标：准备睡觉
```

Agent Plan：

```json
{
  "goal": "prepare_for_sleep",
  "plan": [
    {
      "skill": "ziwu_context",
      "action": "get_time_guidance"
    },
    {
      "skill": "breathing",
      "action": "slow_breathing",
      "duration": 480
    },
    {
      "skill": "five_tone_music",
      "action": "select_music",
      "intensity": 0.25,
      "duration": 1200
    },
    {
      "skill": "aroma",
      "action": "set_diffuser",
      "intensity": 20
    }
  ]
}
```

系统内部：

```text
Agent
 │
 ├── ziwu_context
 │      ↓
 │   晚间调摄 Context
 │
 ├── breathing
 │      ↓
 │   8 min slow breathing
 │
 ├── music
 │      ↓
 │   track_032
 │
 └── aroma
        ↓
    diffuser intensity=20
```

前端不要直接展示 JSON，而是：

```text
今晚 · AI 调摄方案

✓ 已读取当前状态
  睡眠 5h48m · 今日活动偏高

✓ 时辰调摄
  当前进入晚间放松阶段

● 呼吸调节
  8 分钟
  [开始]

● 五音音景
  20 分钟
  低强度 · 慢节奏
  ▶ 正在播放

● 空间香氛
  舒缓模式 · 20%
  [设备已连接]
```

可以额外提供：

```text
[查看 AI 编排]
```

展开：

```text
Context
   ↓
State Engine
   ↓
Goal
   ↓
Protocol / Constraints
   ↓
Planner
   ↓
┌────────────┬─────────────┬────────────┐
│ Breathing  │ Music Skill │ Aroma Skill│
└────────────┴─────────────┴────────────┘
        ↓          ↓             ↓
     Screen     Speaker       Diffuser
```

这样可以直接证明：

> 系统不是一个“聊天机器人讲传统文化”，而是在做 Context-aware、Agent 编排、Skill 可插拔、设备可接入的调摄系统。

---

# 9. 第一阶段开发边界

第一阶段优先完成：

```text
1. Skill Plugin Specification
2. Music Skill 深度实现
3. State Engine 最小实现
4. Wearable / User Simulator
5. Device Registry + Simulator Adapter
6. Aroma / Movement 最小 Stub Skill
7. Trigger Gate / 重新评估机制
8. Agent Plan + Validator
9. Execution Manager
10. 完整端到端 Demo
```

不需要为了完整度提前做：

```text
所有五类 Skill 深度实现
大规模 RAG
复杂知识图谱
复杂 Multi-Agent
强化学习
大量真实设备适配
微服务
Kubernetes
```

判断标准：

> **新增 Skill、设备、数据源时，是否主要通过“新增模块/Adapter + 注册”，而不是修改核心主干。**

如果可以做到这一点，当前模块化设计就是成功的。

---

# 10. 最终统一结构

建议逐步收敛成：

```text
server/
├── core/
│   ├── context/
│   ├── state/
│   ├── protocol/
│   ├── agent/
│   ├── execution/
│   └── feedback/
│
├── plugins/
│   ├── skills/
│   │   ├── music/
│   │   ├── movement/
│   │   ├── aroma/
│   │   └── food/
│   │
│   ├── devices/
│   │   ├── speaker/
│   │   ├── light/
│   │   ├── diffuser/
│   │   └── wearable/
│   │
│   └── llm/
│
├── simulator/
│   ├── users/
│   ├── wearable/
│   ├── environment/
│   ├── devices/
│   └── scenarios/
│
├── data/
│   └── resources/
│       ├── music/
│       ├── movement/
│       ├── aroma/
│       └── food/
│
└── main.py

contracts/
├── context.schema.json
├── state.schema.json
├── skill.schema.json
├── plan.schema.json
├── command.schema.json
├── execution.schema.json
└── feedback.schema.json
```

最终关系：

```text
外部数据 / Simulator
        ↓
     Adapter
        ↓
     Context
        ↓
   State Engine
        ↓
 Trigger / Protocol
        ↓
      Agent
        ↓
 Skill Registry
        ↓
 Typed Skill Output
        ↓
 Schema Validator
        ↓
 Execution Mapper
        ↓
 Unified Command
        ↓
 Device Adapter
        ↓
真实设备 / 模拟设备
        ↓
 Feedback
```

这套结构保证：

```text
Music 可以先做深
Aroma 可以以后接
Movement 可以以后接
Food 可以以后接
真实硬件可以以后替换 Simulator
模型供应商也可以以后替换
```

但系统主干不需要随着每次扩展反复重写。
