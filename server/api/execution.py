"""Execution API: start, poll and control plan execution."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ..shared.response import err, ok
from .deps import get_container

router = APIRouter(tags=["execution"])


class ExecutionCreateRequest(BaseModel):
    plan_id: str
    session_id: str = ""
    speed: float = Field(15.0, ge=1.0, le=600.0)


class ExecutionActionRequest(BaseModel):
    action: str  # stop | pause | resume


@router.post("/executions")
async def create_execution(req: ExecutionCreateRequest, request: Request):
    container = get_container(request)
    plan = container.store.get_plan(req.plan_id)
    if plan is None:
        return err("PLAN_NOT_FOUND", f"plan {req.plan_id} not found")
    context = container.store.get_context(plan.context_id)

    execution = container.execution_manager.create(plan, req.session_id)
    container.execution_manager.start(execution.id, plan, context, req.speed)

    if req.session_id:
        session = container.store.get_session(req.session_id)
        if session is not None:
            session.execution_id = execution.id
            session.status = "executing"
            container.store.update_session(session)

    return ok({"execution_id": execution.id, "status": "running"})


@router.get("/executions/{execution_id}")
def get_execution(execution_id: str, request: Request):
    container = get_container(request)
    execution = container.execution_manager.get(execution_id)
    if execution is None:
        return err("EXECUTION_NOT_FOUND", f"execution {execution_id} not found")
    return ok(execution.model_dump())


@router.post("/executions/{execution_id}/actions")
def control_execution(execution_id: str, req: ExecutionActionRequest, request: Request):
    container = get_container(request)
    execution = container.execution_manager.get(execution_id)
    if execution is None:
        return err("EXECUTION_NOT_FOUND", f"execution {execution_id} not found")
    if req.action == "stop":
        container.execution_manager.stop(execution_id)
        return ok({"execution_id": execution_id, "status": "cancelled"})
    return err("ACTION_NOT_SUPPORTED", f"action {req.action} not supported in v1")
