"""Context Engine: normalize user input into a canonical Context.

Responsibilities (and only these): resolve time/solar term/shichen, apply
defaults, convert legacy units at the boundary. It does NOT decide fatigue,
pick music, or control devices.
"""
from __future__ import annotations

from ..context import temporal
from ...shared import ids
from ...shared.schemas import (
    Context,
    ContextCreateRequest,
    ContextScene,
    ContextState,
    ContextTime,
)


class ContextEngine:
    def build(self, req: ContextCreateRequest) -> Context:
        now = temporal.parse_local(None, req.timezone)
        period = temporal.period_for(now.hour)
        shichen_id, shichen_name = temporal.shichen_for(now.hour)
        solar_term, season = temporal.solar_term_for(now.month, now.day)

        # Duration: accept duration_sec first, else convert duration_min -> sec.
        duration_sec = req.duration_sec
        if duration_sec is None and req.duration_min is not None:
            duration_sec = req.duration_min * 60
        if duration_sec is None:
            duration_sec = 600

        goal = req.goal or "relax"
        energy = req.energy if req.energy is not None else 3
        tension = req.tension if req.tension is not None else 3

        time = ContextTime(
            datetime=now.isoformat(timespec="seconds"),
            timezone=req.timezone,
            period=period,
            solar_term=solar_term,
            season=season,
            traditional_period=f"{shichen_name}({shichen_id})",
        )
        state = ContextState(goal=goal, energy=energy, tension=tension, mood=req.mood or "")
        scene = ContextScene(
            type=req.scene_type or "home",
            duration_sec=duration_sec,
        )

        return Context(
            id=ids.gen_id("ctx"),
            user_id="user_001",
            time=time,
            state=state,
            scene=scene,
            devices=req.devices,
            constraints=req.constraints,
        )


# Also expose season for the demo payload.
def season_for(month: int, day: int) -> str:
    return temporal.solar_term_for(month, day)[1]
