"""Execution API: start, poll and control plan execution."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ..shared.response import err, ok
from .deps import get_container
from .home import _build_context, _context_key

router = APIRouter(tags=["execution"])


class ExecutionCreateRequest(BaseModel):
    plan_id: str
    session_id: str = ""
    speed: float = Field(1.0, ge=1.0, le=600.0)


class ExecutionActionRequest(BaseModel):
    action: str  # stop | pause | resume


@router.post("/executions")
async def create_execution(req: ExecutionCreateRequest, request: Request):
    container = get_container(request)
    plan = container.store.get_plan(req.plan_id)
    if plan is None:
        return err("PLAN_NOT_FOUND", f"plan {req.plan_id} not found")
    recommended_key = container.recommended_plan_contexts.get(plan.id)
    if recommended_key is not None:
        current_context, _, _ = _build_context(container)
        recommendation = container.plan_recommendation
        if (
            _context_key(current_context) != recommended_key
            or recommendation is None
            or recommendation["plan"].id != plan.id
        ):
            return err("PLAN_STALE", "当前调摄依据已变化，请重新获取方案后开始。")
    context = container.store.get_context(plan.context_id)

    execution = container.execution_manager.create(plan, req.session_id, req.speed)
    container.execution_manager.start(execution.id, plan, context, req.speed)

    if req.session_id:
        session = container.store.get_session(req.session_id)
        if session is not None:
            session.execution_id = execution.id
            session.status = "executing"
            container.store.update_session(session)

    data = execution.model_dump()
    # Keep one release of compatibility with the previous browser client,
    # which read `execution_id` before the API began returning full objects.
    data["execution_id"] = execution.id
    return ok(data)


@router.get("/executions/{execution_id}")
def get_execution(execution_id: str, request: Request):
    container = get_container(request)
    execution = container.execution_manager.get(execution_id)
    if execution is None:
        return err("EXECUTION_NOT_FOUND", f"execution {execution_id} not found")
    if execution.session_id and execution.status in ("completed", "cancelled"):
        session = container.store.get_session(execution.session_id)
        if session is not None and not session.feedback_id:
            session.status = "awaiting_feedback" if execution.status == "completed" else "ended_early"
            session.completed_at = execution.completed_at or ""
            container.store.update_session(session)
    return ok(execution.model_dump())


@router.post("/executions/{execution_id}/actions")
def control_execution(execution_id: str, req: ExecutionActionRequest, request: Request):
    container = get_container(request)
    execution = container.execution_manager.get(execution_id)
    if execution is None:
        return err("EXECUTION_NOT_FOUND", f"execution {execution_id} not found")
    if req.action == "stop":
        execution = container.execution_manager.stop(execution_id)
    elif req.action == "pause":
        execution = container.execution_manager.pause(execution_id)
    elif req.action == "resume":
        execution = container.execution_manager.resume(execution_id)
    else:
        return err("ACTION_NOT_SUPPORTED", f"action {req.action} not supported")

    if execution and execution.session_id and execution.status == "cancelled":
        session = container.store.get_session(execution.session_id)
        if session is not None:
            session.status = "ended_early"
            session.completed_at = execution.completed_at or ""
            container.store.update_session(session)
    return ok(execution.model_dump())
