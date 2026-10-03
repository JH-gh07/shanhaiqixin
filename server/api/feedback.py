"""Feedback API."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request

from ..shared import ids
from ..shared.response import ok
from ..shared.schemas import Feedback
from .deps import get_container

router = APIRouter(tags=["feedback"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@router.post("/feedback")
def submit_feedback(feedback: Feedback, request: Request):
    container = get_container(request)
    if not feedback.id:
        feedback.id = ids.gen_id("feedback")
    container.store.record_feedback(feedback)

    if feedback.session_id:
        session = container.store.get_session(feedback.session_id)
        if session is not None:
            session.feedback_id = feedback.id
            if session.status != "ended_early":
                session.status = "completed"
            session.completed_at = _now_iso()
            container.store.update_session(session)

    return ok({"feedback_id": feedback.id, "skill_scores": container.store.skill_scores})
