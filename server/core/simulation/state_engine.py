"""Minimal State Engine: Observation -> State assessment -> user-language summary.

This is a simplified deterministic mapping (not a clinical model). It turns
watch observations (HR/HRV/sleep/steps) into fatigue/recovery/arousal in 0~1,
then compresses them into a short Chinese summary for the home screen.
"""
from __future__ import annotations

from typing import Any


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def assess(obs: dict[str, Any]) -> dict[str, float]:
    hr = float(obs.get("heart_rate", 72))
    hrv = float(obs.get("hrv", 42))
    sleep = float(obs.get("sleep_hours", 7.2))
    steps = float(obs.get("steps", 8000))

    # fatigue: 睡眠少 -> 高；活动量高 -> 高
    fatigue = clamp(0.25 + (7.5 - sleep) * 0.16 + (steps - 8000) / 22000)
    # recovery: HRV 低 -> 低；睡眠少 -> 低
    recovery = clamp((hrv - 22) / 28 + (sleep - 5.5) * 0.04)
    # arousal: HR 高 -> 高
    arousal = clamp((hr - 55) / 45)

    return {"fatigue": round(fatigue, 2), "recovery": round(recovery, 2), "arousal": round(arousal, 2)}


def summarize(state: dict[str, float], period: str) -> tuple[str, str]:
    f, r, a = state["fatigue"], state["recovery"], state["arousal"]

    if r < 0.45 and f > 0.6:
        summary = "恢复偏低 · 疲劳较明显"
    elif r < 0.5:
        summary = "恢复偏低 · 精力一般"
    elif f > 0.6:
        summary = "疲劳偏高 · 宜休养"
    elif a > 0.65:
        summary = "精神较活跃 · 略紧绷"
    else:
        summary = "状态平稳 · 恢复良好"

    parts = []
    if f > 0.55:
        parts.append("身体疲劳偏高")
    if r < 0.5:
        parts.append("恢复偏慢")
    if a > 0.6:
        parts.append("精神仍较活跃")
    if not parts:
        parts.append("整体状态较为平衡")
    detail = "、".join(parts) + "，宜顺时调摄"

    if period in ("late_night", "evening"):
        summary = summary.replace("疲劳", "晚间疲劳", 1)
    return summary, detail
