# OPC 身心疗愈 Demo：道家功法与身心同调 Skill 专项设计

## 1. 模块定位

Movement Skill 负责把：

```text
站桩
吐纳
静坐
导引
轻运动
呼吸训练
```

等内容从“文章 / 视频课程”转化为：

> **可被 Agent 检索、选择、参数化、执行和反馈的标准化动作能力。**

整体链路：

```text
Movement Resources
↓
Structured Exercise Profile
↓
Safety Filter
↓
Movement Retriever
↓
Movement Ranker
↓
Movement Skill Output
↓
Display / Camera / Haptic Executor
↓
Feedback
```

---

## 2. 模块边界

Movement Skill 负责：

```text
选择什么练习
练习持续多久
动作步骤
节奏参数
动作难度
执行媒介
动作完成反馈
```

不负责：

```text
诊断疾病
判断用户整体健康状态
自行读取 BLE 原始数据
直接控制任意硬件协议
替代医生/康复师
```

输入必须来自统一：

```text
structured_state
Context
available_devices
user_constraints
```

---

## 3. 输入

```json
{
  "goal": "relax",
  "duration_min": 10,
  "user_state": {
    "arousal": 0.71,
    "fatigue": 0.62,
    "activity_load": 0.35
  },
  "constraints": {
    "standing_allowed": true,
    "camera_allowed": true,
    "space": "small"
  },
  "available_devices": [
    "phone_display",
    "phone_camera",
    "watch_haptic"
  ]
}
```

可选用户限制：

```text
不适合站立
空间狭小
不使用摄像头
只做呼吸
最大时长
动作强度偏好
```

---

## 4. Exercise Profile

每个功法 / 动作必须结构化。

例如：

```json
{
  "exercise_id": "breathing_001",
  "name": "基础慢呼吸",
  "category": "breathing",
  "difficulty": 1,
  "intensity": 0.15,
  "duration_min": [5, 10],
  "required_space": "minimal",
  "posture": [
    "sitting",
    "standing"
  ],
  "requires_camera": false,
  "steps": [
    {
      "id": 1,
      "instruction": "保持自然坐姿",
      "duration_sec": 30
    },
    {
      "id": 2,
      "instruction": "按节奏进行呼吸",
      "duration_sec": 300
    }
  ],
  "contraindications": [],
  "source_refs": [
    "source_xxx"
  ]
}
```

---

## 5. 数据内容分层

必须区分：

### 5.1 文化来源

```text
原始典籍
课程
专家资料
公开文献
```

只负责：

```text
出处
原始描述
文化解释
```

---

### 5.2 产品化动作模板

负责：

```text
动作步骤
时长
节奏
难度
场景
所需空间
执行媒介
```

---

### 5.3 安全限制

独立字段：

```text
不适用条件
停止条件
最大强度
需要专业指导的动作
```

不能把安全限制埋在一段长文本里。

---

## 6. 第一阶段动作分类

建议先做四类：

```text
movement/
├── breathing/
├── standing/
├── gentle_movement/
└── meditation/
```

第一版重点：

```text
Breathing
Gentle Movement
Meditation
```

站桩只做基础、低风险版本。

暂不做：

```text
高强度动作
复杂武术套路
高风险拉伸
疾病康复训练
```

---

## 7. 两级选择

第一层：

> **硬过滤**

根据：

```text
时长
空间
设备
姿势限制
安全限制
当前负荷
```

例如：

```text
用户疲劳高
+
空间小
+
只有 8 分钟
```

排除：

```text
高强度
大空间
20 分钟以上
```

---

第二层：

> **Ranking**

考虑：

```text
Goal
当前状态
历史完成率
用户偏好
当前时间
最近是否做过
Protocol Prefer / Avoid
```

得到：

```text
Top 3 Exercise
↓
最终选一个或组合
```

---

## 8. Agent 如何产生 Movement Target

Agent 不直接生成完整动作步骤。

它先产生：

```json
{
  "movement_target": {
    "goal": "down_regulation",
    "intensity_max": 0.25,
    "duration_min": 8,
    "preferred_categories": [
      "breathing",
      "gentle_movement"
    ],
    "posture": [
      "sitting"
    ]
  }
}
```

Movement Skill 再检索已有标准动作。

这样避免 LLM 临时编造不存在的功法。

---

## 9. Movement Skill Output

统一外壳：

```json
{
  "skill_id": "movement_relax",
  "skill_type": "movement",
  "status": "success",
  "output_version": "1.0",
  "payload": {}
}
```

Payload：

```json
{
  "exercise_id": "breathing_001",
  "duration_min": 8,
  "intensity": 0.15,
  "execution_mode": "guided",
  "guidance": {
    "display": true,
    "audio_prompt": true,
    "haptic": true
  }
}
```

---

## 10. Execution

Movement 输出可映射到：

```text
DisplayExecutor
→ 视频 / 动画 / 文字步骤

AudioExecutor
→ 语音 / 节奏提示

HapticExecutor
→ 手表 / 手机震动节奏

CameraExecutor
→ 动作识别
```

例如：

