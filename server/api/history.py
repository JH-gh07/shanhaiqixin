"""History / 调摄历程 endpoints.

Returns a light trend summary for the home screen, and the fuller history page
data (trend + week stats + records + per-session detail). Demo data is
deterministic; real sessions append on top once the runtime produces them.
"""
from __future__ import annotations

from fastapi import APIRouter, Request

from ..shared.response import err, ok

router = APIRouter(tags=["history"])

# 近 7 日状态趋势（recovery / fatigue，0~1 归一化）
TREND = [
    {"label": "一", "recovery": 0.55, "fatigue": 0.40},
    {"label": "二", "recovery": 0.50, "fatigue": 0.50},
    {"label": "三", "recovery": 0.62, "fatigue": 0.34},
    {"label": "四", "recovery": 0.46, "fatigue": 0.56},
    {"label": "五", "recovery": 0.40, "fatigue": 0.60},
    {"label": "六", "recovery": 0.52, "fatigue": 0.48},
    {"label": "今", "recovery": 0.34, "fatigue": 0.66},
]

WEEK_STATS = {"sessions": 4, "duration_min": 82, "avg_rating": 4.3}
FREQUENT = ["吐纳", "舒缓音景"]

RECORDS = [
    {
        "id": "demo_3",
        "date_label": "今天 · 秋分 · 子时",
        "title": "晚间舒缓",
        "skills": ["吐纳", "音乐", "香氛"],
        "duration_min": 25,
        "rating": 4.5,
    },
    {
        "id": "demo_2",
        "date_label": "10月1日 · 秋分 · 申时",
        "title": "午后调整",
        "skills": ["音乐", "轻活动"],
        "duration_min": 15,
        "rating": 4.0,
    },
    {
        "id": "demo_1",
        "date_label": "9月30日 · 秋分 · 辰时",
        "title": "清晨恢复",
        "skills": ["吐纳", "音乐", "生活调摄"],
        "duration_min": 18,
        "rating": 4.5,
    },
]

DETAILS = {
    "demo_3": {
        "date_label": "秋分 · 子时",
        "datetime": "10月3日 22:30",
        "title": "晚间舒缓",
        "before": {"hr": 84, "hrv": 31, "tension": 4, "recovery": "偏低"},
        "skills": [
            {"name": "吐纳", "duration": "8 min"},
            {"name": "音乐", "duration": "20 min"},
            {"name": "香氛", "duration": "20 min"},
            {"name": "灯光", "duration": "低刺激"},
        ],
        "after": {"hr": 79, "hrv": 35, "tension": 2},
        "feedback": {"comfort": 4, "aroma": "稍浓"},
    },
    "demo_2": {
        "date_label": "秋分 · 申时",
        "datetime": "10月1日 15:20",
        "title": "午后调整",
        "before": {"hr": 76, "hrv": 40, "tension": 3, "recovery": "中"},
        "skills": [{"name": "音乐", "duration": "10 min"}, {"name": "轻活动", "duration": "5 min"}],
        "after": {"hr": 73, "hrv": 42, "tension": 2},
        "feedback": {"comfort": 4, "aroma": None},
    },
    "demo_1": {
        "date_label": "秋分 · 辰时",
        "datetime": "9月30日 08:10",
        "title": "清晨恢复",
        "before": {"hr": 70, "hrv": 44, "tension": 2, "recovery": "中"},
        "skills": [{"name": "吐纳", "duration": "6 min"}, {"name": "音乐", "duration": "10 min"}, {"name": "生活调摄", "duration": "2 min"}],
        "after": {"hr": 68, "hrv": 46, "tension": 2},
        "feedback": {"comfort": 5, "aroma": None},
    },
}


def recent_summary() -> dict:
    """Light '近期变化' block for the home screen."""
    return {
        "trend": TREND,
        "week_stats": WEEK_STATS,
        "frequent": FREQUENT,
    }


@router.get("/history")
def history(request: Request):
    return ok({"trend": TREND, "week_stats": WEEK_STATS, "frequent": FREQUENT, "records": RECORDS})


@router.get("/history/{session_id}")
def history_detail(session_id: str, request: Request):
    detail = DETAILS.get(session_id)
    if detail is None:
        return err("SESSION_NOT_FOUND", f"session {session_id} not found")
    return ok(detail)
