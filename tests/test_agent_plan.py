"""Agent 编排系统提示词 · 输入输出契约验收测试（任务 A）。

覆盖：
- 提示词结构完整性（10 层 + 安全红线）
- JSON 输出契约示例可解析，且与 Orchestrator 消费字段一致
- _extract_json 对 Markdown 围栏 / 散文包裹 / 非法输入的鲁棒性
- Mock LLM 输入输出矩阵：合法 / 幻觉 skill / 超预算 / 违背 avoid / 空步骤 / 非 dict
- 无 API key 时的规则回退，以及端到端 HTTP 流程

注意：tests/test_knowledge_corpus.py 依赖 opencc，当前环境未安装会致其收集失败，
与本文件无关。运行本文件：pytest tests/test_agent_plan.py -q
"""
from __future__ import annotations

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from server.container import build_container
from server.core.agent.llm_provider import LLMProvider, SYSTEM_PROMPT, _extract_json
from server.core.agent.orchestrator import AgentOrchestrator
from server.core.agent.planner_rule import RulePlanner
from server.shared.schemas import (
    Context, ContextConstraints, ContextCreateRequest, ContextDevices,
    ContextScene, ContextState, ContextTime,
)


class MockLLMProvider(LLMProvider):
    """返回受控 raw dict 的假 LLM，用于逐条验证编排契约。"""

    def __init__(self, raw):
        self.raw = raw

    async def generate_plan(self, context, protocol_result, skills_desc):
        return self.raw


@pytest.fixture(scope="module")
def container():
    return build_container()


def _context(container, goal="relax", scene_type="home", duration_sec=600,
             devices=None, constraints=None):
    req = ContextCreateRequest(
        goal=goal,
        energy=3,
        tension=3,
        scene_type=scene_type,
        duration_sec=duration_sec,
        devices=devices or ContextDevices(),
        constraints=constraints or ContextConstraints(),
    )
    return container.context_engine.build(req)


def _orchestrator(container, raw):
    return AgentOrchestrator(container.registry, container.validator, RulePlanner(), MockLLMProvider(raw))


def _plan(container, raw, goal="relax", scene_type="home", duration_sec=600,
          devices=None, constraints=None):
    ctx = _context(container, goal=goal, scene_type=scene_type, duration_sec=duration_sec,
                   devices=devices, constraints=constraints)
    proto = container.protocol_engine.match(ctx)
    return asyncio.run(_orchestrator(container, raw).generate_plan(ctx, proto))


# --------------------------------------------------------------------------- #
# 提示词结构
# --------------------------------------------------------------------------- #
def test_prompt_has_all_ten_layers():
    sections = [
        "产品定位与安全边界",
        "语言与审美",
        "你的职责边界",
        "输入解读",
        "硬约束",
        "用户状态解释规则",
        "场景与设备约束",
        "知识库引用与 PDF 原页核验",
        "个性化与历史偏好",
        "禁止事项",
        "输出契约",
        "异常与降级",
    ]
    for s in sections:
        assert s in SYSTEM_PROMPT, f"提示词缺少层级：{s}"


def test_prompt_safety_redline():
    for word in ("诊断", "处方", "疗效", "治愈", "治疗"):
        assert word in SYSTEM_PROMPT, f"提示词未出现安全红线词：{word}"
    # 必须是「禁止/不」语境，而非承诺
    assert "禁止输出诊断" in SYSTEM_PROMPT or "绝不涉及疾病诊断" in SYSTEM_PROMPT


def test_prompt_json_contract_is_parseable():
    for line in SYSTEM_PROMPT.splitlines():
        stripped = line.strip()
        if stripped.startswith('{"title": "方案标题'):
            obj = json.loads(stripped)
            assert set(obj) == {"title", "summary", "steps"}
            step = obj["steps"][0]
            assert set(step) == {"skill_id", "order", "duration_sec", "parameters", "reason_codes"}
            assert step["parameters"] == {}
            assert isinstance(step["duration_sec"], int)
            assert isinstance(step["order"], int)
            assert step["reason_codes"][0].startswith("goal_")
            return
    pytest.fail("提示词中的 JSON 契约示例未找到或无法解析")


def test_input_contract_matches_registry_describe(container):
    """提示词「输入解读」里写的 available_skills 字段必须与 registry.describe 一致。"""
    ctx = _context(container)
    proto = container.protocol_engine.match(ctx)
    skills = container.registry.describe(ctx, proto)
    assert skills, "应有可用能力"
    for s in skills:
        assert set(s) == {"id", "name", "category", "tags", "available",
                          "requirements_devices", "duration_sec"}, f"字段不符：{sorted(s)}"
        assert set(s["duration_sec"]) == {"min", "max", "default"}


