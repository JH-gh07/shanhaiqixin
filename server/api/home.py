"""Home dashboard endpoint: cultural time + watch + state summary + advice.

Aggregates everything the four-layer home screen needs in one call, driven by
the SimWorld (virtual time / observation / state) so the home screen reacts to
Demo console changes.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from copy import deepcopy
from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel

from ..core.context import lunar, temporal
from ..core.knowledge.store import KnowledgeStore
from ..core.simulation.world import SCENES, STATE_MODES
from ..shared import ids
from ..shared.response import err, ok
from ..shared.schemas import (
    Context,
    ContextConstraints,
    ContextDevices,
    ContextScene,
    ContextState,
    ContextTime,
)
from .history import recent_summary

router = APIRouter(tags=["home"])

WEEK_CN = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

SHICHEN_NOTE = {
    "zi": "夜半", "chou": "鸡鸣", "yin": "平旦", "mao": "日出",
    "chen": "食时", "si": "隅中", "wu": "日中", "wei": "日昳",
    "shen": "晡时", "you": "日入", "xu": "黄昏", "hai": "人定",
}

SKILL_DISPLAY = {
    "skill_movement_breathing_001": "吐纳调息",
    "skill_sound_relax_001": "舒缓音景",
    "skill_aroma_relax_001": "柔和香氛",
    "skill_food_seasonal_001": "节气食养",
    "skill_light_ambient_001": "环境调摄",
}

PREFER_CN = {
    "low_stimulation": "低刺激", "relaxing": "舒缓", "sound": "柔和音景",
    "gentle_breathing": "吐纳", "aroma": "香氛", "light": "低光",
    "gentle": "轻柔", "refreshing": "提神", "focusing": "专注",
    "sleep_inducing": "助眠", "breathing": "呼吸", "movement": "轻活动",
}
PREFER_SKILL_CATEGORY = {
    "sound": "sound", "aroma": "aroma", "light": "light",
    "movement": "movement", "breathing": "movement", "gentle_breathing": "movement",
}
AVOID_CN = {
    "high_stimulation": "高刺激", "high_intensity": "高强度",
    "energetic": "剧烈活动", "refreshing": "过度提神", "movement": "运动",
    "aroma": "香氛", "sleep_inducing": "昏沉",
}

ADVICE = {
    "relax": "收神养息",
    "sleep_prepare": "安神入眠",
    "focus": "凝神专注",
    "refresh": "舒神提气",
    "daily_wellness": "顺时调摄",
}

KNOWLEDGE_DB = Path(__file__).parents[1] / "data/resources/knowledge/index/knowledge.sqlite3"


def _excerpt(value: str, needle: str = "", limit: int = 150) -> str:
    text = re.sub(r"\s+", " ", value).strip()
    if len(text) <= limit:
        return text
    match = text.casefold().find(needle.casefold()) if needle else -1
    start = max(0, match - limit // 3) if match >= 0 else 0
    excerpt = text[start : start + limit]
    return ("…" if start else "") + excerpt.rstrip() + ("…" if start + limit < len(text) else "")


# skill_id -> (检索词, 文献角色说明)：让每个能力都挂到索引里对应的文献源
SKILL_LITERATURE_QUERY = {
    "skill_sound_relax_001": ("relaxation", "现代音乐干预设计参考"),
    "skill_movement_breathing_001": ("呼吸", "传统养生文化依据"),
    "skill_movement_stillness_001": ("养生", "传统养生文化依据"),
    "skill_time_rest_001": ("子午流注", "子午流注循证综述"),
    "skill_light_ambient_001": ("时辰", "子午流注循证综述"),
    "skill_aroma_relax_001": ("养生", "传统养生文化依据"),
    "skill_food_seasonal_001": ("养生", "传统养生文化依据"),
}


def _literature_sources(raw_steps: list[dict]) -> list[dict]:
    """Return only corpus passages that were actually selected for this advice."""
    if not KNOWLEDGE_DB.is_file():
        return []
    queries = []
    for step in raw_steps:
        pair = SKILL_LITERATURE_QUERY.get(step.get("skill_id"))
        if pair and pair not in queries:
            queries.append(pair)
    if ("养生", "传统养生文化依据") not in queries:
        queries.append(("养生", "传统养生文化依据"))
    store = KnowledgeStore(KNOWLEDGE_DB)
    sources = []
    seen = set()
    try:
        for query, role in queries:
            hit = next(
                (item for item in store.search(query, 5) if item["source_id"] not in seen),
                None,
            )
            if hit is None:
                continue
            seen.add(hit["source_id"])
            sources.append(
                {
                    "source_id": hit["source_id"],
                    "title": hit["title"],
                    "locator": hit["locator"],
                    "quote": _excerpt(hit["text"], query),
                    "role": role,
                    "evidence_role": hit["evidence_role"],
                }
            )
    except (OSError, ValueError, sqlite3.Error):
        return []
    return sources


def _min(sec: int) -> str:
    return f"{max(1, round(sec / 60))} min"


def _judge(value: float, baseline: float, key: str) -> tuple[str, str]:
    ratio = (value - baseline) / baseline if baseline else 0
    if ratio > 0.08:
        return "较平时略高", "high"
    if ratio < -0.08:
        return "低于个人基线" if key == "HRV" else ("偏少" if key in ("睡眠", "步数") else "较平时偏低"), "low"
    return "接近基线", "normal"


class AutoPlanRequest(BaseModel):
    plan_id: str | None = None


def _context_key(context: Context) -> str:
    """Stable world fingerprint; context.id is deliberately excluded."""
    payload = context.model_dump(exclude={"id"})
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _build_context(container, context_id: str | None = None) -> tuple[Context, dict, dict]:
    """Build the one canonical Context used by dashboard and execution."""
    world = container.sim_world
    now = world.virtual_time
    solar_term, season = temporal.solar_term_for(now.month, now.day)
    shichen_id, shichen_name = temporal.shichen_for(now.hour)
    period = temporal.period_for(now.hour)
    assessment = world.assess()
    state = assessment["state"]
    fatigue, recovery, arousal = state["fatigue"], state["recovery"], state["arousal"]

    if recovery < 0.45 or arousal > 0.6:
        goal = "relax"
    elif period == "late_night" and fatigue > 0.5:
        goal = "sleep_prepare"
    elif fatigue > 0.6:
        goal = "daily_wellness"
    elif period in ("early_morning", "morning"):
        goal = "refresh"
    else:
        goal = "daily_wellness"

    devices = ContextDevices(
        audio=world.devices.get("speaker", True),
        display=world.devices.get("phone", True),
        diffuser=world.devices.get("diffuser", False),
        light=world.devices.get("light", True),
        wearable=world.devices.get("watch", True),
    )
    context = Context(
        id=context_id or ids.gen_id("ctx"),
        state=ContextState(
            goal=goal,
            energy=max(1, min(5, round(5 - fatigue * 4))),
            tension=max(1, min(5, round(1 + arousal * 4))),
        ),
        scene=ContextScene(type=SCENES[world.scene_key]["scene_type"], duration_sec=1200),
        devices=devices,
        constraints=ContextConstraints(),
    )
    context.time = ContextTime(
        datetime=now.isoformat(timespec="seconds"),
        period=period,
        solar_term=solar_term,
        season=season,
        traditional_period=f"{shichen_name}({shichen_id})",
    )
    time_data = {
        "ganzhi": lunar.ganzhi_year(now.year),
        "lunar": lunar.lunar_chinese(now),
        "date": f"{now.month}月{now.day}日 · {WEEK_CN[now.weekday()]}",
        "solar_term": solar_term,
        "term_meaning": lunar.SOLAR_TERM_MEANING.get(solar_term, ""),
        "shichen": f"{shichen_name} · {SHICHEN_NOTE.get(shichen_id, '')}",
        "period": period,
    }
    return context, assessment, time_data


def _decorate_plan(plan) -> None:
    """Put the stable class label beside each skill-specific display name."""
    for step in plan.steps:
        display_name = SKILL_DISPLAY.get(step.skill_id, step.skill_id)
        step.parameters["display_name"] = display_name


async def _recommendation(container):
    # ponytail: one shared Demo world; scope this lock per user if worlds become personal.
    async with container.plan_recommendation_lock:
        for _ in range(3):
            context, assessment, time_data = _build_context(container)
            key = _context_key(context)
            world = deepcopy(container.sim_world.snapshot())
            cached = container.plan_recommendation
            if not cached or cached["context_key"] != key:
                protocol_result = container.protocol_engine.match(context)
                plan, planner = await container.orchestrator.generate_plan(context, protocol_result)
                current_context, _, _ = _build_context(container)
                if _context_key(current_context) != key:
                    continue
                _decorate_plan(plan)
                container.store.put_context(context)
                container.store.put_plan(plan)
                container.recommended_plan_contexts[plan.id] = key
                cached = {
                    "context": context,
                    "context_key": key,
                    "plan": plan,
                    "planner": planner,
                    "protocol_result": protocol_result,
                }
                container.plan_recommendation = cached
            return {**cached, "world": world, "assessment": assessment, "time": time_data}
    return None


def _plan_summary_steps(plan) -> list[dict]:
    steps = []
    for step in plan.steps:
        display_name = step.parameters.get("display_name") or SKILL_DISPLAY.get(step.skill_id, step.skill_id)
        steps.append(
            {
                "skill_id": step.skill_id,
                "display_name": display_name,
                "name": display_name,
                "duration_sec": step.duration_sec,
                "duration": _min(step.duration_sec),
            }
        )
    return steps


@router.get("/home")
async def home(request: Request):
    container = request.app.state.container
    recommendation = await _recommendation(container)
    if recommendation is None:
        return err("PLAN_STALE", "当前调摄依据持续变化，请稍后重新获取方案。")
    world = recommendation["world"]
    obs = world["observation"]
    base = STATE_MODES[world["state_mode"]]
    context = recommendation["context"]
    assessment, time_data = recommendation["assessment"], recommendation["time"]
    period = context.time.period
    solar_term = context.time.solar_term
    shichen_name = context.time.traditional_period.split("(")[0]
    goal = context.state.goal
    energy, tension = context.state.energy, context.state.tension
    protocol_result = recommendation["protocol_result"]
    formal_plan = recommendation["plan"]
    raw_steps = [step.model_dump() for step in formal_plan.steps]

    selected_categories = {
        skill.def_.category
        for step in formal_plan.steps
        if (skill := container.registry.get(step.skill_id)) is not None
    }
    prefer_cn = [
        PREFER_CN[t] for t in protocol_result.prefer
        if t in PREFER_CN and t not in protocol_result.avoid and (
            PREFER_SKILL_CATEGORY.get(t) is None
            or PREFER_SKILL_CATEGORY[t] in selected_categories
        )
    ]
    avoid_cn = [AVOID_CN.get(t, t) for t in protocol_result.avoid]

    steps = _plan_summary_steps(formal_plan)

    # --- 第二层：手表（相对个人基线） ---
    metrics = [
        {"key": "心率", "value": obs["heart_rate"], "unit": "bpm", "baseline": base["hr"]},
        {"key": "脉搏率", "value": obs["pulse_rate"], "unit": "次/min", "baseline": base["hr"]},
        {"key": "脉搏波幅", "value": obs["pulse_amplitude"], "unit": "归一值", "baseline": base["pulse_amplitude"]},
        {"key": "HRV", "value": obs["hrv"], "unit": "ms", "baseline": base["hrv"]},
        {"key": "睡眠", "value": obs["sleep_hours"], "unit": "h", "baseline": 7.2},
        {"key": "步数", "value": obs["steps"], "unit": "", "baseline": 8000},
    ]
    for m in metrics:
        judge, bias = _judge(m["value"], m["baseline"], m["key"])
        m["judge"] = judge
        m["bias"] = bias

    watch = {
        "connected": world["devices"].get("watch", True),
        "source": "⌚ 模拟 Watch · 状态模式同步" if world["devices"].get("watch", True) else "⌚ 模拟 Watch · 未连接",
        "updated_at": world["last_observation"][:5],
        "metrics": metrics,
    }

    # --- 第三层：状态总结 ---
    state_data = {"summary": assessment["summary"], "detail": assessment["detail"]}

    # --- 第四层：建议 ---
    plan = {
        "id": formal_plan.id,
        "context_key": recommendation["context_key"],
        "planner": recommendation["planner"],
        "title": "当前建议" if period not in ("late_night", "evening") else "今晚建议",
        "updated_at": f"{world['last_state_update'][:5]}更新",
        "advice": f"宜 · {ADVICE.get(goal, '顺时调摄')}",
        "prefer": prefer_cn,
        "avoid": avoid_cn,
        "steps": steps,
        "can_start": bool(formal_plan.steps),
        "matched_protocols": protocol_result.matched_protocols,
        "evidence": {
            "basis": [
                {"label": "当前状态", "value": f"{assessment['summary']}；精力 {energy}/5，紧张 {tension}/5"},
                {"label": "时辰节气", "value": f"{shichen_name}（{period}）· {solar_term}"},
                {"label": "当前场景", "value": f"{world['scene_name']} · {world['location']}"},
                {
                    "label": "可用设备",
                    "value": "、".join(
                        name for key, name in (("speaker", "音箱"), ("phone", "屏幕"), ("light", "灯光"), ("diffuser", "香薰机"), ("watch", "手表"))
                        if world["devices"].get(key, False)
                    ) or "无",
                },
                {
                    "label": "约束状态",
                    "value": (
                        ("未设置运动限制" if context.constraints.exercise else "不安排运动")
                        + "；"
                        + ("香味敏感" if context.constraints.scent_sensitive else "未设置香味敏感")
                    ),
                },
            ],
            "sources": _literature_sources(raw_steps),
            "logic": (
                f"系统先根据“{assessment['summary']}”将目标定为“{ADVICE.get(goal, '顺时调摄')}”，"
                f"再由 {len(protocol_result.matched_protocols)} 条时辰、状态与场景规则筛出“{('、'.join(prefer_cn) or '温和')}”方向；"
                f"当前方案从实际选中的 {len(steps)} 项能力中编排，按 20 分钟预算并遵守相关强度上限。"
            ),
            "note": "文献用于说明文化来源与干预设计依据，不等同于医疗诊断或疗效证明。",
        },
    }

    return ok(
        {
            "time": time_data,
            "watch": watch,
            "state": state_data,
            "plan": plan,
            "recent": recent_summary(container),
        }
    )


@router.post("/plans/auto")
async def auto_plan(request: Request, req: AutoPlanRequest | None = None):
    """Create a session from the current dashboard recommendation."""
    container = request.app.state.container
    recommendation = await _recommendation(container)
    if recommendation is None:
        return err("PLAN_STALE", "当前调摄依据持续变化，请稍后重新获取方案。")
    plan = recommendation["plan"]

    if req and req.plan_id and req.plan_id != plan.id:
        return err("PLAN_STALE", "当前调摄依据已变化，请返回首页获取最新方案。")
    if not plan.steps:
        return err("NO_AVAILABLE_PLAN", "当前设备与场景下暂无可执行的调摄方案。")

    context = recommendation["context"]
    assessment, time_data = recommendation["assessment"], recommendation["time"]
    protocol_result = recommendation["protocol_result"]
    planner = recommendation["planner"]
    session = container.store.create_session()
    session.context_id = context.id
    session.plan_id = plan.id
    container.store.update_session(session)

    return ok(
        {
            "context_id": context.id,
            "session_id": session.id,
            "plan": plan.model_dump(),
            "planner": planner,
            "context_key": recommendation["context_key"],
            "protocol_result": protocol_result.model_dump(),
            "execution_speed": recommendation["world"]["time_scale"],
            "time": time_data,
            "state": {"summary": assessment["summary"], "detail": assessment["detail"]},
        }
    )
