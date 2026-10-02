# OPC 身心疗愈 Demo：节气食养与生活调摄 Skill 专项设计

## 1. 模块定位

Food / Lifestyle Skill 负责把：

```text
二十四节气
食养文化
季节性食材
生活调摄建议
```

转化为：

> **可检索、可组合、可解释、可个性化的结构化内容能力。**

与 Music / Aroma 不同，它第一阶段主要是：

```text
Content Execution
```

而不是硬件控制。

整体：

```text
Season / Weather / User Preference
↓
Food & Lifestyle Resources
↓
Safety Filter
↓
Candidate Retrieval
↓
Ranking
↓
Food Skill Output
↓
Content Executor
↓
App / 小程序展示
↓
Feedback
```

---

## 2. 模块边界

负责：

```text
季节 / 节气相关内容推荐
食材候选
饮食建议
饮水 / 作息 / 生活建议
生成购物清单 / 菜单建议
```

不负责：

```text
疾病治疗
医学营养处方
替代营养师
对慢性病患者自行调整饮食治疗方案
```

产品边界保持：

```text
Wellness
Lifestyle
传统文化体验
一般生活建议
```

---

## 3. 输入

```json
{
  "datetime": "2026-10-02T12:00:00+08:00",
  "seasonal": {
    "solar_term": "寒露",
    "season": "autumn"
  },
  "environment": {
    "temperature_c": 15,
    "humidity": 58,
    "weather": "cloudy"
  },
  "user": {
    "goal": "daily_wellness",
    "dietary_preferences": [
      "light"
    ],
    "allergies": [
      "peanut"
    ],
    "excluded_foods": [
      "spicy"
    ]
  },
  "scene": {
    "meal": "dinner",
    "available_time_min": 30
  }
}
```

---

## 4. 数据层分离

Food 模块尤其需要区分三类内容。

### 4.1 传统文化层

例如：

```text
节气文化
传统食养记载
地域饮食传统
```

保存：

```text
原始来源
出处
原文摘要
适用节气
```

---

### 4.2 产品内容层

真正供软件使用：

```text
食材
菜品
饮品
生活建议
准备时间
难度
场景标签
季节标签
```

---

### 4.3 安全 / 现代限制层

例如：

```text
用户过敏
明确忌口
饮食偏好
设备 / 烹饪条件
```

传统文化描述与现代营养 / 安全信息必须分字段，不混成一个结论。

---

## 5. Resource Profile

食材：

```json
{
  "ingredient_id": "ingredient_001",
  "name": "山药",
  "season_tags": [
    "autumn"
  ],
  "solar_term_tags": [
    "寒露",
    "霜降"
  ],
  "food_tags": [
    "staple",
    "mild"
  ],
  "allergen_tags": [],
  "source_refs": [
    "source_xxx"
  ]
}
```

菜品：

```json
{
  "recipe_id": "recipe_001",
  "name": "山药粥",
  "ingredients": [
    "ingredient_001",
    "rice"
  ],
  "meal_tags": [
    "breakfast",
    "dinner"
  ],
  "duration_min": 30,
  "difficulty": 1,
  "season_tags": [
    "autumn"
  ]
}
```

生活建议：

```json
{
  "advice_id": "lifestyle_001",
  "category": "hydration",
  "season_tags": [
    "autumn"
  ],
  "content_template": "..."
}
```

---

## 6. 第一层：Hard Filter

先过滤：

```text
过敏原
明确忌口
用户饮食选择
时间限制
食材不可用
场景不适用
```

例如：

```text
用户 peanut allergy
↓
所有含 peanut 的候选直接删除
```

这一步不能交给 LLM 自由判断。

---

## 7. 第二层：Context Retrieval

根据：

```text
节气
季节
天气
用餐时段
Goal
```

检索候选。

例如：

```text
寒露
+
气温下降
+
晚餐
+
用户偏清淡
```

得到：

```text
Candidate Ingredients
Candidate Recipes
Lifestyle Advice
```

