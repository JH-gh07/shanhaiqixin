"""Deterministic rule planner: keyless fallback and reproducible baseline."""
from __future__ import annotations

from typing import Any

_GOAL_TITLES = {
    "relax": "身心放松方案",
    "sleep_prepare": "睡前舒缓方案",
    "focus": "专注提神方案",
    "refresh": "恢复精神方案",
    "daily_wellness": "日常调摄方案",
}


class RulePlanner:
    def generate_plan(self, context: Any, protocol_result: Any, available_skills: list[Any]) -> dict:
        by_cat: dict[str, Any] = {}
        for skill in available_skills:
            by_cat.setdefault(skill.def_.category, skill)

        prefer = set(protocol_result.prefer)
        goal = context.state.goal
        total = context.scene.duration_sec
        steps: list[dict] = []
        order = 1

        # 先决定包含哪些能力（inclusion），再统一分配预算，避免设置类步骤事后叠加超时。
        want_breath = goal in ("relax", "sleep_prepare", "daily_wellness") or (
            "gentle_breathing" in prefer or "breathing" in prefer
        )
        use_movement = "movement" in by_cat and want_breath and total >= 360
        use_sound = "sound" in by_cat
        use_aroma = "aroma" in by_cat and goal in ("relax", "sleep_prepare", "refresh")
        use_light = "light" in by_cat and (
            context.time.period in ("late_night", "evening") or "low_stimulation" in prefer
        )
        use_food = "food" in by_cat and (
            goal in ("daily_wellness", "refresh", "focus")
            or not any((use_movement, use_sound, use_aroma, use_light))
        )

        # 预算分配：呼吸占 1/3（180–480s），设置类各 60s，音乐填剩余。
        breath_secs = min(480, max(180, total // 3)) if use_movement else 0
        setting_secs = 60 * (int(use_aroma) + int(use_light) + int(use_food))
        if use_sound:
            sound = by_cat["sound"]
            music_secs = total - breath_secs - setting_secs
            if music_secs < sound.def_.duration_min_sec:
                # 剩余不足音乐下限：压缩呼吸引导腾出空间，保证总时长不超预算。
                breath_secs = max(0, total - setting_secs - sound.def_.duration_min_sec)
                music_secs = sound.def_.duration_min_sec
            music_secs = max(0, min(music_secs, sound.def_.duration_max_sec))
        else:
            music_secs = 0

        # 组装（顺序固定：呼吸 → 音乐 → 香氛 → 灯光 → 食养）。
        if use_movement:
            steps.append(
                {
                    "skill_id": by_cat["movement"].id,
                    "order": order,
                    "duration_sec": breath_secs,
                    "parameters": {},
                    "reason_codes": ["gentle_breathing", f"goal_{goal}"],
                }
            )
            order += 1
        if use_sound and music_secs > 0:
            steps.append(
                {
                    "skill_id": by_cat["sound"].id,
                    "order": order,
                    "duration_sec": music_secs,
                    "parameters": {},
                    "reason_codes": ["sound", f"goal_{goal}"],
                }
            )
            order += 1
        if use_aroma:
            steps.append(
                {
                    "skill_id": by_cat["aroma"].id,
                    "order": order,
                    "duration_sec": 60,
                    "parameters": {},
                    "reason_codes": ["aroma", f"goal_{goal}"],
                }
            )
            order += 1
        if use_light:
            steps.append(
                {
                    "skill_id": by_cat["light"].id,
                    "order": order,
                    "duration_sec": 60,
                    "parameters": {},
                    "reason_codes": ["light", "low_stimulation", f"goal_{goal}"],
                }
            )
            order += 1
        if use_food:
            steps.append(
                {
                    "skill_id": by_cat["food"].id,
                    "order": order,
                    "duration_sec": 60,
                    "parameters": {},
                    "reason_codes": ["food", "seasonal", f"goal_{goal}"],
                }
            )
            order += 1

        return {
            "title": _GOAL_TITLES.get(goal, "身心调摄方案"),
            "summary": self._summary(context, steps),
            "steps": steps,
        }

    @staticmethod
    def _summary(context: Any, steps: list[dict]) -> str:
        cats = []
        for step in steps:
            cats.append(step["skill_id"].split("_")[1])
        return f"基于{context.time.period}时段与{context.state.goal}目标，编排 {', '.join(cats)} 能力。"
