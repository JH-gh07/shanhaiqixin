"""Light / 环境调摄 Skill (stub): ambient light & environment adjustment.

Returns a light target (brightness / color temperature) rather than touching
device protocol directly. First version is deterministic.
"""
from __future__ import annotations

from typing import Any

from ....shared.schemas import ProtocolResult, SkillDef
from ..base import BaseSkill


class LightSkill(BaseSkill):
    def __init__(self) -> None:
        super().__init__(
            SkillDef(
                id="skill_light_ambient_001",
                name="环境调摄",
                version="1.0.0",
                category="light",
                description="灯光/环境调摄（stub：低刺激、暖光）",
                tags=["light", "low_stimulation", "relaxing"],
                duration_min_sec=60,
                duration_max_sec=1800,
                duration_default_sec=300,
                requirements_devices=["light"],
                executor_type="light",
            )
        )

    def plan(self, context: Any, protocol: ProtocolResult) -> dict:
        period = context.time.period
        prefer = set(protocol.prefer)
        if period in ("late_night", "evening") or "low_stimulation" in prefer:
            brightness, color = 30, "warm"
        elif "focusing" in prefer:
            brightness, color = 80, "neutral"
        else:
            brightness, color = 60, "neutral"
        return {
            "brightness_pct": brightness,
            "color_temp": color,
            "duration_sec": min(context.scene.duration_sec, 1800),
        }

    def execute(self, parameters: dict, context: Any) -> dict:
        return {
            "action": "set_light",
            "brightness_pct": parameters.get("brightness_pct", 40),
            "color_temp": parameters.get("color_temp", "warm"),
        }
