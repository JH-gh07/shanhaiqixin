"""Sessions API: read back a full session chain."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..shared.response import err, ok
from .deps import get_container

router = APIRouter(tags=["sessions"])


@router.get("/sessions")
def list_sessions(request: Request):
    container = get_container(request)
    return ok({"sessions": [s.model_dump() for s in container.store.list_sessions()]})


@router.get("/sessions/{session_id}")
def get_session(session_id: str, request: Request):
    container = get_container(request)
    session = container.store.get_session(session_id)
    if session is None:
        return err("SESSION_NOT_FOUND", f"session {session_id} not found")
    return ok(session.model_dump())
