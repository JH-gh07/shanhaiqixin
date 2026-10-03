"""Movement Skill (minimal stub): preset breathing/meditation exercises.

First version is a deterministic stub; a real implementation would retrieve
from a structured Exercise Profile library.
"""
from __future__ import annotations

from typing import Any

from ....shared.schemas import ProtocolResult, SkillDef
from ..base import BaseSkill


class MovementSkill(BaseSkill):
    EXERCISES = {
        "breathing_001": {
            "name": "基础慢呼吸",
            "breath_cycle_sec": 10,
            "mode": "gentle",
            "ambient_file": "M010_riverside-retreat-master.mp3",
            "ambient_volume_pct": 18,
            "breath_cues": True,
        },
        "breathing_002": {"name": "静坐观息", "breath_cycle_sec": 12, "mode": "meditation"},
    }

    def __init__(self) -> None:
        super().__init__(
            SkillDef(
                id="skill_movement_breathing_001",
                name="道家呼吸调息",
                version="1.0.0",
                category="movement",
                description="慢呼吸/静坐引导（stub：预置练习）",
                tags=["movement", "breathing", "gentle", "relaxing", "gentle_breathing"],
                duration_min_sec=120,
                duration_max_sec=900,
                duration_default_sec=300,
                requirements_devices=["display"],
                executor_type="display",
            )
        )

    def plan(self, context: Any, protocol: ProtocolResult) -> dict:
        duration = min(context.scene.duration_sec, 480)  # 呼吸最多 8 分钟
        exercise = self.EXERCISES["breathing_001"]
        return {
            "exercise_id": "breathing_001",
            "name": exercise["name"],
            "duration_sec": duration,
            "breath_cycle_sec": exercise["breath_cycle_sec"],
            "mode": exercise["mode"],
            "ambient_file": exercise["ambient_file"] if context.devices.audio else "",
            "ambient_volume_pct": exercise["ambient_volume_pct"],
            "breath_cues": exercise["breath_cues"] and context.devices.audio,
        }

    def execute(self, parameters: dict, context: Any) -> dict:
        return {"action": "guide_exercise", **parameters}
