# OPC 身心疗愈 Demo：和香香道嗅觉疗愈 Skill 专项设计

## 1. 模块定位

Aroma Skill 负责将：

```text
香材
香型
和香配伍
传统来源
空间使用方式
```

转化为：

> **可检索的 Aroma Profile + 可执行的设备参数。**

整体链路：

```text
Aroma Resources
↓
Structured Aroma Profile
↓
Safety Filter
↓
Aroma Retriever
↓
Aroma Ranker
↓
Aroma Skill Output
↓
Diffuser Executor
↓
BLE / MQTT / HTTP / Simulator Adapter
↓
Feedback
```

---

## 2. 模块边界

Aroma Skill 负责：

```text
选择哪个香型 / 配方 Profile
设置强度
设置持续时间
适配当前香薰设备能力
输出设备控制请求
```

不负责：

```text
疾病治疗
药物替代
自动生成未经审核的复杂配方
直接操作 BLE payload
```

---

## 3. 输入

```json
{
  "goal": "relax",
  "duration_min": 20,
  "user_state": {
    "arousal": 0.72,
    "fatigue": 0.61
  },
  "environment": {
    "scene": "bedroom",
    "room_size": "small"
  },
  "preference": {
    "liked_profiles": [
      "woody"
    ],
    "disliked_profiles": [
      "strong_floral"
    ]
  },
  "constraints": {
    "scent_sensitive": false
  },
  "available_devices": [
    "diffuser_01"
  ]
}
```

---

## 4. Aroma Profile

每个可用香型 / 和香方案必须结构化。

```json
{
  "aroma_id": "aroma_001",
  "name": "晚间舒缓香型",
  "category": "relax",
  "sensory_tags": [
    "woody",
    "soft",
    "low_stimulation"
  ],
  "default_intensity": 20,
  "intensity_range": [
    10,
    35
  ],
  "default_duration_min": 20,
  "scene_tags": [
    "bedroom",
    "meditation"
  ],
  "constraints": {
    "scent_sensitive_max_intensity": 10
  },
  "source_refs": [
    "source_xxx"
  ]
}
```

---

## 5. 数据分层

Aroma 数据至少分三层。

### 5.1 文化知识层

```text
香文化来源
传统配伍描述
香材出处
使用场景
```

---

### 5.2 产品 Aroma Profile

用于软件直接调用：

```text
aroma_id
sensory_tags
scene_tags
intensity_range
duration
device_requirements
```

---

### 5.3 安全 / 用户限制

独立字段：

```text
过敏 / 敏感
孕妇等特殊人群限制（如有可靠来源）
宠物环境限制（如适用）
最大强度
最大持续时间
通风要求
```

Demo 第一阶段不需要把所有复杂医学禁忌全部自动化。

原则：

> 没有可靠依据的限制不自动生成；不确定时选择更保守参数或不执行。

---

## 6. 第一阶段不做自由配方生成

第一版不建议：

```text
LLM
↓
现场生成“XX克 + XX克 + XX克”的新配方
```

更稳的是：

```text
经过整理的 Aroma Profile Library
↓
Agent / Aroma Skill 选择
↓
参数化执行
```

即：

```text
选择已有 Profile
+
调整强度 / 时间
```

而不是生成未知配方。

---

## 7. 两级选择

第一层：

> **Hard Filter**

根据：

```text
用户敏感信息
设备能力
空间
时长
最大强度
可用香型
```

排除不适合项。

---

第二层：

> **Ranking**

考虑：

```text
Goal
当前状态
时间 Protocol
用户偏好
历史反馈
场景
最近是否使用
```

得到：

```text
Top 3 Aroma Profiles
↓
最终一个
```

---

## 8. Agent 产生 Aroma Target

Agent 不需要知道具体设备协议。

Agent 只产生：

```json
{
  "aroma_target": {
    "goal": "down_regulation",
    "stimulation": "low",
    "intensity_max": 25,
    "duration_min": 20,
    "preferred_tags": [
      "woody",
      "soft"
    ]
  }
}
```

Aroma Skill 再从资源库选择实际：

```text
aroma_001
```

---

## 9. Aroma Skill Output

```json
{
  "skill_id": "aroma_relax",
  "skill_type": "aroma",
  "status": "success",
  "output_version": "1.0",
  "payload": {
    "aroma_id": "aroma_001",
    "intensity": 20,
    "duration_min": 20,
    "execution_required": true
  }
}
```

