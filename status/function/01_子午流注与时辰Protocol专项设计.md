# OPC 身心疗愈 Demo：子午流注与时辰 Protocol 专项设计

## 1. 模块定位

子午流注方向在系统中不建议简单做成一个与 Music、Aroma 平级的“内容 Skill”。

它更适合承担：

> **时间 / 节气 / 时段 → 领域规则 → Prefer / Avoid / Constraint → 影响 Agent 编排**

即：

```text
Clock / Calendar / Location
            ↓
    Temporal Context Builder
            ↓
   Solar Term / 时段 / 时辰
            ↓
     Temporal Protocol Engine
            ↓
 Prefer / Avoid / Constraint
            ↓
            Agent
```

因此其主要身份是：

```text
Context Provider
+
Protocol Provider
```

必要时可以额外暴露一个：

```text
time_guidance Skill
```

用于向用户解释当前时段的文化调摄建议，但核心决策逻辑仍放在 Protocol 层。

---

## 2. 模块边界

本模块负责：

```text
当前本地时间
日期
星期
昼夜阶段
节气
传统时辰
时间相关文化规则
时段偏好 / 避免项
```

不负责：

```text
判断用户是否疲劳
判断用户是否焦虑
直接选音乐
直接控制香薰机
直接决定功法
直接生成医疗建议
```

这些分别属于：

```text
State Engine
Music / Movement / Aroma / Food Skill
Agent
```

---

## 3. 输入

统一输入：

```json
{
  "datetime": "2026-10-02T22:30:00+08:00",
  "timezone": "Asia/Shanghai",
  "location": {
    "country": "CN",
    "city": "Xi'an"
  },
  "user_state": {
    "arousal": 0.72,
    "fatigue": 0.68,
    "recovery": 0.37
  },
  "goal": "prepare_for_sleep"
}
```

其中：

### 必需输入

```text
datetime
timezone
```

### 可选输入

```text
location
user_state
goal
scene
```

时间计算必须以：

```text
local datetime + timezone
```

为准。

不能直接以服务器 UTC 时间代替用户实际时间。

---

## 4. 时间信息分层

建议将时间信息拆成四层。

### 4.1 绝对时间

```text
2026-10-02 22:30
```

用于：

```text
日志
排序
缓存
跨日判断
```

---

### 4.2 日常时间段

例如：

```text
early_morning
morning
noon
afternoon
evening
late_night
```

这是产品层最稳定、最容易使用的时间语义。

---

### 4.3 传统时辰

统一输出：

```text
子
丑
寅
卯
辰
巳
午
未
申
酉
戌
亥
```

例如：

```json
{
  "traditional_period": {
    "id": "hai",
    "name": "亥时",
    "start": "21:00",
    "end": "23:00"
  }
}
```

---

### 4.4 节气 / 季节 Context

例如：

```json
{
  "seasonal": {
    "solar_term": "寒露",
    "season": "autumn",
    "days_from_term": 2
  }
}
```

节气是慢变量。

不能因为用户点击一次“模拟”按钮就随机改变。

只有虚拟时间真正跨越节气边界时才更新。

---

## 5. 文化知识数字化

传统资料不能直接作为长文本 Prompt 使用。

应转成：

```text
Source
↓
Structured Rule
↓
Protocol
```

例如：

```yaml
id: late_night_low_stimulation

condition:
  time_period:
    - late_night

effects:
  prefer:
    - low_stimulation
    - quiet_environment
    - gentle_breathing
    - relaxing_audio

  avoid:
    - high_intensity
    - vigorous_activity

priority: 60
source_refs:
  - source_xxx
```

传统时辰规则：

```yaml
id: traditional_hai_period

condition:
  traditional_period:
    - hai

effects:
  tags:
    - night_regulation
    - low_stimulation

priority: 40
source_refs:
  - source_xxx
```

重要原则：

> 传统文化规则、产品规则、安全规则分开存储，不混为一个 Prompt。

---

## 6. Rule / Protocol 类型

建议至少分为：

```text
time/
├── daily_period/
├── traditional_period/
├── seasonal/
├── scene_time/
└── safety/
```

例如：

```text
daily_period
→ 晚间降低刺激

traditional_period
→ 时辰文化解释

seasonal
→ 节气相关内容偏好

scene_time
→ 午休 / 睡前 / 工作间歇

safety
→ 某些高强度活动在特定条件下禁止
```

