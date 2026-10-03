"""SimWorld: the virtual world the Demo console controls.

The console changes the WORLD (scene, time, state trend, devices, environment)
and the system re-perceives, re-assesses and re-plans on its own. We never let
the console set fatigue/arousal directly — only the trend that feeds the
Observation layer.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ..context import temporal
from .state_engine import assess, summarize

SCENES: dict[str, dict] = {
    "home_bedroom": {
        "name": "居家卧室", "scene_type": "home", "location": "卧室",
        "devices": {"watch": True, "phone": True, "speaker": True, "light": True, "diffuser": True, "ac": True, "humidifier": False, "curtain": False},
        "environment": {"temperature": 25.1, "humidity": 49, "brightness": 315},
    },
    "office": {
        "name": "办公室", "scene_type": "office", "location": "工位",
        "devices": {"watch": True, "phone": True, "speaker": True, "light": True, "diffuser": False, "ac": True, "humidifier": False, "curtain": False},
        "environment": {"temperature": 23.5, "humidity": 42, "brightness": 520},
    },
    "hotel": {
        "name": "康养酒店", "scene_type": "hotel", "location": "客房",
        "devices": {"watch": True, "phone": True, "speaker": True, "light": True, "diffuser": True, "ac": True, "humidifier": True, "curtain": True},
        "environment": {"temperature": 22.0, "humidity": 55, "brightness": 210},
    },
}

STATE_MODES: dict[str, dict] = {
    "natural": {"name": "自然变化", "hr": 72, "hrv": 42, "pulse_amplitude": 0.58, "sleep": 7.2, "steps": 8000, "activity": "moderate"},
    "sleep_deprived": {"name": "睡眠不足", "hr": 76, "hrv": 34, "pulse_amplitude": 0.48, "sleep": 5.8, "steps": 6000, "activity": "low"},
    "sedentary": {"name": "久坐疲劳", "hr": 74, "hrv": 38, "pulse_amplitude": 0.43, "sleep": 7.0, "steps": 4200, "activity": "low"},
    "stressed": {"name": "工作紧张", "hr": 82, "hrv": 31, "pulse_amplitude": 0.72, "sleep": 6.5, "steps": 5200, "activity": "moderate"},
    "post_exercise": {"name": "运动后恢复", "hr": 88, "hrv": 29, "pulse_amplitude": 0.85, "sleep": 7.5, "steps": 14000, "activity": "high"},
}

DEVICE_NAMES = {
    "watch": "手表", "phone": "手机", "speaker": "智能音箱", "light": "智能灯",
    "diffuser": "香薰机", "ac": "空调", "humidifier": "加湿器", "curtain": "智能窗帘",
}

_HOURLY_STEPS = {"low": 300, "moderate": 500, "high": 900}


def _now_hm() -> str:
    return datetime.now().strftime("%H:%M:%S")


class SimWorld:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> dict:
        self.virtual_time = datetime.now()
        self.scene_key = "home_bedroom"
        self.state_mode = "natural"
        self.time_scale = 1
        scene = SCENES[self.scene_key]
        self.devices = dict(scene["devices"])
        self.environment = dict(scene["environment"])
        self.observation = self._make_observation()
        self.last_observation = _now_hm()
        self.last_state_update = _now_hm()
        self.trigger = "IGNORE"
        self.last_replan = "—"
        return self.snapshot()

    # ------------------------------------------------------------------ #
    def _make_observation(self) -> dict[str, Any]:
        base = STATE_MODES[self.state_mode]
        hour = self.virtual_time.hour
        steps = base["steps"] + hour * _HOURLY_STEPS[base["activity"]]
        hr = base["hr"] - (3 if hour >= 22 or hour < 6 else 0)
        hrv = base["hrv"] + (2 if hour >= 22 else 0)
        return {
            "heart_rate": hr,
            "pulse_rate": hr,
            "pulse_amplitude": base["pulse_amplitude"],
            "hrv": hrv,
            "sleep_hours": base["sleep"],
            "steps": steps,
            "activity": base["activity"],
        }

    def assess(self) -> dict:
        state = assess(self.observation)
        period = temporal.period_for(self.virtual_time.hour)
        summary, detail = summarize(state, period)
        return {"state": state, "summary": summary, "detail": detail}

    # ------------------------------------------------------------------ #
    def set_scene(self, key: str) -> dict:
        if key not in SCENES:
            key = "home_bedroom"
        self.scene_key = key
        self.devices = dict(SCENES[key]["devices"])
        self.environment = dict(SCENES[key]["environment"])
        self.last_observation = _now_hm()
        return self.snapshot()

    def set_state_mode(self, mode: str) -> dict:
        if mode not in STATE_MODES:
            mode = "natural"
        self.state_mode = mode
        self.observation = self._make_observation()
        self.last_observation = _now_hm()
        self.last_state_update = _now_hm()
        self.trigger = "REPLAN"
        self.last_replan = _now_hm()
        return self.snapshot()

    def set_time_scale(self, scale: int) -> dict:
        self.time_scale = scale if scale in (1, 10, 60) else 1
        return self.snapshot()

    def advance_time(self, hours: float) -> dict:
        old_period = temporal.period_for(self.virtual_time.hour)
        old_shichen = temporal.shichen_for(self.virtual_time.hour)[0]
        self.virtual_time += timedelta(hours=hours)
        self.observation = self._make_observation()
        self.last_observation = _now_hm()
        self.last_state_update = _now_hm()
        new_period = temporal.period_for(self.virtual_time.hour)
        new_shichen = temporal.shichen_for(self.virtual_time.hour)[0]
        self.trigger = "REPLAN" if (old_period != new_period or old_shichen != new_shichen) else "IGNORE"
        if self.trigger == "REPLAN":
            self.last_replan = _now_hm()
        return self.snapshot()

    def set_time(self, dt: datetime) -> dict:
        self.virtual_time = dt
        self.observation = self._make_observation()
        self.last_observation = _now_hm()
        self.last_state_update = _now_hm()
        self.trigger = "REPLAN"
        self.last_replan = _now_hm()
        return self.snapshot()

    def toggle_device(self, name: str, on: bool) -> dict:
        if name in self.devices:
            self.devices[name] = on
        self.last_observation = _now_hm()
        return self.snapshot()

    def set_environment(self, **kwargs) -> dict:
        for k, v in kwargs.items():
            if k in self.environment and v is not None:
                self.environment[k] = v
        return self.snapshot()

    def trigger_event(self, event: str) -> dict:
        """Simulated events affect the world and force a re-evaluation."""
        if event == "diffuser_offline":
            self.devices["diffuser"] = False
        elif event == "watch_disconnect":
            self.devices["watch"] = False
        elif event == "recover_devices":
            self.devices = dict(SCENES[self.scene_key]["devices"])
        # goal change / feedback / state change -> just force re-evaluate
        self.last_observation = _now_hm()
        self.last_state_update = _now_hm()
        self.trigger = "REPLAN"
        self.last_replan = _now_hm()
        return self.snapshot()

    def reevaluate(self) -> dict:
        # 重新感知：模拟新一批观察数据（微小扰动），再触发重新评估
        import random

        obs = self._make_observation()
        obs["heart_rate"] = max(50, obs["heart_rate"] + random.randint(-3, 3))
        obs["pulse_rate"] = obs["heart_rate"]
        obs["pulse_amplitude"] = round(
            max(0.2, min(1.0, obs["pulse_amplitude"] + random.uniform(-0.04, 0.04))), 2
        )
        obs["hrv"] = max(20, obs["hrv"] + random.randint(-3, 3))
        obs["steps"] = max(0, obs["steps"] + random.randint(0, 400))
        self.observation = obs
        self.last_observation = _now_hm()
        self.last_state_update = _now_hm()
        self.trigger = "REPLAN"
        self.last_replan = _now_hm()
        return self.snapshot()

    # ------------------------------------------------------------------ #
    def snapshot(self) -> dict:
        solar_term, _season = temporal.solar_term_for(self.virtual_time.month, self.virtual_time.day)
        shichen_id, shichen_name = temporal.shichen_for(self.virtual_time.hour)
        return {
            "virtual_time": self.virtual_time.strftime("%Y-%m-%d %H:%M"),
            "date_cn": f"{self.virtual_time.month}月{self.virtual_time.day}日",
            "period": temporal.period_for(self.virtual_time.hour),
            "solar_term": solar_term,
            "shichen": shichen_name,
            "scene_key": self.scene_key,
            "scene_name": SCENES[self.scene_key]["name"],
            "location": SCENES[self.scene_key]["location"],
            "state_mode": self.state_mode,
            "state_mode_name": STATE_MODES[self.state_mode]["name"],
            "state_modes": {
                key: {
                    "name": value["name"],
                    "pulse_rate": value["hr"],
                    "pulse_amplitude": value["pulse_amplitude"],
                }
                for key, value in STATE_MODES.items()
            },
            "time_scale": self.time_scale,
            "devices": self.devices,
            "device_names": DEVICE_NAMES,
            "environment": self.environment,
            "observation": self.observation,
            "assessment": self.assess(),
            "last_observation": self.last_observation,
            "last_state_update": self.last_state_update,
            "trigger": self.trigger,
            "last_replan": self.last_replan,
        }
