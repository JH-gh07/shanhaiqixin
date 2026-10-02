"""Plan API: match protocols and generate a validated plan."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from ..shared.response import err, ok
from .deps import get_container

router = APIRouter(tags=["plan"])


class PlanCreateRequest(BaseModel):
    context_id: str
    session_id: str = ""


@router.post("/plans")
async def create_plan(req: PlanCreateRequest, request: Request):
    container = get_container(request)
    context = container.store.get_context(req.context_id)
    if context is None:
        return err("CONTEXT_NOT_FOUND", f"context {req.context_id} not found")

    protocol_result = container.protocol_engine.match(context)
    plan, planner = await container.orchestrator.generate_plan(context, protocol_result)
    container.store.put_plan(plan)

    if req.session_id:
        session = container.store.get_session(req.session_id)
        if session is not None:
            session.plan_id = plan.id
            session.status = "planned"
            container.store.update_session(session)

    return ok(
        {
            "plan": plan.model_dump(),
            "planner": planner,
            "protocol_result": protocol_result.model_dump(),
        }
    )


@router.get("/plans/{plan_id}")
def get_plan(plan_id: str, request: Request):
    container = get_container(request)
    plan = container.store.get_plan(plan_id)
    if plan is None:
        return err("PLAN_NOT_FOUND", f"plan {plan_id} not found")
    return ok(plan.model_dump())