---

## 7. Rule Match

运行时：

```text
Current Temporal Context
↓
Rule Matcher
↓
Matched Protocols
↓
Conflict Resolver
↓
Temporal Constraints
```

例如：

```json
{
  "prefer": [
    "low_stimulation",
    "relaxing_audio",
    "gentle_breathing"
  ],
  "avoid": [
    "high_intensity_movement"
  ],
  "tags": [
    "late_night",
    "hai_period",
    "autumn"
  ]
}
```

---

## 8. 冲突处理

可能同时命中：

```text
用户目标：提神
时间：22:30
```

此时：

```text
用户 Goal
vs
晚间低刺激 Protocol
```

不能简单覆盖。

建议优先级：

```text
Safety Constraint
>
明确用户限制
>
场景硬约束
>
用户 Goal
>
产品 Protocol
>
传统文化偏好
```

传统文化规则默认属于：

```text
Prefer / Avoid
```

而不是绝对医学禁令。

---

## 9. 输出 Schema

统一输出外壳：

```json
{
  "module_id": "temporal_protocol",
  "module_type": "protocol",
  "status": "success",
  "output_version": "1.0",
  "payload": {}
}
```

Payload：

```json
{
  "time_context": {
    "period": "late_night",
    "traditional_period": "hai",
    "solar_term": "寒露",
    "season": "autumn"
  },
  "constraints": {
    "prefer": [
      "low_stimulation",
      "relaxing_audio",
      "gentle_breathing"
    ],
    "avoid": [
      "high_intensity"
    ]
  },
  "matched_protocols": [
    "late_night_low_stimulation",
    "traditional_hai_period"
  ]
}
```

---

## 10. Agent 如何使用

Agent 输入：

```text
structured_state
+
temporal_context
+
matched_protocols
+
available_skills
+
available_devices
```

例如：

```text
State:
高疲劳 + 高唤醒

Time:
22:30 / late_night

Protocol:
prefer low_stimulation

Available:
Music
Breathing
Aroma
Light
```

Agent 输出：

```text
8 分钟呼吸
+
20 分钟低刺激音乐
+
降低灯光
+
低强度香氛
```

时辰模块不直接决定：

```text
track_id = M032
```

它只告诉 Agent：

```text
应该倾向什么
应该避免什么
```

---

## 11. API

建议：

```text
POST /api/context/time
POST /api/protocols/time/evaluate
```

请求：

```json
{
  "datetime": "2026-10-02T22:30:00+08:00",
  "timezone": "Asia/Shanghai"
}
```

返回：

```json
{
  "period": "late_night",
  "traditional_period": "hai",
  "solar_term": "寒露",
  "prefer": [
    "low_stimulation"
  ]
}
```

---

## 12. 数据目录

```text
server/
├── protocols/
│   ├── time/
│   │   ├── daily_period/
│   │   ├── traditional_period/
│   │   └── safety/
│   │
│   └── seasonal/
│       ├── solar_terms/
│       └── seasonal_rules/
│
└── data/
    └── resources/
        └── temporal/
            ├── sources/
            ├── mappings/
            └── metadata/
```

---

## 13. Simulation 接入

Simulation World 只控制：

```text
virtual_clock
```

例如：

```text
当前 10:00
↓
推进 3 小时
↓
13:00
```

系统自然重新计算：

```text
period
traditional_period
solar_term
```

而不是直接随机修改这些字段。

Demo 支持：

```text
推进 1 小时
推进 3 小时
推进到晚上
推进到下一天
```

---

## 14. Trigger 策略

时间变化并不意味着每分钟都触发 Agent。

建议：

```text
时间持续推进
↓
Temporal Context 更新
↓
是否跨越有意义边界？
```

有意义边界：

```text
进入新的主要时段
跨传统时辰
跨节气
用户 Goal 与时间约束冲突
```

然后：

```text
普通小时变化
→ 不重规划

跨关键时段
→ State / Protocol 重新评估

重大约束变化
→ Agent Replan
```

---

## 15. 测试重点

必须测试：

```text
23:59 → 00:00 跨日

时区变化

21:00 / 23:00 时辰边界

节气边界

缺少 location

服务器时间与用户 timezone 不一致

模拟时间快速推进

多条 Protocol 同时命中

Protocol 冲突优先级
```

---

## 16. 第一阶段范围

第一版完成：

