"""Dependency container: wires engines, registry, orchestrator and stores."""
from __future__ import annotations

from dataclasses import dataclass

from . import config
from .core.agent.llm_provider import OpenAICompatibleProvider
from .core.agent.orchestrator import AgentOrchestrator
from .core.agent.planner_rule import RulePlanner
from .core.agent.validator import PlanValidator
from .core.context.engine import ContextEngine
from .core.execution.manager import ExecutionManager
from .core.feedback.memory import MemoryStore
from .core.protocol.engine import ProtocolEngine
from .plugins.skills.aroma.service import AromaSkill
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
    llm_provider: str


def build_container() -> Container:
    registry = SkillRegistry()
    registry.register(MusicSkill(config.MUSIC_INDEX_DIR / "music_index.json"))
    registry.register(MovementSkill())
    registry.register(AromaSkill())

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

    orchestrator = AgentOrchestrator(registry, validator, rule_planner, llm)
    execution_manager = ExecutionManager(registry)
    store = MemoryStore()

    return Container(
        context_engine=context_engine,
        protocol_engine=protocol_engine,
        registry=registry,
        orchestrator=orchestrator,
        validator=validator,
        execution_manager=execution_manager,
        store=store,
        llm_provider=provider,
    )