---

## 10. Execution Command

Execution Mapper：

```text
Aroma Output
↓
Device Capability Match
↓
Canonical Command
```

例如：

```json
{
  "device_id": "diffuser_01",
  "action": "set_aroma",
  "parameters": {
    "profile_id": "aroma_001",
    "intensity": 20,
    "duration_min": 20
  }
}
```

底层：

```text
SimulatorAdapter
MQTTAdapter
BLEAdapter
HTTPAdapter
```

自行翻译。

---

## 11. 设备能力差异

不同香薰机可能只支持：

```text
on / off
```

也可能支持：

```text
intensity
duration
cartridge
profile
```

因此必须 Capability-driven。

例如：

```json
{
  "device_id": "diffuser_01",
  "type": "diffuser",
  "capabilities": [
    "power",
    "intensity",
    "duration"
  ]
}
```

如果设备没有：

```text
profile
```

则不能发送：

```text
set_profile
```

Execution Mapper 负责降级：

```text
profile + intensity
↓
设备只支持 power
↓
只执行 on + timer
```

---

## 12. 高保真 Simulator

香薰模拟不能：

```text
off → on
香味浓度 0 → 20
```

而应该模拟空间惯性：

```text
启动
↓
设备延迟
↓
香气浓度逐渐上升
↓
维持
↓
关闭
↓
香气逐渐衰减
```

例如：

```text
0
4
8
13
17
20
20
18
15
11
7
3
```

内部状态：

```json
{
  "power": true,
  "target_intensity": 20,
  "estimated_room_intensity": 14,
  "remaining_liquid_percent": 63,
  "running_seconds": 386
}
```

---

## 13. 异常模拟

支持：

```text
device_offline
low_liquid
command_timeout
unsupported_capability
user_stop
```

例如：

```text
Agent Plan
→ Aroma

执行失败：
diffuser_offline

Execution Manager
→ FALLBACK

最终：
继续 Music + Breathing
```

---

## 14. Resource 目录

```text
server/data/resources/aroma/
├── metadata/
│   ├── aromas.csv
│   └── materials.csv
├── profiles/
│   ├── aroma_001.json
│   └── ...
├── formulas/
│   └── approved/
├── sources/
│   └── ...
└── safety/
    └── constraints.yaml
```

Skill：

```text
plugins/skills/aroma/
├── manifest.yaml
├── schema.py
├── service.py
├── selector.py
├── mapper.py
└── tests/
```

---

## 15. Feedback

```json
{
  "aroma_id": "aroma_001",
  "completed": true,
  "rating": 4,
  "intensity_feedback": "too_strong",
  "preference": "like"
}
```

下一次：

```text
intensity 20
↓
用户多次反馈 too_strong
↓
个人默认强度调整为 12～15
```

Memory 只记录偏好与参数趋势。

---

## 16. API

```text
POST /api/skills/aroma/recommend
POST /api/devices/{id}/commands
POST /api/skills/aroma/feedback
```

Recommend：

```json
{
  "goal": "relax",
  "duration_min": 20,
  "scene": "bedroom"
}
```

返回：

```json
{
  "aroma_id": "aroma_001",
  "intensity": 20,
  "duration_min": 20
}
```

---

## 17. 测试重点

```text
没有香薰设备时不能生成不可执行 Plan

设备只支持 on/off 时正确降级

用户 scent_sensitive 时强度受限

低液量能够上报

设备离线触发 fallback

输出通过 Schema

用户主动 Stop 能立即停止

Feedback 能影响下一次 Ranking
```

---

## 18. 第一阶段范围

第一版：

```text
10～20 个 Aroma Profile
+
场景 / 感官标签
+
基础安全限制
+
Diffuser Simulator
+
intensity / duration 控制
+
设备离线 / 低液量模拟
+
Feedback
```

暂不做：

```text
自由生成复杂和香配方
自动医疗功效判断
真实化学浓度模型
大规模香材知识图谱
```

---

## 19. 核心定义

```text
Aroma Resource
= 香文化 / 香材基础资料

Aroma Profile
= 可以直接被软件调用的香型方案

Aroma Skill
= 当前应该选哪种 Profile + 参数

Diffuser Executor
= 如何让设备真正执行

Feedback
= 用户觉得强不强、喜欢不喜欢
```
嗅觉疗愈这块，我不会把它做成“AI 根据用户状态生成一个香方”，也不会只是做一个香文化知识库。我会把它做成：