---

## 8. 第三层：Ranking

考虑：

```text
用户偏好
历史喜欢 / 跳过
准备时间
复杂度
当前已有食材
最近是否重复
```

得到：

```text
Top Ingredients
Top Recipes
Top Lifestyle Advice
```

---

## 9. Agent 的职责

Agent 不直接从零编一个“养生食谱”。

建议 Agent 产生：

```json
{
  "food_target": {
    "meal": "dinner",
    "style": "light",
    "duration_max_min": 30,
    "seasonal_priority": true,
    "recommendation_count": 3
  }
}
```

Food Skill 再从已有结构化资源中检索。

LLM 可以负责：

```text
把结构化结果组织成自然语言
解释为什么推荐
生成简洁的用户展示文案
```

但不能绕过：

```text
allergy filter
dietary constraints
```

---

## 10. Food Skill Output

```json
{
  "skill_id": "seasonal_food",
  "skill_type": "food",
  "status": "success",
  "output_version": "1.0",
  "payload": {
    "solar_term": "寒露",
    "recommendations": [
      {
        "type": "recipe",
        "id": "recipe_001",
        "name": "山药粥"
      }
    ],
    "lifestyle_advice": [
      "lifestyle_001"
    ]
  }
}
```

---

## 11. 展示层

Food 第一版主要通过：

```text
ContentExecutor
```

展示：

```text
今日节气
推荐食材
推荐菜品
生活建议
为什么推荐
来源说明
```

例如：

```text
寒露 · 今日生活建议

推荐：
山药粥

原因：
符合当前节气内容标签
+
用户偏好清淡
+
准备时间 ≤ 30 分钟
```

不要写成疾病治疗结论。

---

## 12. 未来扩展到真实产品

同一 Food Skill 后续可以接：

```text
生鲜电商
→ 商品搜索

智能冰箱
→ 当前库存

酒店餐厅
→ 菜单

社区康养
→ 餐饮计划

购物清单
→ To-do / Order
```

例如：

```text
Food Skill
↓
ingredient_id
↓
Commerce Adapter
↓
真实商品
```

但第一版不需要实现下单。

---

## 13. Resource 目录

```text
server/data/resources/food/
├── ingredients/
│   └── ingredients.csv
├── recipes/
│   └── recipes.json
├── lifestyle/
│   └── advice.json
├── seasonal/
│   └── solar_term_mapping.yaml
├── safety/
│   ├── allergens.yaml
│   └── constraints.yaml
└── sources/
    └── ...
```

Skill：

```text
plugins/skills/food/
├── manifest.yaml
├── schema.py
├── service.py
├── selector.py
├── filter.py
├── renderer.py
└── tests/
```

---

## 14. 是否需要 RAG

第一阶段不需要大型 RAG。

优先：

```text
结构化数据
+
Rule
+
Filter
+
Retriever
```

RAG 适合后续：

```text
用户问：
“为什么寒露推荐这些？”

↓
检索原始文化资料
↓
Citation-grounded Explanation
```

即：

```text
决策
→ 结构化规则

解释
→ RAG
```

不要反过来让 RAG 自由决定用户吃什么。

---

## 15. API

```text
POST /api/skills/food/recommend
GET /api/resources/food/{id}
POST /api/skills/food/feedback
```

请求：

```json
{
  "solar_term": "寒露",
  "meal": "dinner",
  "duration_max_min": 30,
  "preferences": [
    "light"
  ],
  "allergies": [
    "peanut"
  ]
}
```

返回：

```json
{
  "recipes": [
    {
      "recipe_id": "recipe_001",
      "name": "山药粥"
    }
  ],
  "lifestyle_advice": [
    "lifestyle_001"
  ]
}
```

---

## 16. Feedback

```json
{
  "recommendation_id": "recipe_001",
  "action": "accepted",
  "rating": 4,
  "reason": null
}
```

也支持：

```text
not_available
too_complex
dislike
already_ate
```

用于下一次 Ranking。

