"""Agent Orchestrator: decide skills/order/duration, then assemble a validated Plan.

Pipeline: Context + ProtocolResult + available skills -> (LLM | rule) picks steps
-> each Skill fills concrete parameters -> PlanValidator gates the result.
If the LLM is missing/fails/produces an invalid plan, we fall back to the rule
planner so the demo never breaks on an absent API key.
"""
from __future__ import annotations

from typing import Any, Optional

from ...plugins.skills.registry import SkillRegistry
from ...shared import ids
from ...shared.schemas import Plan, PlanStep, ProtocolResult
from .llm_provider import LLMProvider
from .planner_rule import RulePlanner
from .validator import PlanValidator


class AgentOrchestrator:
    def __init__(
        self,
        registry: SkillRegistry,
        validator: PlanValidator,
        rule_planner: RulePlanner,
        llm_provider: Optional[LLMProvider] = None,
    ):
        self.registry = registry
        self.validator = validator
        self.rule_planner = rule_planner
        self.llm_provider = llm_provider

    async def generate_plan(
        self,
        context: Any,
        protocol_result: ProtocolResult,
    ) -> tuple[Plan, str]:
        skills_desc = self.registry.describe(context, protocol_result)
        available = self.registry.available(context, protocol_result)

        plan: Optional[Plan] = None
        planner_used = "rule"

        if self.llm_provider is not None:
            try:
                raw = await self.llm_provider.generate_plan(context, protocol_result, skills_desc)
                candidate = self._assemble(raw, context, protocol_result)
                valid, _ = self.validator.validate(candidate, context, self.registry, protocol_result)
                if valid:
                    plan = candidate
                    planner_used = "llm"
            except Exception:
                plan = None

        if plan is None:
            raw = self.rule_planner.generate_plan(context, protocol_result, available)
            plan = self._assemble(raw, context, protocol_result)

        plan.status = "ready"
        plan.matched_protocols = protocol_result.matched_protocols
        plan.duration_sec = sum(s.duration_sec for s in plan.steps)
        return plan, planner_used

    def _assemble(self, raw: dict, context: Any, protocol_result: ProtocolResult) -> Plan:
        steps: list[PlanStep] = []
        for item in raw.get("steps", []):
            skill = self.registry.get(item.get("skill_id", ""))
            if skill is None:
                continue
            duration = int(item.get("duration_sec", skill.def_.duration_default_sec))
            duration = max(1, min(duration, skill.def_.duration_max_sec))
            params = skill.plan(context, protocol_result)
            params["duration_sec"] = duration
            steps.append(
                PlanStep(
                    step_id=ids.gen_id("step"),
                    skill_id=skill.id,
                    order=int(item.get("order", len(steps) + 1)),
                    duration_sec=duration,
                    parameters=params,
                    reason_codes=list(item.get("reason_codes", [])),
                )
            )
        return Plan(
            id=ids.gen_id("plan"),
            context_id=context.id,
            title=raw.get("title", ""),
            summary=raw.get("summary", ""),
            steps=steps,
        )