```text
本地时间 / timezone
+
日常时段
+
十二时辰
+
二十四节气
+
10～20 条时间/节气 Protocol
+
Agent 可读取 Prefer / Avoid
+
Simulation 时间推进
```

暂不做：

```text
复杂命理推演
医疗诊断
穴位治疗处方
大量未经核验的传统规则自动生成
```

---

## 17. 模块核心定义

```text
Temporal Context
= 现在是什么时间环境

Temporal Protocol
= 在这个时间环境下应该优先 / 避免什么

Agent
= 结合用户状态和其他 Skill 决定具体方案
```

最终链路：

```text
Clock / Calendar
↓
Temporal Context
↓
Protocol Match
↓
Prefer / Avoid / Constraint
↓
Agent
↓
Music / Movement / Aroma / Food
```
我会把“子午流注”做成一个**时间驱动的 Protocol Engine**，而不是普通的内容 Skill。因为它本质上不是“输出一个动作”，而是在回答：

> **现在是什么时间环境？在这个时间条件下，哪些调摄方式应该优先，哪些应该降低优先级？**

官方对这个方向的定义也是“子午流注时辰经络调理”，产品形态明确写了“**子午流注控制协议模块、时辰化调理方案引擎**”，并希望接入穿戴设备、按摩仪、艾灸盒、智能家居、睡眠场景。西客松XiHack2026-企业真实命题赛道参赛创作与提交指南…  
这和我们现在架构里的 `Protocol = 什么情况下应该优先什么、避免什么` 正好对应。粘贴的 Markdown (1)

我会这样做。

## 1. 先把它定位成“时间上下文 + 时间规则”

整体链路：

```text
系统时间
+
用户时区
+
日期
+
地域
        ↓
Temporal Context Builder
        ↓
当前时段
传统时辰
节气
季节
        ↓
Temporal Protocol Engine
        ↓
Prefer / Avoid / Constraint
        ↓
Agent
        ↓
Music / Movement / Aroma / Food
```

所以：

```text
子午流注模块
≠ 直接告诉用户做什么

子午流注模块
= 给 Agent 提供“时间条件”
```

比如：

```text
现在 22:30
↓
系统判断进入晚间时段
+
传统时辰 Context
↓
Protocol 输出：
prefer:
  low_stimulation
  breathing
  relaxing_audio

avoid:
  high_intensity
```

Agent 再结合用户状态决定：

```text
呼吸 8 min
+
低强度音乐 20 min
+
低强度香氛
```

---

## 2. 第一层：Temporal Context Builder

先把所有“时间信息”统一算出来。

输入：

```json
{
  "datetime": "2026-10-02T22:30:00+08:00",
  "timezone": "Asia/Shanghai",
  "location": {
    "country": "CN",
    "city": "Xi'an"
  }
}
```

输出：

```json
{
  "date": "2026-10-02",
  "time": "22:30",

  "period": "late_night",

  "traditional_period": {
    "name": "亥时",
    "start": "21:00",
    "end": "23:00"
  },

  "season": "autumn",

  "solar_term": "寒露"
}
```

这里要区分几个时间尺度：

| 数据 | 变化速度 |
|---|---|
| 当前时间 | 分钟级 |
| 上午/下午/晚上 | 小时级 |
| 十二时辰 | 约两小时一个区间 |
| 日期 | 天级 |
| 节气 | 半月级 |
| 季节 | 月级 |

这样模拟的时候就不会出现：

```text
点一下模拟
寒露 → 霜降 → 立冬
```

这种明显不自然的情况。

---

## 3. 第二层：把传统理论从文章变成结构化 Rule

这一步才是“文化内核数字化”。

不要：

```text
Agent
↓
读一篇《子午流注介绍》
↓
自己理解
↓
自由发挥
```

应该提前整理：

```text
原始资料
↓
人工抽取
↓
Structured Rule
↓
Protocol
```

例如：

```yaml
id: protocol_late_night

condition:
  period:
    - late_night

effects:
  prefer:
    - low_stimulation
    - breathing
    - relaxing_audio

  avoid:
    - vigorous_movement

priority: 60

source_refs:
  - source_001
```

真正涉及传统时辰的规则也一样：

```yaml
id: protocol_hai_period

condition:
  traditional_period:
    - hai

effects:
  tags:
    - night_regulation

  prefer:
    - quiet_activity

priority: 40

source_refs:
  - source_017
```

