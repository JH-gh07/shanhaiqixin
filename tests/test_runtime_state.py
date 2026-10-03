import asyncio
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from server.api.history import _journey
from server.core.execution.manager import ExecutionManager
from server.core.feedback.memory import MemoryStore
from server.core.simulation.world import STATE_MODES, SimWorld
from server.shared.schemas import (
    Context,
    ContextScene,
    ContextState,
    Execution,
    Feedback,
    Plan,
    PlanStep,
)


class EmptyRegistry:
    def get(self, _skill_id):
        return None


def test_state_modes_drive_both_pulse_fields():
    world = SimWorld()
    world.set_time(datetime(2026, 10, 4, 12))
    for mode, preset in STATE_MODES.items():
        state = world.set_state_mode(mode)
        assert state["observation"]["pulse_rate"] == preset["hr"]
        assert state["observation"]["pulse_amplitude"] == preset["pulse_amplitude"]


def test_execution_pause_freezes_and_resume_completes():
    async def scenario():
        manager = ExecutionManager(EmptyRegistry())
        plan = Plan(
            id="plan_test",
            steps=[PlanStep(step_id="step_test", skill_id="skill_test", order=1, duration_sec=4)],
        )
        execution = manager.create(plan, "session_test", speed=20)
        manager.start(execution.id, plan, None, speed=20)
        await asyncio.sleep(0.12)
        manager.pause(execution.id)
        paused_at = execution.elapsed_sec
        await asyncio.sleep(0.12)
        assert execution.elapsed_sec == paused_at
        manager.resume(execution.id)
        await asyncio.sleep(0.25)
        assert execution.status == "completed"
        assert execution.progress == 1

    asyncio.run(scenario())


def test_journey_uses_session_execution_and_feedback_chain():
    store = MemoryStore()
    context = Context(id="ctx_test", state=ContextState(goal="relax", energy=2, tension=4), scene=ContextScene())
    plan = Plan(
        id="plan_test",
        context_id=context.id,
        title="测试调摄",
        steps=[PlanStep(step_id="step_test", skill_id="skill_movement_breathing_001", order=1, duration_sec=120)],
    )
    session = store.create_session()
    session.context_id = context.id
    session.plan_id = plan.id
    session.execution_id = "execution_test"
    session.feedback_id = "feedback_test"
    store.put_context(context)
    store.put_plan(plan)
    store.update_session(session)
    store.record_feedback(Feedback(id="feedback_test", session_id=session.id, rating=4, completion=0.5))

    manager = ExecutionManager(EmptyRegistry())
    manager.executions["execution_test"] = Execution(
        id="execution_test",
        plan_id=plan.id,
        session_id=session.id,
        status="cancelled",
        elapsed_sec=60,
        total_duration_sec=120,
        progress=0.5,
    )
    container = type("Container", (), {"store": store, "execution_manager": manager})()
    data = _journey(container)

    assert data["records"][0]["status"] == "ended_early"
    assert data["records"][0]["duration_min"] == 1
    assert data["week_stats"]["avg_rating"] == 4
    assert data["storage"] == {"type": "memory", "survives_restart": False}


@pytest.mark.parametrize("refresh_home", [False, True])
def test_stale_recommendation_cannot_start_execution(monkeypatch, refresh_home):
    from server.main import create_app

    monkeypatch.setenv("OPC_LLM_PROVIDER", "rule")
    app = create_app()
    container = app.state.container
    with TestClient(app) as client:
        original = client.post("/api/v1/plans/auto").json()["data"]
        container.sim_world.toggle_device("diffuser", False)
        if refresh_home:
            client.get("/api/v1/home")
        response = client.post("/api/v1/executions", json={
            "plan_id": original["plan"]["id"], "session_id": original["session_id"],
        }).json()
        assert response["success"] is False
        assert response["error"]["code"] == "PLAN_STALE"
        assert not container.execution_manager.executions
        assert not container.store.get_session(original["session_id"]).execution_id

        current = client.post("/api/v1/plans/auto", json={}).json()["data"]
        response = client.post("/api/v1/executions", json={
            "plan_id": current["plan"]["id"], "session_id": current["session_id"],
        }).json()
        assert response["success"] is True
        execution = response["data"]
        assert execution["plan_id"] == current["plan"]["id"]
        assert [(s["step_id"], s["skill_id"]) for s in execution["steps"]] == [
            (s["step_id"], s["skill_id"]) for s in current["plan"]["steps"]
        ]
        client.post(f"/api/v1/executions/{execution['id']}/actions", json={"action": "stop"})
