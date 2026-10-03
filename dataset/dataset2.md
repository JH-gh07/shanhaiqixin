“五音疗愈”这一块，如果要真正做成可落地的 AI Skill，我建议不要把它理解成“一个五音知识库 + 一个推荐接口”，而应该理解成一套完整的判断系统：

```text
用户/设备输入
    ↓
状态建模
    ↓
确定本次干预目标
    ↓
传统五音理论提供候选方向
    ↓
现代音乐干预原则确定具体音乐形式
    ↓
用户偏好与历史反馈进行个性化
    ↓
安全规则检查
    ↓
证据与适用边界检查
    ↓
形成具体音乐干预方案
    ↓
执行
    ↓
采集反馈
    ↓
更新下一次判断
```

真正的核心不是“角徵宫商羽分别对应什么”，而是：

> 在什么输入条件下，根据什么依据，可以推出什么候选方案；方案还要经过什么验证，才能真正输出。

---

# 一、整个五音疗愈系统到底解决什么问题

它实际上解决三个层次的问题。

第一层是“理解”：

```text
现在这个人是什么状态？
```

第二层是“决策”：

```text
当前更适合怎样的声音干预？
为什么？
```

第三层是“执行”：

```text
到底播放什么类型的音乐？
多长时间？
什么强度？
什么环境？
结束后怎么判断有没有效果？
```

所以五音 Skill 不是：

```text
输入：焦虑
输出：角调
```

而应该是：

```text
输入：
当前状态 + 目标 + 时间 + 环境 + 偏好 + 身体限制 + 历史反馈

↓

判断：
目标是什么？
目前唤醒水平如何？
传统五音理论支持哪些方向？
哪些候选符合现代音乐干预原则？
用户是否接受？
有没有安全问题？
证据强不强？

↓

输出：
推荐音乐方向
+ 音乐特征
+ 乐器
+ 时长
+ 音量
+ 场景
+ 使用方法
+ 替代方案
+ 注意事项
+ 反馈采集方式
```

---

# 二、整个体系应该分成 6 层

我建议把“五音疗愈”拆成：

```text
L1 Context
用户状态层

L2 Goal
干预目标层

L3 Knowledge
知识与原则层

L4 Reasoning
候选生成与判断层

L5 Intervention
干预方案层

L6 Feedback
反馈与个性化层
```

这样最清楚。

---

# 三、L1：Context——AI 首先要知道什么

第一层不是五音。

第一层是：

> “现在这个人到底处于什么状态？”

建议把 Context 分成 7 组。

## 1. 当前主观状态

用户自己输入，例如：

```yaml
subjective_state:
  mood:
    - 紧张
    - 烦躁
    - 低落
    - 平静

  arousal:
    # 0-10
    value: 8

  fatigue:
    value: 6

  sleepiness:
    value: 2

  stress:
    value: 8

  pain:
    value: 0
```

这里非常重要。

“紧张”和“疲劳”不是一个问题。

比如：

```text
精神疲劳 + 低唤醒
```

和

```text
高度紧张 + 高唤醒
```

可能都被用户描述为：

> “我状态不好。”

但是音乐方向完全可能不同。

---

## 2. 用户目标

必须区分：

```yaml
goal:
  primary:
    - relaxation
    - sleep_preparation
    - emotional_regulation
    - focus
    - recovery_support
    - mood_improvement

  target_state:
    arousal: lower
    mood: stabilize
```

也就是说：

> 当前状态 ≠ 目标状态。

Skill 做的事情就是：

```text
Current State
    ↓
Target State
```

---

## 3. 时间 Context

```yaml
time_context:
  local_time: "23:10"
  period: night
  duration_available_min: 15
  solar_term: 白露
```

时间信息有两个作用。

一个是现代生活意义：

```text
晚上 23 点
→ 不应该使用明显刺激性的声音方案
```

另一个才是传统理论意义：

```text
季节
时间
五行
五音
```

两套逻辑不能混为一谈。

---