```text
Movement Skill
↓
Execution Mapper
↓
Display + Camera + Haptic
```

---

## 11. 动作识别

如果启用摄像头：

```text
Camera
↓
Pose Estimator
↓
Keypoints
↓
Movement Evaluator
↓
Completion / Pose Quality
```

不要让 LLM 直接看每一帧判断动作。

第一阶段可以使用：

```text
人体关键点模型
+
规则判断
```

例如：

```text
肩部角度
膝关节角度
身体中心偏移
动作持续时间
```

输出：

```json
{
  "exercise_id": "movement_003",
  "completion": 0.84,
  "pose_quality": 0.76,
  "confidence": 0.91,
  "issues": [
    "movement_too_fast"
  ]
}
```

---

## 12. 无摄像头模式

必须支持：

```text
camera = false
```

此时：

```text
Display Guidance
+
Timer
+
User Confirm
+
Wearable / Haptic
```

这样 Movement Skill 不绑定摄像头。

---

## 13. Resource 目录

```text
server/data/resources/movement/
├── metadata/
│   └── exercises.csv
├── profiles/
│   ├── breathing_001.json
│   └── ...
├── media/
│   ├── video/
│   ├── images/
│   └── audio/
├── pose_templates/
│   └── ...
└── sources/
    └── ...
```

Skill：

```text
plugins/skills/movement/
├── manifest.yaml
├── schema.py
├── service.py
├── selector.py
├── evaluator.py
├── executor.py
└── tests/
```

---

## 14. Feedback

最小 Feedback：

```json
{
  "exercise_id": "breathing_001",
  "completed": true,
  "completion": 0.93,
  "difficulty": 2,
  "user_rating": 4,
  "comfort": 4,
  "skip_reason": null
}
```

有摄像头时附加：

```text
pose_quality
动作错误
节奏稳定性
```

用于下一次 Ranking。

---

## 15. API

```text
POST /api/skills/movement/recommend
POST /api/skills/movement/start
POST /api/skills/movement/feedback
```

Recommend：

```json
{
  "goal": "relax",
  "duration_min": 8,
  "user_state": {
    "fatigue": 0.68,
    "arousal": 0.71
  }
}
```

返回：

```json
{
  "exercise_id": "breathing_001",
  "duration_min": 8,
  "execution_mode": "guided"
}
```

---

## 16. Simulator

模拟模式支持：

```text
动作开始
↓
完成进度增长
↓
偶尔暂停
↓
动作质量轻微波动
↓
完成 / 跳过
```

例如：

```text
0% → 20% → 42% → pause → 60% → 88% → complete
```

摄像头模拟：

```text
pose_quality = 0.82
confidence = 0.93
```

而不是固定：

```text
movement_done = true
```

---

## 17. 测试重点

```text
没有摄像头能否执行

时间不足能否正确过滤

用户不适合站立时是否排除站立动作

动作不存在时是否拒绝

输出是否通过 Schema

Execution 中断后能否恢复

用户主动 Skip 是否记录

摄像头丢帧是否影响流程

低置信度是否不做强结论
```

---

## 18. 第一阶段范围

第一阶段：

```text
10～20 个结构化 Exercise
+
Breathing / Meditation / Gentle Movement
+
Display 引导
+
Timer
+
Haptic 模拟
+
可选 Pose Estimation
+
Feedback
```

暂不做：

```text
完整动作课程平台
复杂动作生成
疾病康复处方
高风险姿态纠正
```

---

## 19. 核心定义

```text
Movement Resource
= 标准动作资产

Movement Profile
= 动作的结构化描述

Movement Skill
= 当前应该选择哪个动作

Movement Executor
= 如何指导用户完成

Movement Feedback
= 完成得怎么样
```
那就更简单，而且我认为更适合你们当前 Demo。

把“摄像头动作识别”整个从第一版删掉，身心同调模块改成：

> **状态感知 + 功法推荐 + 多模态引导 + 可穿戴反馈 + 用户主观反馈**

核心链路：

```text
手表 / 手机状态
+
时间 / 场景
+
用户目标
        ↓
State Engine
        ↓
Agent
        ↓
Movement Skill
        ↓
选择标准功法
        ↓
动画 / 视频 / 音频 / 振动引导
        ↓
手表状态变化 + 完成情况
        ↓
Feedback
```

重点就不再是：

```text
“你动作做得标准不标准”
```

而是：

```text
“现在适合做什么”
“怎么引导你完成”
“过程中状态有没有变化”
“你主观感觉怎么样”
```

这实际上更符合你们整个产品方向。

第一版功法我会分三类：

```text
movement/
├── breathing/        吐纳 / 呼吸
├── meditation/       静坐 / 心斋
└── gentle_movement/  简单导引 / 舒展
```

站桩可以保留，但只作为：

```text
视频 / 动画 / 图文引导
+
计时
+
用户确认完成
```

而不是实时姿态纠正。

执行层因此变成：

```text
Movement Skill
        ↓
Execution Mapper
        ↓
┌──────────────┬──────────────┬──────────────┐
↓              ↓              ↓
Display       Audio         Haptic
动画/视频      语音/音效       手机/手表振动
```

