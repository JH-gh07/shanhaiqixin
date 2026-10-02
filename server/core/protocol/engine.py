"""Protocol Engine: load domain rules and match them against a Context.

A Protocol expresses "under this condition, prefer X, avoid Y, constrain Z".
Traditional-culture rules live here as prefer/avoid, NOT as hard medical bans.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import yaml

from ...shared.schemas import ProtocolResult


def _get_nested(data: dict, path: str) -> Any:
    cur: Any = data
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _apply_op(actual: Any, op: str, value: Any) -> bool:
    if op == "eq":
        return actual == value
    if op == "neq":
        return actual != value
    if op == "gt":
        return actual is not None and actual > value
    if op == "gte":
        return actual is not None and actual >= value
    if op == "lt":
        return actual is not None and actual < value
    if op == "lte":
        return actual is not None and actual <= value
    if op == "in":
        return actual in value
    if op == "not_in":
        return actual not in value
    if op == "exists":
        return actual is not None
    return False


def _match_one(actual: Any, expected: Any) -> bool:
    if isinstance(expected, dict) and "op" in expected:
        return _apply_op(actual, expected["op"], expected.get("value"))
    if isinstance(expected, list):
        return actual in expected
    return actual == expected


class ProtocolEngine:
    def __init__(self, protocols_dir: Path):
        self.protocols: list[dict] = []
        for path in sorted(protocols_dir.rglob("*.yaml")):
            self.protocols.extend(self._load(path))
        self.protocols.sort(key=lambda p: p.get("priority", 0), reverse=True)

    @staticmethod
    def _load(path: Path) -> list[dict]:
        with path.open("r", encoding="utf-8") as fh:
            docs = list(yaml.safe_load_all(fh))
        return [d for d in docs if isinstance(d, dict) and d.get("id")]

    def match(self, context: "object") -> ProtocolResult:  # noqa: F821
        ctx = context.model_dump() if hasattr(context, "model_dump") else dict(context)
        result = ProtocolResult()
        for proto in self.protocols:
            if self._matches(proto, ctx):
                result.matched_protocols.append(proto["id"])
                effects = proto.get("effects", {})
                result.prefer.extend(effects.get("prefer", []))
                result.avoid.extend(effects.get("avoid", []))
                constraints = effects.get("constraints", {})
                if isinstance(constraints, dict):
                    result.constraints.update(constraints)
        result.prefer = self._dedup(result.prefer)
        result.avoid = self._dedup(result.avoid)
        return result

    def _matches(self, proto: dict, ctx: dict) -> bool:
        cond = proto.get("condition")
        if not cond:
            return True
        for field_path, expected in cond.items():
            actual = _get_nested(ctx, field_path)
            if not _match_one(actual, expected):
                return False
        return True

    @staticmethod
    def _dedup(items: list[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for item in items:
            if item not in seen:
                seen.add(item)
                out.append(item)
        return out

    def list_ids(self) -> list[dict]:
        return [
            {"id": p["id"], "name": p.get("name", ""), "category": p.get("category", "")}
            for p in self.protocols
        ]
