# 山海栖心 · OPC 身心疗愈 Demo

把传统文化与专家经验（五音、道家功法、和香香道、食养、子午流注时辰）转化为**可调用、可组合、可执行**的数字能力，由 Agent 编排成个性化身心调摄方案。

核心闭环：`Context → Protocol → Agent → Skill → Execution → Feedback`。

> Demo 范围：Wellness / 生活方式 / 文化体验，不涉及疾病诊断与治疗。

## 快速开始

环境要求：Python 3.11+、ffmpeg（`ffprobe`）。

```bash
# 1. 安装依赖（fastapi/uvicorn/pydantic/httpx/PyYAML）
pip install -r server/requirements.txt

# 2. 构建音乐索引（对 raw/ 下 50 首 MP3 提取时长与响度）
python3 scripts/build_music_index.py

# 3. 启动服务
python3 -m uvicorn server.main:app --host 127.0.0.1 --port 8000

# 4. 打开演示页
open http://127.0.0.1:8000/
```

- 前端演示页：`http://127.0.0.1:8000/`
- Swagger 文档：`http://127.0.0.1:8000/docs`

## 可选：接入 LLM 编排

默认使用确定性**规则编排**（无需任何 key）。设置环境变量后自动切换为 LLM 编排，失败时仍回退规则：

```bash
export DEEPSEEK_API_KEY=sk-...        # 或
export OPENAI_API_KEY=sk-...
export OPC_LLM_MODEL=deepseek-chat    # 可选，默认 deepseek-chat
```

## 目录结构

```
client/              # 极简 Web 演示页（vanilla JS）
server/
  main.py            # FastAPI 入口
  container.py       # 依赖组装
  api/               # REST 路由（context/plan/execution/feedback/skills/sessions）
  core/
    context/         # Context Engine + 时间/节气/时辰
    protocol/        # Protocol Engine
    agent/           # Orchestrator + LLM Provider + 规则回退 + Validator
    execution/       # Execution Manager（Mock 设备，虚拟时钟）
    feedback/        # Memory store
  plugins/skills/    # music（深度）/ movement（stub）/ aroma（stub）
  protocols/         # YAML 领域规则（time/state/scene/safety/seasonal）
  data/resources/music/  # raw/ metadata/ profiles/ index/
contracts/           # 冻结的 JSON Schema 契约
scripts/
  install_music_dataset.py   # 下载 FMA CC0 音乐子集
  build_music_index.py       # ffprobe 轻量分析 → profiles + index
status/              # 功能专项设计文档（现行规范入口）
```

## API 概览（前缀 /api/v1）

| 方法 | 端点 | 作用 |
|---|---|---|
| POST | `/context` | 创建 Context（自动补时间/节气/时辰） |
| POST | `/plans` | Protocol 匹配 + Agent 编排生成 Plan |
| POST | `/executions` | 开始执行（`speed` 为虚拟时钟加速） |
| GET | `/executions/{id}` | 轮询执行状态 |
| POST | `/executions/{id}/actions` | 停止执行 |
| POST | `/feedback` | 提交反馈并更新偏好 |
| GET | `/skills` · `/protocols` · `/sessions/{id}` | 能力/规则/会话查询 |

## 字段口径（已冻结）

时长 `duration_sec`（秒）；音量/强度 `volume_pct` / `intensity_pct`（0–100）；Plan 与 Execution 状态分离。详见 `contracts/README.md`。

## 音乐数据合规

50 首 FMA CC0 曲目已安装（`raw/`），来源与授权记录见 `metadata/tracks.csv` 与 `download_manifest.json`（含 SHA-256）。Freesound / Musopen 70 条因登录/授权复核暂缓（`deferred`），不使用试听预览替代完整授权。