> **结构化香型/和香资源库 + Aroma Skill 推荐引擎 + 智能香薰控制 API + 香薰设备 Adapter + 空间扩散模拟 + 用户反馈闭环。**

这正好对应官方对这一方向的描述：“传统和香配伍，香药同源”，产品形态是“和香配方数据库、智能香薰控制 API”，落地到家居、办公、康养民宿、睡眠场馆，并要求最终证明能力可以模块化、可插拔地接入硬件和场景。西客松XiHack2026-企业真实命题赛道参赛创作与提交指南…

整个链路我会设计成：

```text
用户状态
+
时间 / 节气
+
场景 / 空间
+
用户偏好与限制
+
当前可用香薰设备
        ↓
      Agent
        ↓
产生 Aroma Target
        ↓
    Aroma Skill
        ↓
安全过滤 → 香型检索 → Ranking
        ↓
得到 Aroma Profile + 参数
        ↓
  Execution Manager
        ↓
 Diffuser Executor
        ↓
   Device Adapter
        ↓
模拟香薰机 / 真实香薰机
        ↓
空间香氛状态变化
        ↓
用户反馈
        ↓
下一次个性化调整
```

### 1. 第一件事：先把“香”从文章变成机器能调用的数据

原始资料可能是：

```text
沉香
檀香
荷香
传统和香配伍
某种使用场景
某段文化来源
```

这些如果只是放在 Markdown/RAG 里，Agent 很难稳定执行。

所以我会做两层数据。

第一层是原始文化知识：

```text
sources/
├── 香材资料
├── 和香资料
├── 香文化资料
└── 来源与授权
```

负责回答：

```text
这个东西从哪里来？
传统文化怎么描述？
依据是什么？
```

第二层才是真正的软件资产：

```text
Aroma Profile
```

例如：

```json
{
  "aroma_id": "aroma_001",
  "name": "晚间舒缓香型",

  "category": "relax",

  "sensory_tags": [
    "woody",
    "soft",
    "low_stimulation"
  ],

  "scene_tags": [
    "bedroom",
    "meditation",
    "hotel"
  ],

  "time_tags": [
    "evening",
    "late_night"
  ],

  "default_intensity": 20,

  "intensity_range": [
    10,
    30
  ],

  "default_duration_min": 20,

  "source_refs": [
    "source_013",
    "source_027"
  ]
}
```

这样软件看到的不是：

> “沉香有怎样怎样的传统文化内涵……”

而是：

```text
aroma_001

适合：
relax
late_night
bedroom

强度：
10~30

默认：
20
```

这就从“知识”变成了“能力”。

---

### 2. 香材、配方、香型，我会分开

这里特别容易乱。

我会至少定义三个概念：

```text
Material
= 单个香材

Formula
= 多种材料构成的已审核配方

Aroma Profile
= 产品真正可以调用的香氛方案
```

比如：

```text
沉香
檀香
荷花相关香材
```

属于：

```text
Material
```

某个传统和香配伍属于：

```text
Formula
```

但是最后给软件调用的应该是：

```text
aroma_evening_relax_001
```

这是：

```text
Aroma Profile
```

为什么还要再加这一层？

因为设备未必真的能够按照传统配方比例现场配香。

现实中的智能香薰机可能只是：

```text
香氛胶囊 A
香氛胶囊 B
香氛胶囊 C
```

或者：

```text
精油仓 1
精油仓 2
```

所以：

```text
文化 Formula
↓
产品 Aroma Profile
↓
设备 Cartridge / Channel
```

必须解耦。

---

### 3. 第一版不让 LLM 自由“配香”

这是我认为很重要的一条。

不要：

```text
用户说睡不着
↓
LLM：
沉香 3g + 檀香 2g + XXX 1g
```

这种方案一是安全风险大，二是无法验证，三是现实设备也不一定能执行。

第一版应该：

```text
专家整理 / 资料整理
↓
建立 10~20 个审核后的 Aroma Profile
↓
AI 从里面选择
```

Agent 可以决定：

```text
我需要：
低刺激
木质
晚间
20 分钟
```

但具体选哪个：

```text
aroma_001
```

由 Aroma Skill 从已有资源里找。

也就是：

```text
Agent
= 决定需求

Aroma Skill
= 找具体方案

Resource Library
= 提供可信候选
```

而不是让 LLM 发明配方。

