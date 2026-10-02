"""Music Skill (deep implementation): metadata + ffprobe-driven retrieval.

The Music Skill consumes an already-normalized Context + ProtocolResult and
returns a typed payload (track_id, volume_pct, intensity_pct, ...). It never
re-defines user state. Track selection is deterministic for reproducibility.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from ....shared.schemas import ProtocolResult, SkillDef
from ..base import BaseSkill


class MusicSkill(BaseSkill):
    def __init__(self, index_path: Path):
        super().__init__(
            SkillDef(
                id="skill_sound_relax_001",
                name="五音音景",
                version="1.0.0",
                category="sound",
                description="五音/环境音乐能力：低刺激放松、专注、睡前音景",
                tags=["sound", "relaxing", "focusing", "refreshing", "sleep_inducing", "low_stimulation", "gentle"],
                duration_min_sec=120,
                duration_max_sec=3600,
                duration_default_sec=600,
                requirements_devices=["audio"],
                executor_type="audio",
            )
        )
        self.index = self._load_index(index_path)

    @staticmethod
    def _load_index(path: Path) -> list[dict]:
        if not path or not path.exists():
            return []
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh).get("tracks", [])

    # -- helpers ----------------------------------------------------------- #
    def _target_intensity_pct(self, context: Any, protocol: ProtocolResult) -> int:
        prefer = set(protocol.prefer)
        if "sleep_inducing" in prefer or "low_stimulation" in prefer:
            base = 30
        elif "focusing" in prefer:
            base = 55
        elif "refreshing" in prefer:
            base = 50
        else:
            base = 45
        cap = protocol.constraints.get("max_intensity_pct")
        return min(base, cap) if isinstance(cap, int) else base

    def _volume_pct(self, context: Any, protocol: ProtocolResult) -> int:
        base = 30 if context.state.goal == "sleep_prepare" else 40
        cap = protocol.constraints.get("max_intensity_pct")
        return min(base, cap) if isinstance(cap, int) else base

    def _select_track(self, intensity_pct: int, duration_sec: int) -> dict:
        if not self.index:
            return {}
        floor = min(duration_sec, 300)
        candidates = [t for t in self.index if (t.get("duration_sec") or 0) >= floor]
        if not candidates:
            candidates = self.index
        ordered = sorted(candidates, key=lambda t: t.get("mean_volume_db") or 0)
        # 低强度取最舒缓端，高强度取响度较高端，中等取中间
        if intensity_pct <= 40:
            pick = ordered[0]
        elif intensity_pct >= 60:
            pick = ordered[-1]
        else:
            pick = ordered[len(ordered) // 2]
        return pick

    # -- contract ---------------------------------------------------------- #
    def plan(self, context: Any, protocol: ProtocolResult) -> dict:
        target = self._target_intensity_pct(context, protocol)
        duration = context.scene.duration_sec
        track = self._select_track(target, duration)
        return {
            "track_id": track.get("track_id", ""),
            "name": track.get("name", ""),
            "file": track.get("file", ""),
            "duration_sec": min(duration, int(track.get("duration_sec") or duration)),
            "volume_pct": self._volume_pct(context, protocol),
            "intensity_pct": target,
        }

    def execute(self, parameters: dict, context: Any) -> dict:
        return {
            "action": "play_audio",
            "track_id": parameters.get("track_id"),
            "name": parameters.get("name"),
            "file": parameters.get("file"),
            "volume_pct": parameters.get("volume_pct", 40),
            "duration_sec": parameters.get("duration_sec"),
        }
