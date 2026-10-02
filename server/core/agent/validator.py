"""Plan Validator: enforce skill existence, availability, parameters and budget."""
from __future__ import annotations

from typing import Any

from ...plugins.skills.registry import SkillRegistry
from ...shared.schemas import Plan, ProtocolResult


class PlanValidator:
    def validate(
        self,
        plan: Plan,
        context: Any,
        registry: SkillRegistry,
        protocol_result: ProtocolResult,
    ) -> tuple[bool, list[dict]]:
        errors: list[dict] = []
        total = 0
        for step in plan.steps:
            skill = registry.get(step.skill_id)
            if skill is None:
                errors.append({"code": "SKILL_NOT_FOUND", "skill_id": step.skill_id})
                continue
            if not skill.can_handle(context, protocol_result):
                errors.append({"code": "SKILL_NOT_AVAILABLE", "skill_id": step.skill_id})
            if step.duration_sec <= 0:
                errors.append(
                    {"code": "SKILL_PARAMETER_INVALID", "skill_id": step.skill_id, "message": "duration_sec <= 0"}
                )
            total += max(0, step.duration_sec)

        limit = context.scene.duration_sec
        if total > int(limit * 1.1):
            errors.append({"code": "PLAN_DURATION_EXCEEDED", "total_sec": total, "limit_sec": limit})

        if not plan.steps:
            errors.append({"code": "PLAN_EMPTY", "message": "no steps"})

        return (not errors), errors
