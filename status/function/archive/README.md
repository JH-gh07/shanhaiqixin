# 功能文档历史归档

归档日期：2026-10-02 · 当前规范入口：[OPC 功能专项设计](../README.md)

本目录保存被 V2 替代的四份功能草案。原文件从 `status/function/` 移入 `archive/v1/`，保留原文件名、原始字节和无扩展名形式；未删除正文，也不在历史稿内修正术语或链接。

## 归档映射

| 原文件 | 归档位置 | 当前定义 |
|---|---|---|
| music | [v1/music](v1/music) | [整合版 · Music Skill 设计](../OPC_Demo_模块化_状态模拟_设备接入_Music设计_整合版.md) |
| stimulation | [v1/stimulation](v1/stimulation) | [整合版 · 状态模拟](../OPC_Demo_模块化_状态模拟_设备接入_Music设计_整合版.md) |
| deviceAdapterable | [v1/deviceAdapterable](v1/deviceAdapterable) | [整合版 · 设备接入](../OPC_Demo_模块化_状态模拟_设备接入_Music设计_整合版.md) |
| modelization | [v1/modelization](v1/modelization) | [整合版 · 模块化原则](../OPC_Demo_模块化_状态模拟_设备接入_Music设计_整合版.md) |

## 完整性基线

以下为移动前记录的 SHA-256 和字节数，供后续核对原稿是否变动。

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| music | 15,811 | `349c8748771dd36823feaa970174dc8264db27939c8fff6fb9a5d6d9a5c9e488` |
| stimulation | 12,798 | `3e0d70675c7b5aadc8621eecc684b220a19c1aca7d39b569172bda2ba53f1482` |
| deviceAdapterable | 2,746 | `6ef33f71941ee6a449a0f92fc07f206d343b196f9423140ae89156b3fbeee00e` |
| modelization | 8,358 | `0c41a153110762a488aef82d59f553f4d33c24bcddec94622a99f8fb58de4bfb` |

## 使用与恢复

- V1 用于理解设计背景，不作为新功能开发的接口依据；其中聊天式描述、冲突示例和未实现承诺均保留为历史记录。
- 恢复原稿时可将指定文件复制至单独的工作目录；不直接覆盖现行 V2 文档。原始内容可完整恢复。
- 本次只归档 `status/function/` 下的四份草案，不迁移或改写 `status/guide/`，也不修改音乐资产和程序文件。
- 后续 V2 修订维护当前规范及日期；涉及原则或契约变化时记录替代关系，不倒改归档历史。
