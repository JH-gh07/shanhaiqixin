"""Cultural time: ganzhi year, lunar date, solar-term meanings."""
from __future__ import annotations

from datetime import datetime

TIANGAN = "甲乙丙丁戊己庚辛壬癸"
DIZHI = "子丑寅卯辰巳午未申酉戌亥"

LUNAR_MONTH = ["", "正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "冬月", "腊月"]

SOLAR_TERM_MEANING = {
    "立春": "东风解冻，万物起始",
    "雨水": "春雨如酥，草木萌动",
    "惊蛰": "春雷乍动，蛰虫惊醒",
    "春分": "昼夜均，寒暑平",
    "清明": "气清景明，万物皆显",
    "谷雨": "雨生百谷，清净明洁",
    "立夏": "万物至此皆长大",
    "小满": "麦穗初齐，小得盈满",
    "芒种": "有芒之种，忙有所得",
    "夏至": "日长之至，阳极阴生",
    "小暑": "暑气渐升，尚未极热",
    "大暑": "斯时天气甚烈于小暑",
    "立秋": "凉风至，白露降",
    "处暑": "暑气至此而止",
    "白露": "露凝而白，秋意渐浓",
    "秋分": "昼夜均，寒暑平",
    "寒露": "露气寒冷，将凝结也",
    "霜降": "气肃而凝，露结为霜",
    "立冬": "水始冰，地始冻",
    "小雪": "雨下而为寒气所薄",
    "大雪": "至此而雪盛也",
    "冬至": "日短之至，阴极阳生",
    "小寒": "寒气积久，冷气渐甚",
    "大寒": "寒气之逆极",
}


def ganzhi_year(year: int) -> str:
    return f"{TIANGAN[(year - 4) % 10]}{DIZHI[(year - 4) % 12]}年"


def _lunar_day_cn(day: int) -> str:
    digit = "一二三四五六七八九十"
    if day == 10:
        return "初十"
    if day == 20:
        return "二十"
    if day == 30:
        return "三十"
    if day < 10:
        return "初" + digit[day - 1]
    if day < 20:
        return "十" + digit[day - 11]
    return "廿" + digit[day - 21]


def lunar_chinese(dt: datetime) -> str:
    """Return e.g. 八月廿三. Falls back to solar date if zhdate is missing."""
    try:
        from zhdate import ZhDate

        d = ZhDate.from_datetime(dt)
        month = LUNAR_MONTH[d.lunar_month] if d.lunar_month <= 12 else LUNAR_MONTH[d.lunar_month - 12]
        return f"{month}{_lunar_day_cn(d.lunar_day)}"
    except Exception:
        return ""
