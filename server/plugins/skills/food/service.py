"""Food / 节气食养 Skill (stub): preset seasonal-food + lifestyle advice.

First version is a deterministic stub returning preset content by solar term.
It is a content skill (no hardware), consistent with 04 专项设计.
"""
from __future__ import annotations

from typing import Any

from ....shared.schemas import ProtocolResult, SkillDef
from ..base import BaseSkill

# 二十四节气 → (应季食材, 食养建议)
SOLAR_TERM_FOOD = {
    "立春": ("荠菜", "宜疏肝气，尝鲜荠菜"),
    "雨水": ("山药", "健脾祛湿，宜食山药"),
    "惊蛰": ("梨", "润肺防燥，宜食梨"),
    "春分": ("荠菜", "阴阳相半，饮食宜平"),
    "清明": ("青团", "清明尝青，柔肝明目"),
    "谷雨": ("香椿", "雨生百谷，食椿健脾"),
    "立夏": ("绿豆", "夏日养心，宜食绿豆"),
    "小满": ("苦菜", "清心泻火，宜食苦味"),
    "芒种": ("青梅", "生津止渴，宜食青梅"),
    "夏至": ("面条", "夏至养心，宜食汤面"),
    "小暑": ("莲藕", "清暑健脾，宜食莲藕"),
    "大暑": ("冬瓜", "消暑利水，宜食冬瓜"),
    "立秋": ("百合", "润燥养肺，宜食百合"),
    "处暑": ("鸭肉", "滋阴润燥，宜食鸭肉"),
    "白露": ("银耳", "润肺生津，宜食银耳"),
    "秋分": ("山药", "秋燥渐起，宜食山药"),
    "寒露": ("芝麻", "滋阴润燥，宜食芝麻"),
    "霜降": ("柿子", "润肺健脾，宜食柿子"),
    "立冬": ("羊肉", "温补御寒，宜食羊肉"),
    "小雪": ("萝卜", "冬吃萝卜，顺气助消"),
    "大雪": ("红枣", "温补气血，宜食红枣"),
    "冬至": ("饺子", "冬至进补，宜食饺子"),
    "小寒": ("糯米", "温养脾胃，宜食糯米"),
    "大寒": ("桂圆", "温补收尾，宜食桂圆"),
}


class FoodSkill(BaseSkill):
    def __init__(self) -> None:
        super().__init__(
            SkillDef(
                id="skill_food_seasonal_001",
                name="节气食养",
                version="1.0.0",
                category="food",
                description="节气食养与生活调摄建议（stub：预置内容）",
                tags=["food", "nourishing", "gentle", "seasonal"],
                duration_min_sec=60,
                duration_max_sec=600,
                duration_default_sec=120,
                requirements_devices=[],
                executor_type="content",
            )
        )

    def plan(self, context: Any, protocol: ProtocolResult) -> dict:
        term = context.time.solar_term or "秋分"
        ingredient, advice = SOLAR_TERM_FOOD.get(term, ("山药", "顺时食养"))
        lifestyle = "少量多次饮水、适时起身活动" if context.time.period not in ("late_night",) else "少量温和饮水、准备休息"
        return {
            "solar_term": term,
            "ingredient": ingredient,
            "advice": advice,
            "lifestyle": lifestyle,
            "duration_sec": 60,
        }

    def execute(self, parameters: dict, context: Any) -> dict:
        return {
            "action": "show_content",
            "type": "food",
            "ingredient": parameters.get("ingredient"),
            "advice": parameters.get("advice"),
            "lifestyle": parameters.get("lifestyle"),
        }
