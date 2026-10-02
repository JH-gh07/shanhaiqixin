"""Skill base contract: metadata / can_handle / plan / execute.

A Skill describes "what the system can do" and produces a typed payload; it
never touches device protocols directly (Execution maps payload -> command).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ...shared.schemas import ProtocolResult, SkillDef


class BaseSkill(ABC):
    def __init__(self, definition: SkillDef):
        self.def_ = definition

    @property
    def id(self) -> str:
        return self.def_.id

    def metadata(self) -> SkillDef:
        return self.def_

    def can_handle(self, context: Any, protocol_result: ProtocolResult) -> bool:
        """Default availability check: device requirements + hard constraints.

        Only category-level avoid tags (movement/aroma/sound/...) hard-exclude a
        skill. Effect-level tags (high_stimulation/refreshing/...) are soft hints
        handled inside each Skill.plan(), not availability gates.
        """
        for device in self.def_.requirements_devices:
            if not getattr(context.devices, device, False):
                return False
        avoid = set(protocol_result.avoid)
        if self.def_.category in avoid:
            return False
        if self.def_.category == "movement" and protocol_result.constraints.get("exercise_allowed") is False:
            return False
        if self.def_.category == "aroma" and "aroma" in avoid:
            return False
        return True

    @abstractmethod
    def plan(self, context: Any, protocol_result: ProtocolResult) -> dict:
        """Return a typed parameter payload for this skill."""

    @abstractmethod
    def execute(self, parameters: dict, context: Any) -> dict:
        """Return the canonical execution request for the Execution layer."""