---

### 4. Agent 先输出 Aroma Target，而不是直接控制香薰机

假设当前：

```text
时间：22:30
场景：卧室

Arousal = 0.76
Fatigue = 0.71

Goal = prepare_for_sleep

用户偏好：
喜欢木质
不喜欢浓烈花香
```

Agent 不应该直接输出：

```text
启动香薰机 27%
```

而应该输出类似：

```json
{
  "aroma_target": {
    "goal": "down_regulation",

    "stimulation": "low",

    "preferred_tags": [
      "woody",
      "soft"
    ],

    "avoid_tags": [
      "strong_floral"
    ],

    "intensity_max": 25,

    "duration_min": 20
  }
}
```

然后 Aroma Skill 接管。

---

### 5. Aroma Skill 先做 Hard Filter

这一步不要让 LLM 决定。

例如资源库有 20 个 Profile。

先根据：

```text
用户明确不喜欢
敏感信息
设备是否支持
当前香氛胶囊是否存在
强度上限
场景
时间限制
```

确定性过滤。

例如：

```text
20 个 Aroma Profile

↓ 去除用户 dislike
16

↓ 去除当前设备没有对应香氛
8

↓ 去除强度范围不适合
6

↓ 去除场景不匹配
4
```

最后才 Ranking。

---

### 6. Ranking 再决定“哪个更适合现在”

排序考虑：

```text
Agent Target
+
当前时间
+
场景
+
用户历史偏好
+
最近有没有使用过
+
过去反馈
+
Protocol
```

例如：

```text
1. aroma_001  score 0.87
2. aroma_008  score 0.81
3. aroma_003  score 0.74
```

最终：

```text
aroma_001
```

参数：

```text
intensity = 18
duration = 20 min
```

---

### 7. 输出仍然遵守我们统一的 Skill Schema

例如：

```json
{
  "skill_id": "aroma_relax",
  "skill_type": "aroma",

  "status": "success",
  "output_version": "1.0",

  "payload": {
    "aroma_id": "aroma_001",
    "intensity": 18,
    "duration_min": 20,
    "execution_required": true
  }
}
```

这里和 Music 是同一个“统一外壳 + Typed Payload”。

所以将来模块再多也不会乱。

---

### 8. 到这里还没有涉及具体香薰机

然后进入 Execution。

```text
Aroma Skill Output
↓
Execution Mapper
```

转换为统一设备命令：

```json
{
  "device_id": "diffuser_01",

  "action": "set_aroma",

  "parameters": {
    "profile_id": "aroma_001",
    "intensity": 18,
    "duration_min": 20
  }
}
```

之后：

```text
Diffuser Executor
↓
Device Adapter
```

真实底层可能是：

```text
SimulatorAdapter
MQTTAdapter
BLEAdapter
HTTPAdapter
Matter / Home Assistant Adapter
```

上层完全不需要知道。

---

### 9. 不同香薰机能力差别很大，所以必须 Capability-driven

例如香薰机 A：

```json
{
  "capabilities": [
    "power"
  ]
}
```

只能：

```text
开
关
```

香薰机 B：

```json
{
  "capabilities": [
    "power",
    "intensity",
    "timer"
  ]
}
```

香薰机 C：

```json
{
  "capabilities": [
    "power",
    "intensity",
    "timer",
    "cartridge_select"
  ]
}
```

所以 Agent 不能写死：

```text
切换到沉香
强度 18%
持续 20 分钟
```

因为 A 根本做不到。

应该：

```text
Aroma Skill
↓
Execution Mapper
↓
读取 Device Capability
↓
产生设备真正能执行的命令
```

比如同一个 Aroma Plan：

```text
A 设备
→ on + 软件 timer

B 设备
→ intensity 18 + timer 20min

C 设备
→ cartridge 2 + intensity 18 + timer 20min
```

这样以后换香薰机不影响 Aroma Skill。

这正是你前面强调的“后面接新设备不要改核心代码”。

---

### 10. Demo 里面香薰机要模拟得像真的

这个是嗅觉模块很适合展示的一点。

不能：

```text
点击启动
↓
香气强度立即从 0 → 18
```

现实空间不是这样的。

应该模拟：

```text
设备启动
↓
1~数秒启动延迟
↓
香气逐渐释放
↓
空间浓度逐渐上升
↓
达到相对稳定
↓
设备关闭
↓
残留香气逐渐衰减
```

比如：

