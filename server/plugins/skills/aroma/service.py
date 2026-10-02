"""Aroma Skill (minimal stub): preset aroma profiles + intensity control.

First version is a deterministic stub; a real implementation would retrieve
from an approved Aroma Profile library and match device capabilities.
"""
from __future__ import annotations

from typing import Any

from ....shared.schemas import ProtocolResult, SkillDef
from ..base import BaseSkill


class AromaSkill(BaseSkill):
    PROFILES = {
        "aroma_001": {"name": "晚间舒缓香型", "tags": ["woody", "soft"], "default_intensity_pct": 20},
        "aroma_002": {"name": "清新提神香型", "tags": ["citrus", "fresh"], "default_intensity_pct": 25},
    }

    def __init__(self) -> None:
        super().__init__(
            SkillDef(
                id="skill_aroma_relax_001",
                name="和香空间香氛",
                version="1.0.0",
                category="aroma",
                description="香薰机香型控制（stub：预置 profile）",
                tags=["aroma", "relaxing", "gentle", "refreshing"],
                duration_min_sec=300,
                duration_max_sec=1800,
                duration_default_sec=900,
                requirements_devices=["diffuser"],
                executor_type="diffuser",
            )
        )

    def plan(self, context: Any, protocol: ProtocolResult) -> dict:
        profile_id = "aroma_002" if context.state.goal in ("focus", "refresh") else "aroma_001"
        profile = self.PROFILES[profile_id]
        intensity = profile["default_intensity_pct"]
        cap = protocol.constraints.get("max_aroma_intensity_pct")
        if isinstance(cap, int):
            intensity = min(intensity, cap)
        return {
            "aroma_id": profile_id,
            "name": profile["name"],
            "intensity_pct": intensity,
            "duration_sec": min(context.scene.duration_sec, 1200),
        }

    def execute(self, parameters: dict, context: Any) -> dict:
        return {"action": "set_aroma", **parameters}