---

## 17. Simulator

Food 模块不需要模拟“食物被吃掉”的复杂数字孪生。

Demo 只需模拟：

```text
当前时间推进
↓
早餐 → 午餐 → 晚餐

天气变化
↓
环境 Context 变化

用户反馈
↓
偏好变化
```

如果模拟智能冰箱，可额外：

```text
inventory
```

例如：

```json
{
  "rice": 1,
  "yam": 0,
  "pear": 2
}
```

Food Skill 根据库存重新排序。

---

## 18. 测试重点

```text
过敏原是否绝对过滤

用户忌口是否正确生效

节气变化后候选是否更新

时间不足是否排除复杂菜品

缺少天气 API 时是否仍能工作

重复推荐是否降低权重

输出 Schema 是否稳定

来源信息是否可追溯
```

---

## 19. 第一阶段范围

第一版：

```text
二十四节气 Mapping
+
20～50 个食材
+
10～20 个简单食养内容
+
10～20 条 Lifestyle Advice
+
过敏 / 忌口过滤
+
结构化推荐
+
来源记录
+
Feedback
```

暂不做：

```text
医疗营养处方
疾病饮食治疗
自动下单
大型营养知识图谱
复杂长期饮食算法
```

---

## 20. 核心定义

```text
Seasonal Context
= 当前节气 / 季节 / 天气

Food Resource
= 结构化食材、菜品、生活内容

Food Skill
= 当前推荐什么

Content Executor
= 如何呈现

Feedback
= 用户是否接受以及为什么
```

“生活调摄”我不会只做成“节气食谱推荐”。官方写的是“节气食养生活疗愈”，文化根基是二十四节气、天人合一、食药同源，产品形态明确包括“节气食养内容库、个性化食养推荐 API”。西客松XiHack2026-企业真实命题赛道参赛创作与提交指南…

在这个基础上，我会把它扩展成一个更完整的：

> **Seasonal Lifestyle Skill：根据时间、节气、环境、用户状态和现实条件，给出今天此刻真正能执行的饮食与生活调摄建议。**

核心链路是：

```text
时间 / 节气
+
天气 / 环境
+
用户当前状态
+
今天的活动与睡眠
+
饮食偏好 / 忌口
+
当前场景
        ↓
Context
        ↓
Protocol
        ↓
Agent 判断当前生活目标
        ↓
Lifestyle Skill
        ↓
食养 / 饮水 / 作息 / 轻活动 / 环境建议
        ↓
Content / Device Execution
        ↓
用户实际执行
        ↓
Feedback
```

这仍然遵循你们整个系统已经定下来的 `Context → Protocol → Agent → Skill → Execution → Feedback` 主链，而不是单独再做一个“养生推荐 App”。粘贴的 Markdown (1)

## 1. 我首先会把“生活调摄”拆成几个标准能力

第一版我不会把所有东西混在一个 `food_skill` 里。

我会设计成：

```text
Lifestyle Skill
│
├── Food
│   ├── ingredient_recommend
│   ├── meal_recommend
│   └── seasonal_drink
│
├── Hydration
│   └── hydration_reminder
│
├── Rest
│   ├── rest_break
│   └── sleep_preparation
│
├── Activity
│   └── gentle_activity
│
└── Environment
    ├── ventilation
    ├── light_adjustment
    └── room_comfort
```

但注意，这不是说第一版必须全部做深。

真正重点还是官方明确要求的：

```text
节气
+
食养
+
个性化推荐
```

其余几个能力是我们基于“生活调摄”做的产品扩展。

---

## 2. 核心不是“今天寒露，所以吃梨”

如果只是：

```text
寒露
↓
推荐某种食物
```

其实非常弱。

因为现实用户可能：

```text
没有这个食材
对这个食物过敏
刚刚吃过
现在已经晚上 11 点
只有 10 分钟
今天运动量很低
明天早上有事情
```

所以真正应该考虑的是：

