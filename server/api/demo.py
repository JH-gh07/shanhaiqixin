"""Demo 演示模式（虚拟世界控制台）endpoints.

The console controls the WORLD; the system re-perceives and re-plans on its own.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Request
from pydantic import BaseModel

from ..shared.response import ok

router = APIRouter(tags=["demo"])


class SceneReq(BaseModel):
    key: str


class ModeReq(BaseModel):
    mode: str


class AdvanceReq(BaseModel):
    hours: float


class SetTimeReq(BaseModel):
    datetime: str


class ScaleReq(BaseModel):
    scale: int


class DeviceReq(BaseModel):
    name: str
    on: bool


class EnvReq(BaseModel):
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    brightness: Optional[float] = None


class EventReq(BaseModel):
    event: str


@router.get("/demo/state")
def get_state(request: Request):
    return ok(request.app.state.container.sim_world.snapshot())


@router.post("/demo/scene")
def set_scene(req: SceneReq, request: Request):
    return ok(request.app.state.container.sim_world.set_scene(req.key))


@router.post("/demo/state-mode")
def set_mode(req: ModeReq, request: Request):
    return ok(request.app.state.container.sim_world.set_state_mode(req.mode))


@router.post("/demo/time/advance")
def advance(req: AdvanceReq, request: Request):
    return ok(request.app.state.container.sim_world.advance_time(req.hours))


@router.post("/demo/time/set")
def set_time(req: SetTimeReq, request: Request):
    dt = datetime.fromisoformat(req.datetime)
    return ok(request.app.state.container.sim_world.set_time(dt))


@router.post("/demo/time/scale")
def set_scale(req: ScaleReq, request: Request):
    return ok(request.app.state.container.sim_world.set_time_scale(req.scale))


@router.post("/demo/device")
def device(req: DeviceReq, request: Request):
    return ok(request.app.state.container.sim_world.toggle_device(req.name, req.on))


@router.post("/demo/environment")
def environment(req: EnvReq, request: Request):
    return ok(
        request.app.state.container.sim_world.set_environment(
            temperature=req.temperature, humidity=req.humidity, brightness=req.brightness
        )
    )


@router.post("/demo/event")
def event(req: EventReq, request: Request):
    return ok(request.app.state.container.sim_world.trigger_event(req.event))


@router.post("/demo/reevaluate")
def reevaluate(request: Request):
    return ok(request.app.state.container.sim_world.reevaluate())


@router.post("/demo/reset")
def reset(request: Request):
    return ok(request.app.state.container.sim_world.reset())
