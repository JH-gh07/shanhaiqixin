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
        order = 0

        # 1) 呼吸/静坐（movement），占用一部分时长
        want_breath = goal in ("relax", "sleep_prepare", "daily_wellness") or (
            "gentle_breathing" in prefer or "breathing" in prefer
        )
        if "movement" in by_cat and want_breath and total >= 360:
            breath_dur = min(480, max(180, total // 3))
            steps.append(
                {
                    "skill_id": by_cat["movement"].id,
                    "order": order,
                    "duration_sec": breath_dur,
                    "parameters": {},
                    "reason_codes": ["gentle_breathing", f"goal_{goal}"],
                }
            )
            order += 1

        # 2) 五音音景（sound），占剩余时长
        if "sound" in by_cat:
            used = sum(s["duration_sec"] for s in steps)
            music_dur = max(60, total - used)
            steps.append(
                {
                    "skill_id": by_cat["sound"].id,
                    "order": order,
                    "duration_sec": music_dur,
                    "parameters": {},
                    "reason_codes": ["sound", f"goal_{goal}"],
                }
            )
            order += 1

        # 3) 空间香氛（aroma），设置类短步骤
        if "aroma" in by_cat and goal in ("relax", "sleep_prepare", "refresh"):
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