def test_breathing_plan_includes_optional_soundscape(container):
    ctx = _context(container)
    proto = container.protocol_engine.match(ctx)
    parameters = container.registry.get("skill_movement_breathing_001").plan(ctx, proto)
    assert parameters["ambient_file"].endswith(".mp3")
    assert parameters["ambient_volume_pct"] == 18
    assert parameters["breath_cues"] is True


# --------------------------------------------------------------------------- #
# _extract_json 鲁棒性
# --------------------------------------------------------------------------- #
def test_extract_json_plain():
    assert _extract_json('{"a": 1}') == {"a": 1}


def test_extract_json_markdown_fence():
    assert _extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert _extract_json('```\n{"a": 1}\n```') == {"a": 1}


def test_extract_json_prose_wrapped():
    assert _extract_json('好的，方案如下：{"a": 1} 以上。') == {"a": 1}


def test_extract_json_invalid_raises():
    with pytest.raises(json.JSONDecodeError):
        _extract_json("这里完全没有 JSON")


# --------------------------------------------------------------------------- #
# Mock LLM 输入输出矩阵
# --------------------------------------------------------------------------- #
def test_llm_valid_plan_accepted(container):
    raw = {
        "title": "晨间舒展",
        "summary": "以呼吸调息开场，再以五音音景陪伴放松。",
        "steps": [
            {"skill_id": "skill_movement_breathing_001", "order": 1,
             "duration_sec": 240, "parameters": {}, "reason_codes": ["goal_relax", "gentle_breathing"]},
            {"skill_id": "skill_sound_relax_001", "order": 2,
             "duration_sec": 360, "parameters": {}, "reason_codes": ["goal_relax", "sound"]},
        ],
    }
    plan, planner = _plan(container, raw)
    assert planner == "llm"
    assert plan.status == "ready"
    assert plan.title == "晨间舒展"
    assert len(plan.steps) == 2
    assert [s.skill_id for s in plan.steps] == ["skill_movement_breathing_001", "skill_sound_relax_001"]
    assert sum(s.duration_sec for s in plan.steps) == 600
    assert [s.order for s in plan.steps] == [1, 2]


def test_llm_hallucinated_skill_falls_back(container):
    raw = {
        "title": "x", "summary": "x",
        "steps": [{"skill_id": "skill_nonexistent_999", "order": 1,
                   "duration_sec": 300, "parameters": {}, "reason_codes": ["goal_relax"]}],
    }
    plan, planner = _plan(container, raw)
    assert planner == "rule"
    assert plan.steps, "回退规则应产出非空方案"
    assert "skill_nonexistent_999" not in [s.skill_id for s in plan.steps]


def test_llm_over_budget_falls_back(container):
    raw = {
        "title": "x", "summary": "x",
        "steps": [{"skill_id": "skill_sound_relax_001", "order": 1,
                   "duration_sec": 700, "parameters": {}, "reason_codes": ["goal_relax"]}],
    }
    plan, planner = _plan(container, raw)
    assert planner == "rule"
    # 规则回退的预算纪律：设置类步骤（light/food）不扣减音乐时长，可能到 duration*1.1
    # （校验器 PLAN_DURATION_EXCEEDED 的容差）。此处只校验不超过系统契约上限。
    assert sum(s.duration_sec for s in plan.steps) <= int(600 * 1.1)


def test_llm_violates_avoid_falls_back(container):
    # 嗅觉敏感 → avoid: [aroma]，即便 diffuser 存在，aroma 也不可用
    plan, planner = _plan(
        container,
        {"title": "x", "summary": "x",
         "steps": [{"skill_id": "skill_aroma_relax_001", "order": 1,
                    "duration_sec": 300, "parameters": {}, "reason_codes": ["goal_relax"]}]},
        devices=ContextDevices(diffuser=True),
        constraints=ContextConstraints(scent_sensitive=True),
    )
    assert planner == "rule"
    assert "skill_aroma_relax_001" not in [s.skill_id for s in plan.steps]


def test_llm_empty_steps_falls_back(container):
    plan, planner = _plan(container, {"title": "x", "summary": "x", "steps": []})
    assert planner == "rule"
    assert plan.steps


def test_llm_non_dict_falls_back(container):
    plan, planner = _plan(container, "这不是 JSON 对象")
    assert planner == "rule"
    assert plan.steps


def test_llm_office_scene_avoids_movement_and_aroma(container):
    """办公场景 protocol 会 avoid movement/aroma，规则回退应不含二者。"""
    plan, _ = _plan(container, {"title": "x", "summary": "x", "steps": []}, goal="focus", scene_type="office")
    cats = {s.skill_id.split("_")[1] for s in plan.steps}
    assert "movement" not in cats and "aroma" not in cats


