"""Skills + protocols introspection API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..shared.response import ok
from .deps import get_container

router = APIRouter(tags=["skills"])


@router.get("/skills")
def list_skills(request: Request):
    container = get_container(request)
    return ok({"skills": [s.metadata().model_dump() for s in container.registry.all()]})


@router.get("/protocols")
def list_protocols(request: Request):
    container = get_container(request)
    return ok({"protocols": container.protocol_engine.list_ids()})
