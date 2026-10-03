"""Build the journey view from real in-memory session chains."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Request

from ..shared.response import err, ok

router = APIRouter(tags=["history"])

SKILL_NAMES = {
    "skill_sound_relax_001": "五音音景",
    "skill_movement_breathing_001": "呼吸调息",
    "skill_aroma_relax_001": "和香香氛",
    "skill_food_seasonal_001": "节气食养",
    "skill_light_ambient_001": "环境调摄",
}
STATUS_LABELS = {
    "planned": "未开始",
    "executing": "进行中",
    "paused": "已暂停",
    "awaiting_feedback": "已完成 · 未反馈",
    "ended_early": "中途结束",
    "completed": "已完成",
}
WEEKDAY_CN = "一二三四五六日"


def _parse_datetime(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return datetime.now(timezone.utc)


def _chain(container: Any, session: Any) -> tuple[Any, Any, Any]:
    plan = container.store.get_plan(session.plan_id) if session.plan_id else None
    execution = (
        container.execution_manager.get(session.execution_id)
        if session.execution_id else None
    )
    feedback = container.store.get_feedback(session.feedback_id) if session.feedback_id else None
    return plan, execution, feedback


def _status(session: Any, execution: Any, feedback: Any) -> str:
    if execution is not None and execution.status == "cancelled":
        return "ended_early"
    if feedback is not None:
        return "completed"
    if execution is not None:
        return {
            "completed": "awaiting_feedback",
            "paused": "paused",
            "running": "executing",
        }.get(execution.status, session.status)
    return session.status if session.status != "created" else "planned"


def _record(container: Any, session: Any) -> dict[str, Any]:
    plan, execution, feedback = _chain(container, session)
    context = container.store.get_context(session.context_id) if session.context_id else None
    status = _status(session, execution, feedback)
    created = _parse_datetime(session.created_at)
    time_bits = [created.astimezone().strftime("%m月%d日")]
    if context is not None:
        if context.time.solar_term:
            time_bits.append(context.time.solar_term)
        if context.time.traditional_period:
            time_bits.append(context.time.traditional_period.split("(")[0])
    skills = [SKILL_NAMES.get(step.skill_id, step.skill_id) for step in (plan.steps if plan else [])]
    elapsed = execution.elapsed_sec if execution is not None else 0
    return {
        "id": session.id,
        "date_label": " · ".join(time_bits),
        "title": plan.title if plan else "未命名调摄",
        "skills": skills,
        "duration_min": round(elapsed / 60, 1),
        "rating": feedback.rating if feedback is not None else None,
        "status": status,
        "status_label": STATUS_LABELS.get(status, status),
        "created_at": session.created_at,
    }


def _journey(container: Any) -> dict[str, Any]:
    sessions = sorted(
        container.store.list_sessions(),
        key=lambda item: item.created_at,
        reverse=True,
    )
    records = [_record(container, session) for session in sessions]

    today = date.today()
    days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    grouped: dict[date, list[Any]] = {day: [] for day in days}
    for session in sessions:
        day = _parse_datetime(session.created_at).astimezone().date()
        if day in grouped:
            grouped[day].append(session)

    trend = []
    for day in days:
        contexts = [
            container.store.get_context(session.context_id)
            for session in grouped[day]
            if session.context_id
        ]
        contexts = [context for context in contexts if context is not None]
        if contexts:
            recovery = sum(
                (context.state.energy / 5 + (6 - context.state.tension) / 5) / 2
                for context in contexts
            ) / len(contexts)
            fatigue = sum((5 - context.state.energy) / 4 for context in contexts) / len(contexts)
            trend.append({"label": WEEKDAY_CN[day.weekday()], "recovery": round(recovery, 2), "fatigue": round(fatigue, 2)})
        else:
            trend.append({"label": WEEKDAY_CN[day.weekday()], "recovery": None, "fatigue": None})

    started = [
        session for session in sessions
        if session.execution_id
        and _parse_datetime(session.created_at).astimezone().date() >= days[0]
    ]
    elapsed = 0.0
    ratings: list[int] = []
    skill_counts: Counter[str] = Counter()
    for session in started:
        plan, execution, feedback = _chain(container, session)
        if execution is not None:
            elapsed += execution.elapsed_sec
        if feedback is not None:
            ratings.append(feedback.rating)
        if plan is not None:
            skill_counts.update(SKILL_NAMES.get(step.skill_id, step.skill_id) for step in plan.steps)

    stats = {
        "sessions": len(started),
        "duration_min": round(elapsed / 60, 1),
        "avg_rating": round(sum(ratings) / len(ratings), 1) if ratings else None,
    }
    return {
        "trend": trend,
        "week_stats": stats,
        "frequent": [name for name, _count in skill_counts.most_common(2)],
        "records": records,
        "storage": {"type": "memory", "survives_restart": False},
    }


def recent_summary(container: Any) -> dict[str, Any]:
    data = _journey(container)
    return {key: data[key] for key in ("trend", "week_stats", "frequent")}


@router.get("/history")
def history(request: Request):
    return ok(_journey(request.app.state.container))


@router.get("/history/{session_id}")
def history_detail(session_id: str, request: Request):
    container = request.app.state.container
    session = container.store.get_session(session_id)
    if session is None:
        return err("SESSION_NOT_FOUND", f"session {session_id} not found")

    plan, execution, feedback = _chain(container, session)
    context = container.store.get_context(session.context_id) if session.context_id else None
    record = _record(container, session)
    details = {
        "id": session.id,
        "title": record["title"],
        "date_label": record["date_label"],
        "datetime": _parse_datetime(session.created_at).astimezone().strftime("%Y-%m-%d %H:%M"),
        "status": record["status"],
        "status_label": record["status_label"],
        "duration_min": record["duration_min"],
        "context": {
            "energy": context.state.energy if context else None,
            "tension": context.state.tension if context else None,
            "goal": context.state.goal if context else None,
            "scene": context.scene.type if context else None,
        },
        "skills": [
            {
                "name": SKILL_NAMES.get(step.skill_id, step.skill_id),
                "duration": f"{round(step.duration_sec / 60, 1)} min",
            }
            for step in (plan.steps if plan else [])
        ],
        "execution": {
            "progress": round(execution.progress, 3) if execution else 0,
            "elapsed_sec": round(execution.elapsed_sec, 1) if execution else 0,
            "total_duration_sec": execution.total_duration_sec if execution else 0,
        },
        "feedback": (
            {"rating": feedback.rating, "completion": feedback.completion, "comment": feedback.comment}
            if feedback else None
        ),
    }
    return ok(details)