```text
传统时间 Context
+
现代生活 Context
+
用户个人 Context
```

比如：

```json
{
  "time": {
    "datetime": "2026-10-02T21:30:00+08:00",
    "solar_term": "寒露",
    "season": "autumn",
    "period": "evening"
  },

  "state": {
    "fatigue": 0.72,
    "arousal": 0.58,
    "recovery": 0.41
  },

  "daily": {
    "sleep_hours": 5.8,
    "steps": 4200,
    "recent_activity": "sedentary"
  },

  "preferences": {
    "diet": "light",
    "allergies": ["peanut"],
    "dislikes": ["spicy"]
  },

  "scene": {
    "location": "home",
    "meal": "after_dinner",
    "available_time_min": 20
  }
}
```

这时候系统不应该再给：

> “今晚推荐做一道复杂菜品。”

因为用户已经吃过晚饭。

可能输出的是：

```text
今晚不再推荐完整加餐
+
补充温和饮水提醒
+
进行 5～10 分钟轻活动
+
睡前降低环境刺激
```

这才叫 Context-aware。

---

## 3. 节气本身属于 Context / Protocol，不应该让 LLM 临时解释

二十四节气应该做成系统基础数据。

例如：

```json
{
  "solar_term": "寒露",
  "season": "autumn",
  "tags": [
    "cooler_weather",
    "dryness_transition"
  ]
}
```

然后对应结构化规则：

```yaml
id: solar_term_hanlu

condition:
  solar_term:
    - 寒露

effects:
  food_tags:
    prefer:
      - seasonal_autumn

  lifestyle_tags:
    prefer:
      - regular_rest
      - moderate_activity

source_refs:
  - source_xxx
```

这里非常重要：

> `Protocol` 负责“倾向什么”，`Skill` 负责“具体推荐什么”。

比如：

```text
寒露 Protocol
↓
prefer seasonal_autumn
```

然后 Food Skill 去资源库找：

```text
哪些食材 / 内容具有 seasonal_autumn 标签
```

而不是把：

```text
“今天寒露，该吃什么？”
```

整个问题直接丢给 LLM。

---

## 4. 食材、菜品、建议也全部结构化

例如一个食材：

```json
{
  "ingredient_id": "ingredient_001",
  "name": "山药",

  "season_tags": [
    "autumn"
  ],

  "solar_term_tags": [
    "寒露",
    "霜降"
  ],

  "food_tags": [
    "mild"
  ],

  "allergen_tags": [],

  "source_refs": [
    "source_017"
  ]
}
```

一个食养内容：

```json
{
  "recipe_id": "recipe_001",
  "name": "山药粥",

  "ingredients": [
    "ingredient_001",
    "rice"
  ],

  "meal_tags": [
    "breakfast",
    "dinner"
  ],

  "season_tags": [
    "autumn"
  ],

  "duration_min": 30,

  "difficulty": 1,

  "source_refs": [
    "source_021"
  ]
}
```

再比如一个生活建议：

```json
{
  "advice_id": "lifestyle_008",

  "category": "rest",

  "title": "晚间降低刺激",

  "scene_tags": [
    "home",
    "evening"
  ],

  "duration_min": 20,

  "execution_type": "behavior",

  "source_refs": [
    "source_031"
  ]
}
```

因此我们数据库里真正存的不是：

```text
500 篇养生文章
```

而是：

```text
可以被软件调用的标准生活能力。
```

---

## 5. Agent 也不能直接生成“吃什么”

Agent 首先决定：

```text
当前应该解决什么问题
```

比如：

```json
{
  "lifestyle_target": {
    "goal": "evening_recovery",

    "priorities": [
      "low_stimulation",
      "rest_preparation",
      "light_hydration"
    ],

    "avoid": [
      "heavy_meal",
      "high_intensity_activity"
    ],

    "available_time_min": 20
  }
}
```

注意这里没有：

```text
山药
梨
某种粥
```

这是故意的。

Agent 做：

```text
战略层决策
```