## 4. 环境

```yaml
environment:
  scene: bedroom
  noise_level: low
  device: speaker
  posture: lying
  others_present: false
```

因为：

```text
卧室
办公室
康养酒店
术后病房
地铁
```

完全不是同一种干预方式。

---

## 5. 用户偏好

这是音乐干预非常重要的一部分。

```yaml
preference:
  instruments:
    like:
      - guzheng
      - xiao

    dislike:
      - suona

  vocal:
    preferred: false

  familiarity:
    prefer_familiar_music: true
```

传统理论给出的“理论上合适”，不一定意味着用户主观接受。

所以：

```text
理论适合
+
用户厌恶
=
不能直接推荐
```

---

## 6. 身体与安全约束

```yaml
safety_context:
  hearing_impairment: false
  tinnitus: false
  sound_sensitivity: false
  migraine_triggered_by_sound: false
  psychiatric_crisis: false
```

如果产品进入医疗/康养场景，还要增加：

```text
术后状态
疾病情况
医生限制
认知状态
用药情况
```

但这时候系统就必须明确区分：

> wellness recommendation

和

> medical intervention

---

## 7. 历史反馈

这是你这个产品真正能够产生个性化的地方。

```yaml
history:
  previous_sessions:
    - music_id: xxx
      duration: 15
      before_stress: 8
      after_stress: 5
      pleasantness: 9
      sleepiness_change: +2
```

这样下次就不是重新猜。

而是：

```text
理论
+
当前 Context
+
这个用户过去真实反应
```

共同决定。

---

# 四、L2：Goal——先确定要“改变什么”

这是整个 Skill 最关键的一步。

不要先：

```text
选宫商角徵羽
```

而应该先：

```text
我们准备让人的什么状态发生什么变化？
```

比如：

### 场景 A

```text
当前：
压力 8
唤醒 9
困意 2

目标：
压力下降
唤醒下降
准备睡眠
```

### 场景 B

```text
当前：
疲劳 8
唤醒 3
注意力下降

目标：
恢复精神
提高适度唤醒
保持专注
```

这两个用户即使都说：

> “我今天很累。”

Skill 也必须得出不同方向。

所以五音 Skill 的第一性问题应该是：

```text
Current State
↓
Target State
↓
需要怎样的状态变化？
```

而不是：

```text
疾病名
↓
五音
```

---

# 五、L3：Knowledge——知识库内部到底放什么

这里建议明确分成五个不同知识域。

---

## K1 传统五音理论

解决：

> “传统体系认为这些概念之间是什么关系？”

例如：

```text
角
↓
木
↓
肝
↓
春
↓
怒

徵
↓
火
↓
心
↓
夏
↓
喜

宫
↓
土
↓
脾
↓
长夏
↓
思

商
↓
金
↓
肺
↓
秋
↓
悲/忧

羽
↓
水
↓
肾
↓
冬
↓
恐
```

这部分来自：

```text
《黄帝内经》
《灵枢·五音五味》
以及相关传统文献
```

但知识库字段必须明确：

```yaml
evidence_type: traditional_theory
```

而不是：

```yaml
evidence_type: biomedical_fact
```

---

# 六、K2 五音音乐本身的属性

光知道：

```text
角 = 木
```

没用。

最终真正播放的是音乐。

所以必须进一步描述音乐。

至少要有：

```yaml
music_features:

  mode:
    # 宫商角徵羽

  tempo:
    bpm:

  rhythm:
    regularity:

  dynamics:
    intensity:

  pitch_range:

  timbre:

  instrument:

  melodic_contour:

  density:

  vocal:

  familiarity:
```

也就是说：

> 五音只是“音乐分类的一部分”。

真正影响体验的还有：

```text
速度
响度
音色
节奏
乐器
旋律密度
熟悉程度
个人偏好
```

这点非常重要。

否则 Skill 会变成：

```text
羽调 = 所有羽调音乐效果相同
```

这是明显不成立的。

---