```text
分钟    空间香氛水平

0       0
1       3
2       6
3       10
5       14
8       17
12      18
20      18

关闭

22      15
25      11
30      6
35      2
```

当然这个值只是：

> Demo 内部的相对模拟强度。

不是现实化学浓度，更不能包装成科学测量。

---

### 11. Simulator 中香薰设备需要自己的 State

例如：

```json
{
  "device_id": "diffuser_01",

  "power": true,

  "selected_profile": "aroma_001",

  "target_intensity": 18,

  "estimated_room_intensity": 13,

  "remaining_liquid_percent": 61,

  "running_seconds": 420,

  "status": "running"
}
```

然后 Simulator Engine 每个 tick 更新：

```text
remaining liquid ↓

room intensity
→ 慢慢接近 target

关闭后
→ 慢慢 decay
```

这就是我们之前说的：

> Mock 不是假数据，而是模拟真实设备行为。

---

### 12. 甚至可以让环境影响香气

如果你想让 Demo 更真实，可以加一些非常简单的环境因素：

```text
房间大小
通风
空调
门窗
```

比如：

```text
small_room
→ 上升快

large_room
→ 上升慢

window_open
→ 衰减快

air_conditioner_high
→ 扩散方式变化
```

内部不需要做 CFD 那么复杂。

一个简单模型就够：

```text
香气变化
=
设备释放
-
自然衰减
-
通风衰减
```

形式上例如：

```text
next_intensity
=
current_intensity
+
emission_rate
-
decay_rate
```

评委看到就很容易理解：

> 这不是 UI 上假装控制一个香薰机，而是真正按照设备状态和空间状态跑起来。

---

### 13. 香嗅是最适合体现“硬件可插拔”的模块之一

比如现场 Demo：

```text
设备管理

✓ 智能音箱
✓ 智能灯
✓ 香薰机
✓ 手表
```

把：

```text
香薰机
```

关掉。

Agent 再规划：

```text
Available Skills
Aroma Skill 存在

但是：

Required Capability
diffuser 不存在
```

因此：

```text
Aroma 不进入最终可执行 Plan
```

然后重新开启：

```text
diffuser_01 online
```

下一次：

```text
Aroma Skill
→ 可执行
```

这个现场演示特别适合说明：

> Skill 和 Device 是解耦的。

---

### 14. 也可以做设备故障

例如 Agent 生成：

```text
Music
+
Breathing
+
Aroma
```

执行两分钟后：

```text
diffuser_01
→ OFFLINE
```

Execution Manager 收到：

```json
{
  "device_id": "diffuser_01",
  "event": "offline"
}
```

然后：

```text
Aroma Execution
→ FAILED
```

但不是整个 Plan 崩掉。

而是：

```text
Music      正常继续
Movement   正常继续
Aroma      停止
```

必要时：

```text
Trigger Gate
→ 判断是否值得 Replan
```

这也体现软件工程完整性。

---

### 15. Aroma Feedback 不应该只是“有效/无效”

嗅觉非常主观。

所以更重要的是记录：

```text
喜欢不喜欢
太浓 / 太淡
是否舒适
是否提前关闭
使用多久
```

例如：

```json
{
  "aroma_id": "aroma_001",

  "completion": 0.75,

  "rating": 4,

  "preference": "like",

  "intensity_feedback": "too_strong",

  "comfort": 4,

  "stopped_early": true
}
```

下一次：

```text
用户喜欢 aroma_001
但是连续两次说 too_strong
```

那就：

```text
Profile 不变

强度：
18
↓
14
```

这个个性化就很自然。

而不是说：

> “AI 发现你体质适合沉香。”

第一阶段没有足够依据，不应该这么讲。

---

### 16. 用户状态怎么参与

比如手表发现：

```text
Arousal 0.76
Fatigue 0.68
```

晚上：

```text
Protocol
→ prefer low stimulation
```

于是 Agent：

```text
Music Target
→ low stimulation

Movement Target
→ breathing

Aroma Target
→ soft / low intensity
```

然后三个 Skill 各自找到具体资源。

形成：

```text
22:30 晚间放松方案

Music
舒缓音景
20 min

Movement
基础吐纳
8 min

Aroma
aroma_001
intensity 14
20 min

Light
brightness 25%
```

这才是整个系统的价值。

不是：

```text
音乐疗愈 App
+
功法 App
+
香薰控制 App
```

四个模块各干各的。