Lifestyle Skill 做：

```text
具体资源选择
```

---

## 6. 然后进入确定性的 Hard Filter

这块非常重要。

比如候选食谱有：

```text
50 个
```

首先过滤：

```text
用户过敏
↓
绝对过滤

用户忌口
↓
过滤

准备时间 > 用户可用时间
↓
过滤

不符合当前 meal
↓
过滤

所需材料缺失
↓
降低优先级 / 过滤
```

比如：

```text
50
↓ 过敏过滤
46
↓ 忌口过滤
39
↓ 时间过滤
15
↓ 当前晚间场景
8
```

然后才 Ranking。

这个顺序必须是：

```text
Safety / Constraint
↓
Retrieval
↓
Ranking
```

不是：

```text
LLM觉得哪个好就推荐哪个。
```

---

## 7. Ranking 才负责“哪个更适合这个用户”

剩余 8 个候选考虑：

```text
当前节气
当前时间
当前状态
用户偏好
准备时间
已有食材
过去是否喜欢
最近是否已经推荐过
```

例如：

```text
recipe_001  0.87
recipe_013  0.82
recipe_007  0.71
```

然后给用户 2～3 个选择。

不一定永远只给一个。

因为生活类建议本来就需要一定自主选择。

---

## 8. 我甚至会把“吃什么”和“现在该不该吃”分开

这是一个非常重要的设计点。

比如：

```text
当前时间 23:20
```

用户问：

> “给我一个寒露食养建议。”

系统不应该机械执行：

```text
寒露 → 推荐一道菜
```

Agent + Protocol 可以先判断：

```text
现在不适合新增完整进食计划
```

于是输出：

```text
今天的完整食养建议
→ 放到明天早餐

现在
→ 只给晚间生活建议
```

例如：

```text
明早：
山药粥

现在：
减少刺激
轻度饮水
准备休息
```

这就是 Agent 比单纯推荐算法多出来的价值。

---

## 9. “生活调摄”应该允许多种 Action Type

不像 Music：

```text
播放
```

Aroma：

```text
启动香薰机
```

生活建议的执行方式更多。

所以 Lifestyle Skill 的输出我会明确区分：

```text
content
behavior
reminder
device
commerce
```

例如：

```json
{
  "action_id": "lifestyle_001",

  "type": "behavior",

  "title": "晚间短时活动",

  "duration_min": 8,

  "execution": {
    "executor": "content"
  }
}
```

饮水：

```json
{
  "action_id": "hydration_001",

  "type": "reminder",

  "execution": {
    "executor": "notification"
  }
}
```

环境：

```json
{
  "action_id": "environment_002",

  "type": "device",

  "execution": {
    "executor": "environment"
  }
}
```

这就解决了你之前问的：

> 不同模块输出完全不一样，会不会乱？

内容可以不同，但外层协议统一。

---

## 10. 输出最终可以长这样

```json
{
  "skill_id": "seasonal_lifestyle",
  "skill_type": "lifestyle",

  "status": "success",
  "output_version": "1.0",

  "payload": {
    "seasonal_context": {
      "solar_term": "寒露",
      "season": "autumn"
    },

    "actions": [
      {
        "type": "food",
        "resource_id": "recipe_001",
        "scheduled_for": "tomorrow_breakfast"
      },

      {
        "type": "behavior",
        "resource_id": "lifestyle_008",
        "scheduled_for": "now"
      },

      {
        "type": "environment",
        "action": "reduce_stimulation",
        "scheduled_for": "now"
      }
    ]
  }
}
```

这样未来增加：

```text
睡眠
饮水
环境
运动
饮食
```

也不用重新改整个 API。

---

## 11. 环境调摄可以直接接你们现有设备系统

生活调摄并不一定全部只是文字。

比如 Agent 决定：

```text
晚间降低环境刺激
```

Lifestyle Skill 可以输出：

```text
environment target
```

然后 Execution Manager：

```text
Lifestyle Skill
↓
Environment Executor
↓
Device Registry
```