# 七、K3 现代音乐干预知识

这一层负责：

> “一个音乐干预应该如何真正设计？”

它需要保存：

```text
选择音乐的方法
谁来选择
用户是否参与
播放方式
播放设备
播放环境
持续多久
多久一次
是否可以中途终止
如何评估效果
```

所以现代音乐干预实际上提供：

```text
delivery protocol
```

例如：

```yaml
delivery:
  duration: 15min
  frequency: once
  environment: low_distraction
  volume: comfortable
  user_control:
    pause: true
    stop: true
```

---

# 八、K4 Evidence——到底有没有效果

Evidence 不负责直接生成方案。

它负责回答：

```text
这个方案有没有研究支持？
支持谁？
支持什么目标？
使用的具体方法是什么？
```

例如某研究：

```yaml
population:
  older_adults

target:
  anxiety

intervention:
  five_element_music

duration:
  30min

frequency:
  daily

outcome:
  anxiety_score_change

study_type:
  RCT
```

AI 再比较当前用户：

```text
当前：
22 岁大学生
睡前压力

研究：
65+ 老年焦虑患者
```

就不能说：

> “研究已经证明对你有效。”

只能说：

> “存在相关人群研究，但与当前用户条件并不完全一致。”

这就是 Evidence Validator。

---

# 九、K5 Safety——安全知识

Safety 是整个系统最高优先级之一。

基本原则：

```text
安全规则
>
个体限制
>
现代证据
>
传统理论
```

例如理论认为：

```text
某音适合当前状态
```

但：

```text
用户声音敏感
+
当前耳鸣严重
```

那么：

```text
Safety Veto
```

直接禁止。

---

# 十、L4 Reasoning——真正的 AI Skill 是怎么工作的

真正运行时，我建议是 8 步。

---

## Step 1：解析输入

例如用户说：

> “今天开了一天会，现在脑子还很兴奋，晚上 11 点半，想听点东西放松，15 分钟左右，我比较喜欢古筝，不喜欢太高亢。”

转成：

```yaml
state:
  arousal: high
  fatigue: medium
  stress: high

goal:
  relaxation: true
  sleep_preparation: true

context:
  time: 23:30
  duration: 15

preference:
  guzheng: like
  high_intensity_music: dislike
```

---

# 十一、Step 2：Safety Gate

先判断：

```text
有没有需要停止普通音乐建议的情况？
```

例如：

```text
严重耳鸣
声音诱发偏头痛
极度声音敏感
急性精神症状
医生明确禁止
```

如果有：

```text
普通 Skill 不继续
```

而不是硬推五音。

---

# 十二、Step 3：状态变化建模

把：

```text
Current
```

变成：

```text
Desired Change
```

例如：

```yaml
desired_change:
  arousal: decrease
  stress: decrease
  cognitive_activity: decrease
  sleepiness: increase
```

这一层很重要。

因为后面所有音乐判断都围绕：

> “什么音乐有助于完成这个变化？”

---

# 十三、Step 4：传统理论生成候选

此时才调用五音理论。

不是直接决定结果。

而是：

```text
传统知识库
↓
产生几个候选方向
```

例如：

```yaml
candidates:
  - tone: yu
    traditional_reason: ...

  - tone: gong
    traditional_reason: ...

  - tone: zhi
    traditional_reason: ...
```

这里的结果叫：

> Candidate

而不是 Recommendation。

---

# 十四、Step 5：现代音乐特征筛选

然后问：

```text
即使某个五音候选理论上成立，
它对应的具体音乐是否符合当前目标？
```

例如用户需要降低唤醒。

那么候选音乐最好满足：

```text
较低刺激
较稳定节奏
音量舒适
没有突然强烈变化
用户熟悉/接受
```

如果某首理论上属于某调，但：

```text
节奏很快
打击乐很多
音量变化很强
```

依然应该淘汰。

因此：

```text
传统五音
只是 Candidate Generator

现代音乐特征
才是重要 Validator
```

---

