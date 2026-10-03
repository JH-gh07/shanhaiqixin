"""Dependency container: wires engines, registry, orchestrator and stores."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from . import config
from .core.agent.llm_provider import OpenAICompatibleProvider
from .core.agent.orchestrator import AgentOrchestrator
from .core.agent.planner_rule import RulePlanner
from .core.agent.validator import PlanValidator
from .core.context.engine import ContextEngine
from .core.execution.manager import ExecutionManager
from .core.feedback.memory import MemoryStore
from .core.protocol.engine import ProtocolEngine
from .core.simulation.world import SimWorld
from .plugins.skills.aroma.service import AromaSkill
from .plugins.skills.food.service import FoodSkill
from .plugins.skills.light.service import LightSkill
from .plugins.skills.movement.service import MovementSkill
from .plugins.skills.music.service import MusicSkill
from .plugins.skills.registry import SkillRegistry


@dataclass
class Container:
    context_engine: ContextEngine
    protocol_engine: ProtocolEngine
    registry: SkillRegistry
    orchestrator: AgentOrchestrator
    validator: PlanValidator
    execution_manager: ExecutionManager
    store: MemoryStore
    sim_world: SimWorld
    llm_provider: str
    plan_recommendation: dict[str, Any] | None = None
    recommended_plan_contexts: dict[str, str] = field(default_factory=dict)
    plan_recommendation_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


def build_container() -> Container:
    registry = SkillRegistry()
    registry.register(MusicSkill(config.MUSIC_INDEX_DIR / "music_index.json"))
    registry.register(MovementSkill())
    registry.register(AromaSkill())
    registry.register(FoodSkill())
    registry.register(LightSkill())

    context_engine = ContextEngine()
    protocol_engine = ProtocolEngine(config.PROTOCOLS_DIR)
    validator = PlanValidator()
    rule_planner = RulePlanner()

    provider = config.resolve_llm_provider()
    llm = None
    if provider == "deepseek":
        llm = OpenAICompatibleProvider(
            config.DEEPSEEK_API_KEY,
            config.DEEPSEEK_BASE_URL,
            config.LLM_MODEL or "deepseek-chat",
            config.LLM_TIMEOUT_SEC,
        )
    elif provider == "openai":
        llm = OpenAICompatibleProvider(
            config.OPENAI_API_KEY,
            config.OPENAI_BASE_URL,
            config.LLM_MODEL or "gpt-4o-mini",
            config.LLM_TIMEOUT_SEC,
        )
    elif provider == "siliconflow":
        llm = OpenAICompatibleProvider(
            config.SICIFLOW_API_KEY,
            config.SICIFLOW_API_URL,
            config.SICIFLOW_MODEL or "Qwen/Qwen3-32B",
            config.LLM_TIMEOUT_SEC,
        )

    orchestrator = AgentOrchestrator(registry, validator, rule_planner, llm)
    execution_manager = ExecutionManager(registry)
    store = MemoryStore()
    sim_world = SimWorld()

    return Container(
        context_engine=context_engine,
        protocol_engine=protocol_engine,
        registry=registry,
        orchestrator=orchestrator,
        validator=validator,
        execution_manager=execution_manager,
        store=store,
        sim_world=sim_world,
        llm_provider=provider,
    )