而是：

> 同一个 Agent 根据 Context，把不同传统文化能力组合成一个完整 Session。

---

### 17. 前端我会怎么展示

正常用户界面不应该展示：

```text
Aroma Skill
Profile ID
Ranking Score
MQTT Command
```

用户看到的是：

```text
今晚的空间调节

木质柔和香气
低强度 · 20 分钟

当前设备：
卧室香薰机

强度
────●────
14%

剩余
18:32

[暂停] [停止]
```

可以附一个：

```text
为什么推荐？
```

展开：

```text
当前处于晚间
+
你的目标是放松
+
你过去偏好低强度木质香型
```

这已经足够。

---

### 18. 开发/评委模式才展示技术信息

例如：

```text
Aroma Skill

Target:
low_stimulation

Candidate:
aroma_001 0.87
aroma_008 0.81
aroma_003 0.74

Selected:
aroma_001

Device:
diffuser_01

Capabilities:
power
intensity
timer

Adapter:
SimulatorAdapter

Command:
set_aroma
```

这样现场既能看产品，又能证明：

```text
API
Skill
Schema
Adapter
Device
```

确实存在。

---

### 19. API 最终可以直接对外提供

比如：

```text
POST /api/skills/aroma/recommend
```

输入：

```json
{
  "goal": "relax",

  "state": {
    "arousal": 0.72,
    "fatigue": 0.64
  },

  "scene": "bedroom",

  "duration_min": 20,

  "preferences": {
    "liked_tags": [
      "woody"
    ]
  }
}
```

输出：

```json
{
  "aroma_id": "aroma_001",
  "intensity": 14,
  "duration_min": 20
}
```

第三方酒店甚至可以只用这个 API。

然后：

```text
酒店自己的系统
↓
调用 OPC Aroma API
↓
拿到 aroma profile
↓
控制自己的香薰设备
```

或者使用我们完整的：

```text
Aroma API
+
Device Adapter
```

---

### 20. 数据目录我会这样放

```text
server/
├── data/
│   └── resources/
│       └── aroma/
│           ├── materials/
│           │   └── materials.csv
│           │
│           ├── formulas/
│           │   └── approved/
│           │
│           ├── profiles/
│           │   ├── aroma_001.json
│           │   ├── aroma_002.json
│           │   └── ...
│           │
│           ├── metadata/
│           │   └── aromas.csv
│           │
│           ├── safety/
│           │   └── constraints.yaml
│           │
│           └── sources/
│
└── plugins/
    └── skills/
        └── aroma/
            ├── manifest.yaml
            ├── schema.py
            ├── service.py
            ├── filter.py
            ├── selector.py
            ├── mapper.py
            └── tests/
```

设备则独立：

```text
plugins/
└── adapters/
    └── devices/
        ├── simulator/
        ├── mqtt/
        ├── ble/
        └── http/
```

绝对不要把：

```text
BLE 代码
```

写进：

```text
aroma/service.py
```

---

### 21. 第一版我建议做到什么程度

我会控制在：

```text
10～20 个 Aroma Profile
+
结构化标签
+
文化来源
+
基础用户限制
+
Hard Filter
+
简单 Ranking
+
统一 Aroma API
+
Diffuser Simulator
+
power / intensity / duration
+
空间强度渐变模拟
+
offline / low liquid / stop
+
Feedback
```

不要第一版做：

```text
几百味香材知识图谱
AI 自由配伍
复杂药理推断
医学疗效判断
化学扩散仿真
几十种真实设备协议
```

最终最重要的是跑通这条：

```text
用户晚上压力较高
↓
Agent 判断需要低刺激环境
↓
Aroma Skill 选择审核后的柔和香型
↓
根据历史反馈把强度从 18 调成 14
↓
Diffuser Executor
↓
Simulator / 真实香薰机
↓
空间香气逐渐建立
↓
用户觉得“还是稍浓”
↓
Feedback
↓
下次进一步降低
```

这条链跑通，嗅觉模块就已经不是“推荐一款香”，而是一个完整的：

> **可被 Agent 调用、可对外提供 API、可接真实智能香薰硬件、能够根据场景和个人反馈持续参数化调整的数字香嗅能力模块。**

而这正是官方“和香配方数据库 + 智能香薰控制 API + 可插拔硬件场景”这个方向最值得体现的部分。西客松XiHack2026-企业真实命题赛道参赛创作与提交指南…