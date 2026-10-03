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
                    self._merge_constraints(result.constraints, constraints)
        result.prefer = self._dedup(result.prefer)
        result.avoid = self._dedup(result.avoid)
        return result

    @staticmethod
    def _merge_constraints(target: dict, incoming: dict) -> None:
        """合并协议约束：上限取最严（min）、下限取最严（max）、布尔取更严（and）。

        多条规则命中同一约束时，应取「更安全」的一侧，而不是按遍历顺序后写覆盖。
        """
        for key, value in incoming.items():
            if key not in target:
                target[key] = value
                continue
            prev = target[key]
            if key.startswith("max_") and isinstance(prev, (int, float)) and isinstance(value, (int, float)):
                target[key] = min(prev, value)
            elif key.startswith("min_") and isinstance(prev, (int, float)) and isinstance(value, (int, float)):
                target[key] = max(prev, value)
            elif isinstance(prev, bool) and isinstance(value, bool):
                target[key] = bool(prev) and bool(value)
            else:
                target[key] = value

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
