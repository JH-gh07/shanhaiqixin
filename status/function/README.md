# OPC 功能专项设计文档

版本：现行 · 更新日期：2026-10-02 · 状态：开发设计基线

本目录是 OPC 功能专项设计的统一入口。五份专项设计将功能讨论整理为可实现、可验证的规范；文档版本不代表系统已实现。开发顺序为：冻结接口 → 完成音乐闭环 → 接入状态模拟 → 扩展其他插件。

## 文档导航

| 文档 | 负责定义 | 建议读者 |
|---|---|---|
| [整合版：模块化 / 状态模拟 / 设备接入 / Music](OPC_Demo_模块化_状态模拟_设备接入_Music设计_整合版.md) | 模块化原则、State 模拟、Device 接入、Music 离线分析与检索 | 全体开发者 |
| [01 子午流注与时辰 Protocol](01_子午流注与时辰Protocol专项设计.md) | 时间 / 节气 / 十二时辰 → 领域规则 → Prefer / Avoid / Constraint | 全体开发者、协议模块 |
| [02 道家功法与身心同调 Skill](02_道家功法与身心同调Skill专项设计.md) | Movement Skill：站桩 / 吐纳 / 静坐 / 导引 / 呼吸，结构化动作档案、安全过滤、执行与反馈 | 功法模块开发者 |
| [03 和香香道嗅觉疗愈 Skill](03_和香香道嗅觉疗愈Skill专项设计.md) | Aroma Skill：香材 / 香型 / 和香 Profile、强度 / 时长参数、设备能力匹配与降级 | 香嗅模块开发者 |
| [04 节气食养与生活调摄 Skill](04_节气食养与生活调摄Skill专项设计.md) | Food / Lifestyle Skill：节气食养、食材 / 菜品 / 生活建议，结构化资源、过敏忌口过滤、个性化排序 | 食养模块开发者 |

建议先读整合版，再按职责阅读 01～04。整合版定义模块接入方式与 Music 闭环；01～04 定义各自领域规则与执行细节，不复制出另一套公共接口。

## 当前实现边界

2026-10-02 本地核查结果：

| 对象 | 状态 | 证据 |
|---|---|---|
| 原始下载清单 | 已存在，120 条记录 | [数据集 CSV](../../dataset/OPC_music_dataset_download_list_v1.csv) |
| 资源元数据和下载记录 | 已存在，50 条已下载、70 条暂缓 | [tracks.csv](../../server/data/resources/music/metadata/tracks.csv)、[download_manifest.json](../../server/data/resources/music/metadata/download_manifest.json) |
| 音频文件 | 50 个 MP3，总计 1,192,418,424 字节 | [raw 目录](../../server/data/resources/music/raw/) |
| 下载脚本 | 已存在 | [install_music_dataset.py](../../scripts/install_music_dataset.py) |
| 音频特征档案与检索索引 | 目录已建，产物待实现 | [profiles](../../server/data/resources/music/profiles/)、[index](../../server/data/resources/music/index/) |
| 业务服务、Skill、模拟器、设备注册与客户端 | 设计阶段 | 以本目录各专项设计的实施阶段验收 |

各专项设计中的目标代码路径、API、结构示例和验收场景属于待实现规范；不应据此判断服务已运行。

## 历史归档

V1 原始文件已原样迁移至 [archive/v1](archive/v1/)，保留原文件名和正文。迁移关系及 SHA-256 见 [归档说明](archive/README.md)。

| V1 草案 | 现行对应规范 |
|---|---|
| `music` | 整合版的 Music Skill 专项设计 |
| `stimulation` | 整合版的状态模拟专项设计 |
| `deviceAdapterable` | 整合版的设备接入专项设计 |
| `modelization` | 整合版的模块化原则 |

[架构落地指南](../guide/架构文档.md)与[接口落地指南](../guide/数据结构协议定义.md)提供总体架构与数据结构定义，补充开发流程、配置语义、完整 fixtures 和测试要求；公共字段以整合版与各专项设计为准。历史稿用于追溯，不作为现行开发要求。

后续变更先更新拥有该定义的文档，再检查引用方；涉及字段、状态或单位变更时同步修改契约与验收用例。

## 本次交付检查

2026-10-02：本目录五份专项设计文件齐全，文件名已统一（去除 `(1)` 重复后缀）；V1 四份原稿的字节数与 SHA-256 与归档前一致。首次交付已检查资源 CSV 与源 CSV 字节一致、资产数量符合上述快照。

该检查验证文档结构、归档完整性与资产快照，不代替尚待实现的 JSON Schema 校验、运行时测试和领域验收。