# 十五、Step 6：个体化排序

假设最后剩：

```text
候选 A
候选 B
候选 C
```

排序看：

```text
目标匹配度
+
音乐特征匹配度
+
用户偏好
+
历史效果
+
证据支持
```

可以抽象成：

```text
Score =
GoalMatch
+ FeatureMatch
+ PreferenceMatch
+ HistoricalResponse
+ EvidenceMatch
- Risk
```

注意这个 Score 是系统内部选择音乐的技术评分，不是医学“疗效分数”。

---

# 十六、Step 7：生成完整干预方案

到这里才输出。

不是：

> “建议听羽调。”

而应该是：

```yaml
intervention:

  goal:
    bedtime_relaxation

  music:
    five_tone_category:
      yu

    instrument:
      guzheng

    features:
      tempo: slow
      intensity: low
      rhythm: stable
      timbre: soft

  delivery:
    duration_min: 15

    volume:
      level: comfortable_low

    environment:
      lighting: dim
      interruptions: minimize

    posture:
      sitting_or_lying

  user_control:
    allow_stop: true
    allow_skip: true
```

这才是一个完整 Skill Output。

---

# 十七、Step 8：Validator 最后审一遍

最终输出之前，必须跑 Validator。

至少六个：

```text
V1 Safety
安全吗？

V2 Goal Alignment
真的符合用户目标吗？

V3 Traditional Consistency
传统理论解释是否自洽？

V4 Modern Music Consistency
音乐特征符合现代音乐干预逻辑吗？

V5 Evidence Boundary
有没有夸大研究证据？

V6 Feasibility
用户现在真的能执行吗？
```

任何一项失败：

```text
Reject
或
Revise
```

---

# 十八、L5 Intervention——Skill 最终到底输出什么

我建议统一输出七部分。

```text
1. 当前目标
2. 推荐方向
3. 具体音乐
4. 使用方式
5. 为什么这样选
6. 注意事项
7. 结束后的反馈
```

底层结构：

```yaml
output:

  interpreted_state:
    high_arousal
    bedtime

  target:
    reduce_arousal

  recommendation:
    five_tone:
    music_id:
    instrument:
    music_features:

  protocol:
    duration:
    volume:
    posture:
    environment:

  rationale:
    traditional:
    modern_music:
    personalization:

  safety:
    warnings:

  evidence:
    level:
    limitation:

  follow_up:
    collect:
      stress_change:
      pleasantness:
      sleepiness_change:
```

---

# 十九、L6 Feedback——为什么一定要有反馈

这是整个系统最容易被忽视，但其实最重要的一层。

第一次：

```text
理论判断
↓
推荐 A
```

用户反馈：

```text
听完没有放松
甚至觉得古筝声音有点烦
```

那么系统应该记录：

```yaml
response:
  relaxation_effect: poor
  pleasantness: low
  instrument_preference_update:
    guzheng: decrease
```

第二次再遇到类似状态：

```text
理论仍然可以产生 A
```

但：

```text
历史个人反馈
```

会把它降权。

最后系统逐渐从：

```text
General Principle
```

变成：

```text
General Principle
+
Personal Baseline
```

这才是真正有产品价值的地方。

---

# 二十、传统理论和现代科学到底如何共存

整个系统最好明确四种知识标签：

```text
Traditional Theory
传统理论

Modern Mechanistic Evidence
现代机制研究

Clinical Evidence
临床/实验效果

Safety Standard
安全规范
```

例如：

```yaml
claim:
  "角音与木、肝、春相对应"

type:
  traditional_theory
```

而不是：

```yaml
type:
  proven_medical_fact
```

另一条：

```yaml
claim:
  "特定音乐干预在某RCT中降低了某量表评分"

type:
  clinical_evidence

population:
  xxx

conditions:
  xxx
```

AI 最后就能说清楚：

```text
传统依据是什么
+
现代研究支持到什么程度
+
哪里仍然是不确定的
```

不会把三个东西混成一锅。

---