这样每条规则都有：

```text
condition
effects
priority
source
```

以后可查、可审计、可调整。

---

## 4. 不把“传统理论”直接当绝对规则

这里我会特意分三层。

```text
Safety Constraint
Product Rule
Traditional Preference
```

例如：

```text
Safety
> 用户明确限制
> 场景限制
> 用户 Goal
> 产品规则
> 传统文化 Prefer/Avoid
```

因为可能出现：

```text
时间：22:30
传统规则倾向安静

但是用户：
正在夜班
目标 = 保持清醒
```

不能因为传统时辰规则就强制用户：

```text
必须睡觉
```

更合理：

```text
传统 Protocol：
prefer low stimulation

用户 Goal：
stay_alert

Agent：
折中生成低负荷提神方案
```

所以子午流注主要提供：

> **soft constraint / preference**

而不是绝对命令。

---

## 5. Protocol Matcher

运行时非常简单：

```text
Current Context
↓
Rule Matcher
↓
找出所有满足 condition 的 Protocol
↓
Conflict Resolver
↓
输出统一 Constraint
```

例如同时命中：

```text
late_night
hai_period
autumn
home
```

最后融合：

```json
{
  "matched_protocols": [
    "protocol_late_night",
    "protocol_hai_period",
    "protocol_autumn"
  ],

  "prefer": [
    "low_stimulation",
    "breathing",
    "relaxing_audio"
  ],

  "avoid": [
    "high_intensity"
  ],

  "tags": [
    "late_night",
    "hai",
    "autumn"
  ]
}
```

Agent 不需要知道每条文化资料怎么来的，只消费这个结构化结果。

---

## 6. Agent 怎么使用它

假设用户当前：

```text
22:30

HR 比基线 +12%
HRV 比基线 -20%
昨晚只睡 5.6h

Goal:
准备睡觉
```

State Engine：

```text
Arousal = 0.72
Fatigue = 0.76
Recovery = 0.35
```

Temporal Protocol：

```text
prefer:
low_stimulation
breathing
relaxing_audio

avoid:
high_intensity
```

设备：

```text
音箱
灯
香薰机
手机
```

Agent 最终可以得到：

```text
Step 1
灯光 60% → 30%

Step 2
8min 呼吸

Step 3
20min 低强度音乐

Step 4
低强度香氛
```

所以：

```text
State Engine
回答：
“人现在怎么样”

子午流注 Protocol
回答：
“现在这个时间有什么偏好”

Agent
回答：
“综合以后具体做什么”
```

这三个职责要严格分开。

---

## 7. 子午流注不应该自己选 Track 或功法

例如它不能直接返回：

```json
{
  "music": "M032",
  "movement": "breathing_003"
}
```

它应该返回：

```json
{
  "prefer": [
    "low_intensity_music",
    "gentle_breathing"
  ]
}
```

然后：

```text
Music Skill
↓
自己选 M032

Movement Skill
↓
自己选 breathing_003
```

这样以后 Music 数据库换了，子午流注模块完全不用改。

这就是模块化。

---

## 8. 可以单独暴露一个解释 API

系统内部：

```text
POST /api/protocols/time/evaluate
```

输入：

```json
{
  "datetime": "2026-10-02T22:30:00+08:00",
  "timezone": "Asia/Shanghai"
}
```

返回：

```json
{
  "period": "late_night",
  "traditional_period": "hai",
  "solar_term": "寒露",

  "prefer": [
    "low_stimulation",
    "breathing"
  ],

  "avoid": [
    "high_intensity"
  ]
}
```

第三方智能家居也可以直接用这个 API：

```text
酒店系统
↓
OPC Time Protocol API
↓
返回晚间模式建议
↓
酒店自己的设备系统执行
```

这就非常符合官方所谓：

> “子午流注控制协议模块 / 时辰化调理方案引擎”。西客松XiHack2026-企业真实命题赛道参赛创作与提交指南…

---

## 9. 如果接智能硬件，可以怎么玩

例如智能家居：

```text
22:00
↓
Time Protocol
↓
进入晚间模式
↓
Agent
↓
灯光降低
+
音乐切换
+
香氛降低
```

按摩仪：

```text
Time Context
+
User State
↓
Agent
↓
Movement / Relaxation Plan
↓
Massage Device Skill
```

艾灸盒这类设备则要更严格：

