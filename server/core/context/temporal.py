"""Temporal computation: daily period, traditional shichen, solar term & season.

All computations are deterministic from a local datetime in the user's timezone.
Time must be resolved to the user's LOCAL time before these helpers run — never
use server UTC as a substitute for the user's local time.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

# 二十四节气近似日期（公历，误差约 ±1 天，Demo 足够）
SOLAR_TERMS: list[tuple[int, int, str]] = [
    (1, 5, "小寒"), (1, 20, "大寒"), (2, 4, "立春"), (2, 19, "雨水"),
    (3, 5, "惊蛰"), (3, 20, "春分"), (4, 5, "清明"), (4, 20, "谷雨"),
    (5, 5, "立夏"), (5, 21, "小满"), (6, 5, "芒种"), (6, 21, "夏至"),
    (7, 7, "小暑"), (7, 23, "大暑"), (8, 7, "立秋"), (8, 23, "处暑"),
    (9, 7, "白露"), (9, 23, "秋分"), (10, 8, "寒露"), (10, 23, "霜降"),
    (11, 7, "立冬"), (11, 22, "小雪"), (12, 7, "大雪"), (12, 22, "冬至"),
]

_SEASON_BY_TERM = {
    "立春": "spring", "雨水": "spring", "惊蛰": "spring", "春分": "spring",
    "清明": "spring", "谷雨": "spring",
    "立夏": "summer", "小满": "summer", "芒种": "summer", "夏至": "summer",
    "小暑": "summer", "大暑": "summer",
    "立秋": "autumn", "处暑": "autumn", "白露": "autumn", "秋分": "autumn",
    "寒露": "autumn", "霜降": "autumn",
    "立冬": "winter", "小雪": "winter", "大雪": "winter", "冬至": "winter",
    "小寒": "winter", "大寒": "winter",
}

# 十二时辰（每时辰 2 小时；子时跨午夜）
SHICHEN: list[tuple[str, str, int, int]] = [
    ("zi", "子时", 23, 1), ("chou", "丑时", 1, 3), ("yin", "寅时", 3, 5),
    ("mao", "卯时", 5, 7), ("chen", "辰时", 7, 9), ("si", "巳时", 9, 11),
    ("wu", "午时", 11, 13), ("wei", "未时", 13, 15), ("shen", "申时", 15, 17),
    ("you", "酉时", 17, 19), ("xu", "戌时", 19, 21), ("hai", "亥时", 21, 23),
]


def parse_local(dt_str: Optional[str], tz_name: str) -> datetime:
    """Parse an ISO datetime and resolve it to the user's timezone.

    A naive datetime is treated as already being in the user's local time.
    """
    tz = ZoneInfo(tz_name)
    if not dt_str:
        return datetime.now(tz)
    dt = datetime.fromisoformat(dt_str)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def period_for(hour: int) -> str:
    if 5 <= hour < 7:
        return "early_morning"
    if 7 <= hour < 11:
        return "morning"
    if 11 <= hour < 13:
        return "noon"
    if 13 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 21:
        return "evening"
    return "late_night"


def shichen_for(hour: int) -> tuple[str, str]:
    for sid, name, start, end in SHICHEN:
        if start < end:
            if start <= hour < end:
                return sid, name
        else:  # 子时跨午夜
            if hour >= start or hour < end:
                return sid, name
    return "zi", "子时"


def solar_term_for(month: int, day: int) -> tuple[str, str]:
    """Return (solar_term_name, season)."""
    idx = 0
    for i, (m, d, _name) in enumerate(SOLAR_TERMS):
        if (month, day) >= (m, d):
            idx = i
        else:
            break
    name = SOLAR_TERMS[idx][2]
    return name, _SEASON_BY_TERM[name]