# 二十一、你的 PDF 最终应该怎么转知识

PDF 不应该直接一股脑 RAG。

应该经过：

```text
PDF
↓
Chunk
↓
Claim
↓
Knowledge Card
↓
Rule
```

例如《灵枢·五音五味》：

原文：

```text
……
```

转成：

```yaml
knowledge_card:

  id: WY_CLASSIC_001

  domain:
    traditional_correspondence

  claim:
    yu corresponds to water/kidney/winter
    within traditional theory

  source:
    黄帝内经·灵枢
    五音五味

  evidence_type:
    classical_text

  usable_for:
    candidate_generation

  prohibited_use:
    biomedical_diagnosis
```

而现代规范可能转成：

```yaml
rule_card:

  id: WY_RULE_023

  condition:
    user_requires_relaxation

  principle:
    select_music_consistent_with_low_arousal_goal

  parameters:
    volume:
    duration:
    setting:

  source:
    xxx guideline
```

这两个东西不是一种数据。

---

# 二十二、文件目录我建议最后这样定

```text
wuyin_therapy/

├── knowledge/
│
│   ├── classics/
│   │   ├── huangdi_neijing_lingshu.pdf
│   │   ├── huangdi_neijing_suwen.pdf
│   │   └── extracted_claims.jsonl
│   │
│   ├── traditional_model/
│   │   ├── five_tones.yaml
│   │   ├── five_elements.yaml
│   │   ├── organs.yaml
│   │   ├── emotions.yaml
│   │   └── relationships.yaml
│   │
│   ├── technical_guidelines/
│   │   ├── wuyin_tiaoshen.pdf
│   │   └── rules.jsonl
│   │
│   ├── modern_music_intervention/
│   │   ├── rg_mbi.pdf
│   │   └── mbi_rules.jsonl
│   │
│   ├── evidence/
│   │   ├── rct/
│   │   ├── meta/
│   │   └── evidence_index.json
│   │
│   └── safety/
│       ├── safe_listening.pdf
│       └── safety_rules.yaml
│
├── music/
│   ├── tracks/
│   ├── metadata/
│   └── music_index.json
│
├── skill/
│   ├── SKILL.md
│   ├── input_schema.json
│   ├── context_parser.md
│   ├── principles.yaml
│   ├── candidate_generator.md
│   ├── validator.md
│   ├── safety_rules.yaml
│   ├── output_schema.json
│   └── feedback_schema.json
│
└── eval/
    ├── normal_cases.jsonl
    ├── ambiguous_cases.jsonl
    ├── safety_cases.jsonl
    └── adversarial_cases.jsonl
```

---

# 二十三、真正运行时只需要记住这一条主链

整个五音疗愈模块最终就是：

```text
用户现在怎么样
        ↓
想变成什么状态
        ↓
传统理论提供候选方向
        ↓
现代音乐理论决定“音乐应该长什么样”
        ↓
实际曲库找到符合条件的音乐
        ↓
用户偏好/历史反馈排序
        ↓
安全检查
        ↓
证据检查
        ↓
输出完整干预方案
        ↓
用户实际体验
        ↓
更新下一次判断
```

其中最重要的一点是：

```text
《黄帝内经》
不是 Recommendation Engine

它是：
Traditional Principle Source
```

现代音乐干预规范也不是推荐引擎：

```text
它是：
Intervention Design Principle
```

RCT / Meta 也不是推荐引擎：

```text
它是：
Evidence Validator
```

真正的 Recommendation Engine 是 Skill：

```text
Skill
=
Context理解
+
目标建模
+
传统原则
+
现代音乐原则
+
个人偏好
+
历史反馈
+
Evidence
+
Safety
```

这才是“五音疗愈”整个完整体系。

如果继续往工程层落，下一步就应该把这个体系压成三个真正能写代码的东西：`input_schema.json`、`principles.yaml`、`output_schema.json`。这三个一旦确定，后面的 PDF、音乐数据、RAG 都只是往里面填依据。