```text
Protocol
↓
Safety Filter
↓
Device Capability
↓
只有满足安全规则才允许执行
```

不能因为“到了某个时辰”就自动启动高风险设备。

---

## 10. Simulation 怎么做

你前面的模拟系统正好特别适合展示子午流注。

不要：

```text
[随机子午流注]
```

而应该：

```text
[推进 1 小时]
[推进 3 小时]
[推进到晚上]
```

例如：

```text
18:00
↓
推进 3 小时
↓
21:00
```

系统自动：

```text
evening
↓
late_night

traditional_period
↓
发生变化
```

于是：

```text
Temporal Context Changed
↓
Protocol Re-evaluate
```

但不一定直接调用 Agent。

---

## 11. 时间变化也要有 Trigger Gate

例如：

```text
22:10 → 22:20
```

虽然时间变化了，但：

```text
period 没变
traditional_period 没变
solar_term 没变
```

那么：

```text
NO REPLAN
```

如果：

```text
20:59 → 21:01
```

跨越重要时间边界：

```text
Protocol Re-evaluate
```

如果新的 Protocol 对当前 Plan 有明显影响：

```text
Agent Replan
```

所以：

```text
Clock 更新
↓
Temporal Context 更新
↓
关键时间边界改变？
        ↓
      NO
      保持

        ↓ YES
Protocol Re-evaluate
↓
当前 Plan 是否仍合适？
        ↓
      YES → 保持
      NO  → Replan
```

这样不会每分钟烧一次模型。

---

## 12. UI 怎么呈现

首页不要给用户显示：

```text
Protocol ID
Rule Matcher
```

可以显示：

```text
当前时间环境

22:30 · 亥时
寒露 · 秋

今晚建议：
降低环境刺激
适合轻柔呼吸与舒缓音景
```

然后下面：

```text
AI 已结合：
当前状态
+
时间环境
+
设备
+
你的目标

生成今晚方案
```

用户想了解时可以展开：

```text
为什么这样安排？
```

显示：

```text
你当前处于晚间时段，
同时最近恢复状态较低，
因此本次方案优先低刺激活动。
```

不要展示模型思维链，只展示结构化理由。

---

## 13. 数据目录我会这样放

```text
server/
├── protocols/
│   ├── time/
│   │   ├── daily_period/
│   │   ├── traditional_period/
│   │   └── safety/
│   │
│   └── seasonal/
│       ├── solar_terms/
│       └── seasonal_rules/
│
└── data/
    └── resources/
        └── temporal/
            ├── sources/
            ├── mappings/
            └── metadata/
```

代码：

```text
core/
└── protocol/
    ├── temporal_context.py
    ├── matcher.py
    ├── resolver.py
    └── schema.py
```

---

## 14. 第一版我会做到什么程度

不会一上来把传统理论做成几百条规则。

第一版：

```text
① 时间 / timezone

② 上午 / 下午 / 晚间 / 深夜

③ 十二时辰映射

④ 二十四节气计算

⑤ 10～20 条经过整理的时间 Protocol

⑥ Prefer / Avoid 输出

⑦ Agent 能消费这些 Constraint

⑧ Simulation 支持时间推进

⑨ 跨关键时间节点时触发重新评估

⑩ UI 能解释当前时辰和推荐依据
```

已经足够。

---

## 15. 后面再继续扩

后续才增加：

```text
更完整的子午流注知识

更多传统出处

地域差异

节气 × 时辰组合

用户长期作息规律

设备联动策略

时段推荐历史反馈
```

而不影响：

```text
Agent
Music
Movement
Aroma
Food
```

因为接口早已经固定。

---

最终我会把子午流注模块定义成：

> **一个把“当前时间、时辰、节气等文化时间信息”转换成机器可使用的 Prefer / Avoid / Constraint 的时辰化 Protocol Engine。**

真正的产品价值不是：

> “告诉用户现在是亥时。”

而是：

```text
现在是什么时间
↓
这意味着什么调摄偏好
↓
结合这个人的实时状态
↓
Agent 应该如何调整当前方案
↓
音乐 / 功法 / 香氛 / 食养 / 智能设备随之变化
```

这样才真正对应官方要求的“**文化内核数字化 + 控制协议模块 + 时辰化调理方案引擎 + 可插拔接入硬件与场景**”。西客松XiHack2026-企业真实命题赛道参赛创作与提交指南…