# --------------------------------------------------------------------------- #
# 协议引擎约束合并（max_* 取最严）
# --------------------------------------------------------------------------- #
def test_protocol_max_constraint_takes_strictest(container):
    """高压力(40) + 低精力(50) 同时命中，max_intensity_pct 应取更严的 40，而非后写覆盖成 50。"""
    req = ContextCreateRequest(goal="relax", energy=2, tension=4, scene_type="home", duration_sec=600)
    ctx = container.context_engine.build(req)
    proto = container.protocol_engine.match(ctx)
    assert "protocol_high_tension" in proto.matched_protocols
    assert "protocol_low_energy" in proto.matched_protocols
    assert proto.constraints.get("max_intensity_pct") == 40


def test_protocol_exercise_ban_not_overridden(container):
    """禁止功法（exercise_allowed:false）不能被其它规则覆盖成真。"""
    req = ContextCreateRequest(goal="relax", scene_type="home", duration_sec=600,
                               constraints=ContextConstraints(exercise=False))
    ctx = container.context_engine.build(req)
    proto = container.protocol_engine.match(ctx)
    assert proto.constraints.get("exercise_allowed") is False
    # 规则回退不应包含 movement
    plan, _ = asyncio.run(container.orchestrator.generate_plan(ctx, proto))
    assert "movement" not in {s.skill_id.split("_")[1] for s in plan.steps}


# --------------------------------------------------------------------------- #
# 规则回退预算（不超时）
# --------------------------------------------------------------------------- #
def _demo_context(duration_sec=900):
    return Context(
        id="ctx_demo_budget",
        time=ContextTime(datetime="2026-10-02T23:30:00", timezone="Asia/Shanghai",
                         period="late_night", solar_term="秋分", season="autumn",
                         traditional_period="子时(23)"),
        state=ContextState(goal="relax", energy=2, tension=4, mood="工作一天有点紧绷"),
        scene=ContextScene(type="home", duration_sec=duration_sec, environment="卧室，光线偏暗"),
        devices=ContextDevices(audio=True, display=True, diffuser=True, light=True, wearable=True),
        constraints=ContextConstraints(exercise=True, scent_sensitive=False),
    )


def test_rule_plan_never_exceeds_budget(container):
    ctx = _demo_context(900)
    proto = container.protocol_engine.match(ctx)
    plan, planner = asyncio.run(container.orchestrator.generate_plan(ctx, proto))
    assert planner == "rule"
    total = sum(s.duration_sec for s in plan.steps)
    assert total > 0
    assert total <= 900, f"规则回退超预算：{total} > 900"


def test_rule_plan_budget_for_short_sessions(container):
    """短时长（6 分钟）也要守住预算（音乐下限触发呼吸压缩的边界场景）。"""
    ctx = _demo_context(360)
    proto = container.protocol_engine.match(ctx)
    plan, _ = asyncio.run(container.orchestrator.generate_plan(ctx, proto))
    total = sum(s.duration_sec for s in plan.steps)
    assert total <= 360, f"短时长超预算：{total} > 360"


def test_rule_plan_has_device_free_fallback(container):
    ctx = _context(
        container,
        goal="relax",
        devices=ContextDevices(audio=False, display=False, diffuser=False, light=False, wearable=False),
    )
    proto = container.protocol_engine.match(ctx)
    available = container.registry.available(ctx, proto)
    raw = container.orchestrator.rule_planner.generate_plan(ctx, proto, available)
    assert [step["skill_id"] for step in raw["steps"]] == ["skill_food_seasonal_001"]


# --------------------------------------------------------------------------- #
# 端到端（无 key → 规则回退）
# --------------------------------------------------------------------------- #
def test_end_to_end_http_rule_path(container):
    from server.main import app

    client = TestClient(app)
    r = client.post("/api/v1/context", json={
        "goal": "relax", "energy": 2, "tension": 4,
        "scene_type": "home", "duration_sec": 600,
    })
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    ctx_id = body["data"]["context"]["id"]

    r2 = client.post("/api/v1/plans", json={"context_id": ctx_id})
    assert r2.status_code == 200
    payload = r2.json()["data"]
    assert payload["planner"] == "rule", "无 API key 时应走规则编排"
    plan = payload["plan"]
    assert plan["status"] == "ready"
    assert plan["title"] and plan["summary"]
    assert len(plan["steps"]) >= 1
    for s in plan["steps"]:
        assert s["duration_sec"] > 0
        assert s["skill_id"].startswith("skill_")
        assert s["order"] >= 1
    # 与 protocol_result 的 avoid 不冲突
    avoid = set(payload["protocol_result"]["avoid"])
    for s in plan["steps"]:
        cat = s["skill_id"].split("_")[1]
        assert cat not in avoid

    execution_response = client.post("/api/v1/executions", json={"plan_id": plan["id"], "speed": 600})
    assert execution_response.status_code == 200
    execution = execution_response.json()["data"]
    assert execution["id"]
    assert execution["execution_id"] == execution["id"]
    client.post(f"/api/v1/executions/{execution['id']}/actions", json={"action": "stop"})