发现当前用户有：

```text
智能灯
空调
加湿器
窗帘
```

于是：

```text
灯光降低
窗帘关闭
空调保持舒适状态
加湿器根据环境决定是否启用
```

没有设备：

```text
↓
降级为 Content
↓
“建议降低房间亮度”
```

所以同一个 Skill：

```text
有设备
→ 自动执行

没设备
→ 提醒用户
```

这就是非常好的可插拔设计。

---

## 12. 和智能冰箱也可以自然接起来

官方明确把“智能冰箱”作为这个方向的落地场景之一。西客松XiHack2026-企业真实命题赛道参赛创作与提交指南…

所以以后可以做：

```text
Smart Fridge Adapter
↓
Inventory
```

例如：

```json
{
  "rice": 1,
  "yam": 1,
  "pear": 2,
  "milk": 0
}
```

Lifestyle Skill：

```text
节气候选
+
用户限制
+
冰箱库存
```

重新 Ranking。

结果：

```text
本来推荐 5 个
↓
其中 2 个现在家里就能做
↓
优先展示这 2 个
```

这就比普通“AI 菜谱”明显更落地。

---

## 13. 未来甚至可以接生鲜电商，但不需要现在做

官方另一个场景就是：

```text
生鲜电商
```

所以未来：

```text
Lifestyle Skill
↓
ingredient_id
↓
Commerce Adapter
↓
商品检索
```

比如用户缺：

```text
山药
```

系统未来可以：

```text
“加入购物清单”
```

甚至第三方：

```text
生鲜 App
↓
调用 OPC Lifestyle API
↓
返回节气食材推荐
```

第一版不要做支付和下单。

只把接口留出来就行。

---

## 14. RAG 在这里应该负责“解释”，而不是负责“决策”

这块尤其需要区分。

不要：

```text
用户 Context
↓
RAG 找几篇养生文
↓
LLM 自己决定吃什么
```

更合理：

```text
结构化规则 / 数据
↓
确定推荐结果
```

如果用户点击：

> 为什么推荐这个？

再：

```text
resource.source_refs
↓
RAG
↓
召回原始资料
↓
生成带来源解释
```

也就是：

```text
决策路径
= Structured Data

解释路径
= RAG
```

这非常重要。

---

## 15. 用户反馈怎么收

生活调摄不是问：

> “疗效怎么样？”

而应该问：

```text
有没有执行？
是否方便？
是否喜欢？
是否有材料？
是否太麻烦？
```

比如：

```json
{
  "recommendation_id": "recipe_001",

  "action": "not_followed",

  "reason": "ingredients_unavailable",

  "rating": null
}
```

或者：

```json
{
  "recommendation_id": "recipe_001",

  "action": "completed",

  "rating": 4,

  "preference": "like"
}
```

这些信息非常有价值。

---

## 16. Memory 真正学习的是“现实可执行性”

例如连续三次：

```text
推荐复杂食谱
→ 用户都选择 too_complex
```

系统以后：

```text
difficulty > 2
↓
降低权重
```

用户连续说：

```text
喜欢清淡
```

那么：

```text
light tag
↓
Ranking 权重增加
```

用户平时早餐只有 10 分钟：

```text
duration > 15 min
↓
降低排名
```

这种个性化比所谓：

> “AI 推断你属于某种体质”

更容易做得可信。

---

## 17. 手表数据在生活调摄里也能参与，但不要过度解释

比如：

```text
昨晚睡眠较少
+
今天活动量低
+
当前 fatigue 较高
```

State Engine：

```text
Recovery = low
Fatigue = high
Activity Load = low
```

Agent 可以决定今天：

```text
优先恢复
+
低强度活动
+
较早结束晚间刺激
```

然后 Lifestyle Skill 才负责找具体：

```text
8 分钟轻活动
睡前准备建议
第二天早餐食养内容
```

不是：

```text
HRV 低
→ 吃山药
```

这种硬映射要避免。

---

