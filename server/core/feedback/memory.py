"""In-memory store for contexts/plans/sessions/feedback (demo scope; SQLite later)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from ...shared import ids
from ...shared.schemas import Feedback, Session


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MemoryStore:
    def __init__(self) -> None:
        self.contexts: dict[str, Any] = {}
        self.plans: dict[str, Any] = {}
        self.sessions: dict[str, Session] = {}
        self.feedback: list[Feedback] = []
        self.skill_scores: dict[str, float] = {}

    # contexts ------------------------------------------------------------- #
    def put_context(self, context: Any) -> Any:
        self.contexts[context.id] = context
        return context

    def get_context(self, context_id: str) -> Optional[Any]:
        return self.contexts.get(context_id)

    # plans ---------------------------------------------------------------- #
    def put_plan(self, plan: Any) -> Any:
        self.plans[plan.id] = plan
        return plan

    def get_plan(self, plan_id: str) -> Optional[Any]:
        return self.plans.get(plan_id)

    # sessions ------------------------------------------------------------- #
    def create_session(self, user_id: str = "user_001") -> Session:
        session = Session(id=ids.gen_id("session"), user_id=user_id, created_at=_now_iso())
        self.sessions[session.id] = session
        return session

    def get_session(self, session_id: str) -> Optional[Session]:
        return self.sessions.get(session_id)

    def update_session(self, session: Session) -> None:
        self.sessions[session.id] = session

    def list_sessions(self) -> list[Session]:
        return list(self.sessions.values())

    # feedback ------------------------------------------------------------- #
    def record_feedback(self, feedback: Feedback) -> None:
        self.feedback.append(feedback)
        for item in feedback.skill_feedback:
            current = self.skill_scores.get(item.skill_id, 0.5)
            if item.result == "like":
                self.skill_scores[item.skill_id] = min(1.0, current + 0.1)
            elif item.result in ("dislike", "too_strong", "too_weak"):
                self.skill_scores[item.skill_id] = max(0.0, current - 0.1)

    def get_feedback(self, feedback_id: str) -> Optional[Feedback]:
        return next((item for item in self.feedback if item.id == feedback_id), None)
