"""Execution Manager: run a Plan step-by-step against mock executors.

The demo simulates real devices: each step maps to a canonical command (from
Skill.execute) and advances on an accelerated virtual clock. `speed` means
real 1s == virtual `speed` s.
"""
from __future__ import annotations

import asyncio
import time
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

    def create(self, plan: Plan, session_id: str, speed: float = 1.0) -> Execution:
        total = sum(step.duration_sec for step in plan.steps)
        execution = Execution(
            id=ids.gen_id("execution"),
            plan_id=plan.id,
            session_id=session_id,
            status="pending",
            total_duration_sec=total,
            speed=speed,
            steps=[ExecutionStep(step_id=s.step_id, skill_id=s.skill_id) for s in plan.steps],
        )
        self.executions[execution.id] = execution
        return execution

    def start(self, execution_id: str, plan: Plan, context: Any, speed: float = 1.0) -> str:
        execution = self.executions[execution_id]
        execution.status = "running"
        execution.started_at = execution.started_at or _now_iso()
        task = asyncio.create_task(self._run(execution_id, plan, context, speed))
        self._tasks[execution_id] = task
        return execution_id

    async def _run(self, execution_id: str, plan: Plan, context: Any, speed: float) -> None:
        execution = self.executions[execution_id]
        total = max(1, execution.total_duration_sec)

        for index, step in enumerate(plan.steps):
            estep = execution.steps[index]
            estep.status = "running"
            estep.started_at = _now_iso()
            execution.current_step_id = step.step_id
            execution.current_step_elapsed_sec = 0
            execution.current_step_duration_sec = step.duration_sec

            skill = self.registry.get(step.skill_id)
            if skill is not None:
                estep.result = skill.execute(step.parameters, context)

            last_tick = time.monotonic()
            try:
                while execution.current_step_elapsed_sec < step.duration_sec:
                    await asyncio.sleep(min(0.1, max(0.01, step.duration_sec / speed)))
                    now = time.monotonic()
                    delta = now - last_tick
                    last_tick = now
                    if execution.status == "paused":
                        continue
                    if execution.status != "running":
                        return
                    advanced = min(
                        delta * speed,
                        step.duration_sec - execution.current_step_elapsed_sec,
                    )
                    execution.current_step_elapsed_sec += advanced
                    completed_before = sum(
                        plan.steps[i].duration_sec for i in range(index)
                    )
                    execution.elapsed_sec = completed_before + execution.current_step_elapsed_sec
                    execution.progress = min(1.0, execution.elapsed_sec / total)
            except asyncio.CancelledError:
                return

            estep.status = "completed"
            estep.completed_at = _now_iso()

        execution.status = "completed"
        execution.completed_at = _now_iso()
        execution.progress = 1.0
        execution.elapsed_sec = execution.total_duration_sec
        execution.current_step_id = None
        execution.current_step_elapsed_sec = 0
        execution.current_step_duration_sec = 0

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
            for step in execution.steps:
                if step.status == "running":
                    step.status = "skipped"
                    step.completed_at = execution.completed_at
        return execution

    def pause(self, execution_id: str) -> Optional[Execution]:
        execution = self.executions.get(execution_id)
        if execution is not None and execution.status == "running":
            execution.status = "paused"
        return execution

    def resume(self, execution_id: str) -> Optional[Execution]:
        execution = self.executions.get(execution_id)
        if execution is not None and execution.status == "paused":
            execution.status = "running"
        return execution