## 18. 前端正常用户看到的应该很简单

例如首页：

```text
寒露 · 今日调摄

当前状态
恢复偏低 · 久坐较多

━━━━━━━━━━━━

现在 · 21:30

建议 1
进行 8 分钟轻缓活动
[开始]

建议 2
逐渐降低晚间环境刺激
[执行环境调整]

━━━━━━━━━━━━

明早

节气食养
山药粥

预计准备 20 分钟
[查看]
```

用户根本不需要看到：

```text
Protocol
Ranking
Schema
Score
```

---

## 19. 但 Demo 模式可以把算法展示出来

评委模式：

```text
Solar Term
寒露

State
fatigue: 0.72
recovery: 0.41

Matched Protocol
hanlu_001
late_evening_003

Hard Filter
48 → 17

Top Candidates

recipe_001    0.87
recipe_008    0.81
recipe_017    0.76

Lifestyle Advice

rest_003      0.91
activity_002  0.84
```

这样非常清楚：

> 不是 AI 随口讲养生，而是完整的数字能力。

---

## 20. 对外 API 也很自然

比如：

```text
POST /api/skills/lifestyle/recommend
```

输入：

```json
{
  "solar_term": "寒露",

  "state": {
    "fatigue": 0.72,
    "recovery": 0.41
  },

  "scene": {
    "meal": "after_dinner",
    "available_time_min": 20
  },

  "preferences": {
    "diet": "light",
    "allergies": ["peanut"]
  }
}
```

输出：

```json
{
  "actions": [
    {
      "type": "behavior",
      "id": "activity_002"
    },

    {
      "type": "food",
      "id": "recipe_001",
      "scheduled_for": "tomorrow_breakfast"
    }
  ]
}
```

第三方：

```text
智能冰箱
健康 App
酒店
社区康养平台
```

都可以直接调用。

这也正对应官方所说的“个性化食养推荐 API”。西客松XiHack2026-企业真实命题赛道参赛创作与提交指南…

---

## 21. 数据目录我会这样组织

```text
resources/lifestyle/
│
├── ingredients/
│   └── ingredients.csv
│
├── recipes/
│   └── recipes.json
│
├── advice/
│   ├── rest.json
│   ├── hydration.json
│   ├── activity.json
│   └── environment.json
│
├── seasonal/
│   ├── solar_terms.json
│   └── mappings.yaml
│
├── safety/
│   ├── allergens.yaml
│   └── constraints.yaml
│
└── sources/
```

代码：

```text
plugins/skills/lifestyle/
├── manifest.yaml
├── schema.py
├── service.py
├── filter.py
├── retriever.py
├── ranker.py
├── renderer.py
└── tests/
```

---

## 22. 第一版我建议真正做到这些

第一版没必要做成“中国传统生活百科”。

我会控制成：

```text
24 节气基础 Context

20～50 个结构化食材

10～20 个食养内容

20～30 条生活建议

覆盖：
作息
饮水
轻活动
环境
食养

+

过敏 / 忌口 Hard Filter

+

基于节气 / 状态 / 时间 / 场景 Ranking

+

统一 Lifestyle API

+

智能冰箱 Mock

+

环境设备 Mock

+

Feedback
```

这样已经足够。

整个生活调摄模块最后要证明的是：

```text
传统节气知识
不是一篇文章

而是：

时间 Context
↓
机器可读 Protocol
↓
结构化 Lifestyle Resource
↓
个性化筛选和排序
↓
可执行 Action
↓
设备 / 内容
↓
用户反馈
```

最终它和 Music、Movement、Aroma 的关系就很清楚：

```text
Music
→ 调整声音环境

Movement
→ 调整身体行为

Aroma
→ 调整嗅觉空间

Lifestyle
→ 调整一天的生活行为与饮食

Temporal Protocol
→ 决定当前时间背景下应该偏向什么
```

这样五个方向才不是“五个独立 Demo”，而是一个真正的**全天候生活调摄 Agent**。


