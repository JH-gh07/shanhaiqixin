"""Runtime data models (Pydantic) mirroring contracts/*.schema.json.

Field conventions are frozen: duration in seconds (duration_sec), volume and
intensity as 0-100 integers (volume_pct / intensity_pct). Conversion from
legacy units happens only at the input/normalization boundary.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

Goal = Literal["relax", "sleep_prepare", "focus", "refresh", "daily_wellness"]
Period = Literal["early_morning", "morning", "noon", "afternoon", "evening", "late_night"]
SceneType = Literal["home", "office", "hotel", "outdoor", "travel", "other"]
Category = Literal["sound", "movement", "aroma", "food", "light"]


# --------------------------------------------------------------------------- #
# Context
# --------------------------------------------------------------------------- #
class ContextTime(BaseModel):
    datetime: str = ""
    timezone: str = "Asia/Shanghai"
    period: Period = "evening"
    solar_term: str = ""
    season: str = ""
    traditional_period: str = ""


class ContextState(BaseModel):
    goal: Goal = "relax"
    energy: int = Field(3, ge=1, le=5)
    tension: int = Field(3, ge=1, le=5)
    mood: str = ""


class ContextScene(BaseModel):
    type: SceneType = "home"
    duration_sec: int = Field(600, ge=60)
    environment: str = ""


class ContextDevices(BaseModel):
    audio: bool = True
    display: bool = True
    diffuser: bool = False
    light: bool = True
    wearable: bool = False


class ContextConstraints(BaseModel):
    exercise: bool = True
    scent_sensitive: bool = False


class Context(BaseModel):
    id: str = ""
    user_id: str = "user_001"
    time: ContextTime = Field(default_factory=ContextTime)
    state: ContextState
    scene: ContextScene
    devices: ContextDevices = Field(default_factory=ContextDevices)
    constraints: ContextConstraints = Field(default_factory=ContextConstraints)


class ContextCreateRequest(BaseModel):
    """User-facing input. duration_min is accepted at the boundary and converted."""
    goal: Optional[Goal] = None
    energy: Optional[int] = Field(None, ge=1, le=5)
    tension: Optional[int] = Field(None, ge=1, le=5)
    mood: Optional[str] = None
    scene_type: Optional[SceneType] = None
    duration_sec: Optional[int] = Field(None, ge=60)
    duration_min: Optional[int] = Field(None, ge=1)
    devices: ContextDevices = Field(default_factory=ContextDevices)
    constraints: ContextConstraints = Field(default_factory=ContextConstraints)
    timezone: str = "Asia/Shanghai"


# --------------------------------------------------------------------------- #
# Protocol
# --------------------------------------------------------------------------- #
class ProtocolResult(BaseModel):
    matched_protocols: list[str] = Field(default_factory=list)
    prefer: list[str] = Field(default_factory=list)
    avoid: list[str] = Field(default_factory=list)
    constraints: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Skill
# --------------------------------------------------------------------------- #
class SkillDef(BaseModel):
    id: str
    name: str
    version: str = "1.0.0"
    category: Category
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    duration_min_sec: int = 60
    duration_max_sec: int = 3600
    duration_default_sec: int = 300
    requirements_devices: list[str] = Field(default_factory=list)
    executor_type: str = "mock"


# --------------------------------------------------------------------------- #
# Plan
# --------------------------------------------------------------------------- #
class PlanStep(BaseModel):
    step_id: str
    skill_id: str
    order: int
    duration_sec: int = Field(ge=1)
    parameters: dict[str, Any] = Field(default_factory=dict)
    reason_codes: list[str] = Field(default_factory=list)


class Plan(BaseModel):
    id: str
    context_id: str = ""
    status: Literal["draft", "ready", "completed", "cancelled", "failed"] = "ready"
    title: str = ""
    summary: str = ""
    duration_sec: int = 0
    matched_protocols: list[str] = Field(default_factory=list)
    steps: list[PlanStep] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Execution
# --------------------------------------------------------------------------- #
class ExecutionStep(BaseModel):
    step_id: str
    skill_id: str
    status: Literal["pending", "running", "completed", "skipped", "failed"] = "pending"
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    result: dict[str, Any] = Field(default_factory=dict)


class Execution(BaseModel):
    id: str
    plan_id: str
    session_id: str = ""
    status: Literal["pending", "running", "paused", "completed", "cancelled", "failed"] = "pending"
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    current_step_id: Optional[str] = None
    progress: float = Field(0.0, ge=0.0, le=1.0)
    elapsed_sec: float = Field(0.0, ge=0.0)
    total_duration_sec: int = Field(0, ge=0)
    current_step_elapsed_sec: float = Field(0.0, ge=0.0)
    current_step_duration_sec: int = Field(0, ge=0)
    speed: float = Field(1.0, ge=1.0)
    steps: list[ExecutionStep] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Feedback / Memory
# --------------------------------------------------------------------------- #
class SkillFeedback(BaseModel):
    skill_id: str
    result: Literal["like", "dislike", "too_long", "too_short", "too_strong", "too_weak", "skip"]


class Feedback(BaseModel):
    id: str = ""
    session_id: str = ""
    plan_id: str = ""
    execution_id: str = ""
    rating: int = Field(3, ge=1, le=5)
    completion: float = Field(1.0, ge=0.0, le=1.0)
    state_after: dict[str, Any] = Field(default_factory=dict)
    skill_feedback: list[SkillFeedback] = Field(default_factory=list)
    comment: str = ""


# --------------------------------------------------------------------------- #
# Session
# --------------------------------------------------------------------------- #
class Session(BaseModel):
    id: str
    user_id: str = "user_001"
    context_id: str = ""
    plan_id: str = ""
    execution_id: str = ""
    feedback_id: str = ""
    status: str = "created"
    created_at: str = ""
    completed_at: str = ""
