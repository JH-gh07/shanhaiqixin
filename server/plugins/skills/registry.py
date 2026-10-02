"""Skill Registry: holds all registered skills and filters candidates."""
from __future__ import annotations

from typing import Any, Optional

from ...shared.schemas import ProtocolResult
from .base import BaseSkill


class SkillRegistry:
    def __init__(self) -> None:
        self._skills: dict[str, BaseSkill] = {}

    def register(self, skill: BaseSkill) -> None:
        self._skills[skill.id] = skill

    def get(self, skill_id: str) -> Optional[BaseSkill]:
        return self._skills.get(skill_id)

    def all(self) -> list[BaseSkill]:
        return list(self._skills.values())

    def available(self, context: Any, protocol_result: ProtocolResult) -> list[BaseSkill]:
        return [s for s in self._skills.values() if s.can_handle(context, protocol_result)]

    def describe(self, context: Any, protocol_result: ProtocolResult) -> list[dict]:
        out = []
        for skill in self._skills.values():
            meta = skill.metadata()
            out.append(
                {
                    "id": meta.id,
                    "name": meta.name,
                    "category": meta.category,
                    "tags": meta.tags,
                    "available": skill.can_handle(context, protocol_result),
                    "requirements_devices": meta.requirements_devices,
                    "duration_sec": {
                        "min": meta.duration_min_sec,
                        "max": meta.duration_max_sec,
                        "default": meta.duration_default_sec,
                    },
                }
            )
        return out
