"""Dashboard and ritual use the same recommendation for the current world."""
import asyncio
from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api.home import _build_context, _context_key, _recommendation, router
from server.container import build_container


class CountingLLM:
    def __init__(self):
        self.calls = 0

    async def generate_plan(self, context, protocol_result, skills_desc):
        self.calls += 1
        return {
            "title": "当前吐纳方案",
            "summary": "舒缓呼吸",
            "steps": [{"skill_id": "skill_movement_breathing_001", "order": 1,
                       "duration_sec": 600, "reason_codes": ["gentle_breathing"]}],
        }


@pytest.fixture
def app():
    app = FastAPI()
    app.state.container = build_container()
    app.state.container.orchestrator.llm_provider = None
    app.state.container.sim_world.set_time(datetime(2026, 10, 4, 23, 36))
    app.include_router(router, prefix="/api/v1")
    return app


@pytest.mark.parametrize("use_llm", [False, True])
def test_home_and_auto_share_plan_context_steps_and_labels(app, use_llm):
    container = app.state.container
    llm = CountingLLM()
    if use_llm:
        container.orchestrator.llm_provider = llm
    with TestClient(app) as client:
        home = client.get("/api/v1/home").json()["data"]
        summary = home["plan"]
        auto = client.post("/api/v1/plans/auto", json={"plan_id": summary["id"]}).json()["data"]
        again = client.get("/api/v1/home").json()["data"]["plan"]

    formal = auto["plan"]
    assert summary["id"] == formal["id"] == again["id"]
    assert summary["context_key"] == auto["context_key"]
    assert container.recommended_plan_contexts[formal["id"]] == auto["context_key"]
    assert [(s["skill_id"], s["duration_sec"], s["name"]) for s in summary["steps"]] == [
        (s["skill_id"], s["duration_sec"], s["parameters"]["display_name"]) for s in formal["steps"]
    ]
    session = container.store.get_session(auto["session_id"])
    assert session.plan_id == formal["id"]
    assert session.context_id == formal["context_id"] == auto["context_id"]
    assert auto["planner"] == ("llm" if use_llm else "rule")
    if use_llm:
        assert llm.calls == 1
        assert "柔和音景" not in summary["prefer"]
        assert "香氛" not in summary["prefer"]
        assert "低光" not in summary["prefer"]


def test_auto_then_home_reuses_recommendation_and_rejects_stale_id(app):
    container = app.state.container
    with TestClient(app) as client:
        first = client.post("/api/v1/plans/auto", json={}).json()["data"]
        home = client.get("/api/v1/home").json()["data"]["plan"]
        assert first["plan"]["id"] == home["id"]
        container.sim_world.toggle_device("diffuser", False)
        stale = client.post("/api/v1/plans/auto", json={"plan_id": home["id"]}).json()
        assert stale["success"] is False
        assert stale["error"]["code"] == "PLAN_STALE"
        current = client.get("/api/v1/home").json()["data"]["plan"]
        assert current["id"] != home["id"]
        assert current["context_key"] != home["context_key"]
        assert "skill_aroma_relax_001" not in [s["skill_id"] for s in current["steps"]]
        assert container.recommended_plan_contexts[home["id"]] == home["context_key"]


def test_concurrent_requests_share_one_generation(app):
    async def scenario():
        container = app.state.container
        generate = container.orchestrator.generate_plan
        calls = 0

        async def slow_generate(context, protocol_result):
            nonlocal calls
            calls += 1
            await asyncio.sleep(0)
            return await generate(context, protocol_result)

        container.orchestrator.generate_plan = slow_generate
        first, second = await asyncio.gather(_recommendation(container), _recommendation(container))
        assert first["plan"].id == second["plan"].id
        assert calls == 1

    asyncio.run(scenario())


def test_world_change_during_generation_refreshes_plan_and_evidence(app):
    container = app.state.container
    generate = container.orchestrator.generate_plan
    calls = 0

    async def changing_generate(context, protocol_result):
        nonlocal calls
        calls += 1
        result = await generate(context, protocol_result)
        if calls == 1:
            container.sim_world.set_scene("office")
        return result

    container.orchestrator.generate_plan = changing_generate
    with TestClient(app) as client:
        home = client.get("/api/v1/home").json()["data"]
    assert calls == 2
    basis = {row["label"]: row["value"] for row in home["plan"]["evidence"]["basis"]}
    assert basis["当前场景"] == "办公室 · 工位"
    assert "香薰机" not in basis["可用设备"]
    assert "skill_aroma_relax_001" not in [s["skill_id"] for s in home["plan"]["steps"]]
    context, _, _ = _build_context(container)
    assert home["plan"]["context_key"] == _context_key(context)


def test_continuously_changing_world_returns_stale_without_caching(app):
    container = app.state.container
    generate = container.orchestrator.generate_plan

    async def changing_generate(context, protocol_result):
        result = await generate(context, protocol_result)
        container.sim_world.advance_time(1)
        return result

    container.orchestrator.generate_plan = changing_generate
    with TestClient(app) as client:
        response = client.get("/api/v1/home").json()
    assert response["success"] is False
    assert response["error"]["code"] == "PLAN_STALE"
    assert container.plan_recommendation is None
    assert container.recommended_plan_contexts == {}
