"""Context API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..shared.response import err, ok
from ..shared.schemas import ContextCreateRequest
from .deps import get_container

router = APIRouter(tags=["context"])


@router.post("/context")
def create_context(req: ContextCreateRequest, request: Request):
    container = get_container(request)
    context = container.context_engine.build(req)
    container.store.put_context(context)
    session = container.store.create_session()
    session.context_id = context.id
    container.store.update_session(session)
    return ok({"context": context.model_dump(), "session_id": session.id})


@router.get("/context/{context_id}")
def get_context(context_id: str, request: Request):
    container = get_container(request)
    context = container.store.get_context(context_id)
    if context is None:
        return err("CONTEXT_NOT_FOUND", f"context {context_id} not found")
    return ok(context.model_dump())
