"""Execution Manager: run a Plan step-by-step against mock executors.

The demo simulates real devices: each step maps to a canonical command (from
Skill.execute) and advances on an accelerated virtual clock. `speed` means
real 1s == virtual `speed` s.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Optional

from ...plugins.skills.registry import SkillRegistry
from ...shared import ids
from ...shared.schemas import Execution, ExecutionStep, Plan


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ExecutionManager:
    def __init__(self, registry: SkillRegistry):
        self.registry = registry
        self.executions: dict[str, Execution] = {}
        self._tasks: dict[str, asyncio.Task] = {}

    def create(self, plan: Plan, session_id: str) -> Execution:
        execution = Execution(
            id=ids.gen_id("execution"),
            plan_id=plan.id,
            session_id=session_id,
            status="pending",
            steps=[ExecutionStep(step_id=s.step_id, skill_id=s.skill_id) for s in plan.steps],
        )
        self.executions[execution.id] = execution
        return execution

    def start(self, execution_id: str, plan: Plan, context: Any, speed: float = 15.0) -> str:
        task = asyncio.create_task(self._run(execution_id, plan, context, speed))
        self._tasks[execution_id] = task
        return execution_id

    async def _run(self, execution_id: str, plan: Plan, context: Any, speed: float) -> None:
        execution = self.executions[execution_id]
        execution.status = "running"
        execution.started_at = _now_iso()
        total = max(1, sum(s.duration_sec for s in plan.steps))
        elapsed = 0

        for index, step in enumerate(plan.steps):
            estep = execution.steps[index]
            estep.status = "running"
            estep.started_at = _now_iso()
            execution.current_step_id = step.step_id

            skill = self.registry.get(step.skill_id)
            if skill is not None:
                estep.result = skill.execute(step.parameters, context)

            await asyncio.sleep(step.duration_sec / speed)

            estep.status = "completed"
            estep.completed_at = _now_iso()
            elapsed += step.duration_sec
            execution.progress = min(1.0, elapsed / total)

        execution.status = "completed"
        execution.completed_at = _now_iso()
        execution.progress = 1.0
        execution.current_step_id = None

    def get(self, execution_id: str) -> Optional[Execution]:
        return self.executions.get(execution_id)

    def stop(self, execution_id: str) -> Optional[Execution]:
        task = self._tasks.get(execution_id)
        if task is not None:
            task.cancel()
        execution = self.executions.get(execution_id)
        if execution is not None and execution.status in ("pending", "running", "paused"):
            execution.status = "cancelled"
            execution.completed_at = _now_iso()
        return execution