例如一个 8 分钟吐纳：

```text
第 0～1 分钟
调整坐姿 / 放松

第 1～7 分钟
呼吸节奏引导

吸气
→ 动画扩张
→ 手表轻振

呼气
→ 动画收缩
→ 手表双轻振

第 7～8 分钟
自然呼吸 / 收束
```

这个交互其实已经足够完整。

功法 Profile 也可以进一步简化成：

```json
{
  "exercise_id": "breathing_001",
  "name": "晚间基础吐纳",
  "category": "breathing",

  "goal_tags": [
    "relax",
    "pre_sleep"
  ],

  "intensity": 0.15,
  "duration_min": 8,

  "posture": "sitting",

  "execution": {
    "display": true,
    "audio": true,
    "haptic": true
  },

  "steps": [
    {
      "type": "prepare",
      "duration_sec": 60
    },
    {
      "type": "breathing_cycle",
      "duration_sec": 360,
      "inhale_sec": 4,
      "hold_sec": 1,
      "exhale_sec": 5
    },
    {
      "type": "finish",
      "duration_sec": 60
    }
  ]
}
```

这样一个功法实际上已经变成了一个“可执行协议”。

这一点很重要：

> 功法不是文章，而是一组可以被软件执行的时序参数。

比如：

```text
Exercise
=
动作步骤
+
持续时间
+
呼吸节奏
+
提示方式
+
媒体资源
+
用户限制
```

这样 Agent 才真正能调用它。

用户状态仍然可以来自手表，例如：

```text
开始前：

HR = 86
HRV = 30
Fatigue = 0.71
Arousal = 0.76
```

Agent 判断：

```text
高疲劳
+
高唤醒
+
晚上
```

于是目标：

```json
{
  "movement_target": {
    "goal": "down_regulation",
    "intensity_max": 0.2,
    "duration_min": 8,
    "preferred_categories": [
      "breathing",
      "meditation"
    ]
  }
}
```

Movement Skill 从功法库中找到：

```text
breathing_001
```

执行过程中，我们可以继续采集：

```text
HR
HRV
呼吸练习进度
暂停次数
是否提前结束
```

例如：

```text
开始：
HR 86

4 分钟：
HR 82

结束：
HR 79
```

再让用户回答：

```text
现在感觉如何？

紧张程度：
4 → 2

舒适程度：
4 / 5

是否愿意再次使用：
是
```

所以最终反馈不是“动作准确率”，而是：

```json
{
  "exercise_id": "breathing_001",

  "completion": 1.0,

  "sensor_feedback": {
    "hr_before": 86,
    "hr_after": 79
  },

  "subjective_feedback": {
    "tension_before": 4,
    "tension_after": 2,
    "comfort": 4,
    "rating": 5
  }
}
```

这样反而跟你们整个状态闭环更一致：

```text
状态
↓
推荐
↓
执行
↓
状态变化
↓
反馈
↓
下一次调整
```

而且还能和 Music、Aroma 很自然地组合：

```text
晚间 25 分钟方案

0～2 min
灯光降低

2～10 min
吐纳
Movement Skill

2～25 min
舒缓音乐
Music Skill

2～20 min
低强度香氛
Aroma Skill
```

于是整个方案不是几个孤立模块，而是：

```text
                     Agent Plan
                         │
       ┌─────────────────┼─────────────────┐
       ↓                 ↓                 ↓
Movement Skill      Music Skill       Aroma Skill
       │                 │                 │
       ↓                 ↓                 ↓
呼吸动画/振动          音频播放          香薰设备
       │                 │                 │
       └─────────────────┼─────────────────┘
                         ↓
                  Feedback / State
```

另外，不用摄像头后，设备 Capability 也简单很多。

功法模块只需要：

```text
display
audio
haptic
wearable_sensor
```

比如：

```json
{
  "skill_id": "breathing_001",

  "requirements": {
    "display": true,
    "audio": false,
    "haptic": false,
    "camera": false
  }
}
```

以后甚至可以：

```text
只有手机
→ 动画引导

手机 + 手表
→ 动画 + 振动

手机 + 音箱
→ 动画 + 音频

手机 + 手表 + 音箱
→ 全部能力
```

同一个 Skill 根据设备能力降级执行。

所以我会把之前专项设计里的这些全部删掉：

```text
CameraExecutor
Pose Estimator
Keypoints
Pose Quality
动作角度判断
摄像头丢帧
姿态置信度
```

替换成：

```text
Guidance Engine
Session Runtime
Timer
Haptic Pattern
Audio Cue
Wearable Observation
Completion Tracking
Subjective Feedback
```

最终这个模块更准确的名字甚至可以叫：

> **Movement & Mindfulness Skill**

或者中文：

> **功法与身心同调模块**

它的核心不是“动作识别”，而是：

> **把传统吐纳、静坐、导引等内容数字化为可被 Agent 编排、由手机/手表执行和反馈的标准化身心调摄协议。**

我认为这比加摄像头更符合你们当前的整体系统。