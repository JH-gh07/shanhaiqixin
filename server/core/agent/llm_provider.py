"""LLM providers for the Agent Orchestrator.

DeepSeek and OpenAI both speak the OpenAI chat-completions dialect, so a single
compatible provider covers both. The provider only decides *which* skills, order
and duration; concrete parameters come from each Skill's plan().
"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import Any

import httpx

SYSTEM_PROMPT = """你是 OPC 身心疗愈系统的编排 Agent。根据 Context、匹配的 Protocol 约束与可用 Skill 列表，生成一个调摄方案（Plan）。

规则：
1. 只能使用 available_skills 里的 skill_id，禁止编造不存在的 Skill。
2. 遵守 protocol_result 的 avoid：avoid 里出现的分类或标签对应的 Skill 不得使用。
3. 所有时长用整数秒（duration_sec）；volume_pct / intensity_pct 为 0-100 整数。
4. 各步骤 duration_sec 之和不得超过 context.scene.duration_sec。
5. 只输出一个 JSON 对象，结构为：
{"title": "...", "summary": "...", "steps": [{"skill_id": "...", "order": 1, "duration_sec": 300, "parameters": {}, "reason_codes": ["goal_relax"]}]}
不要输出任何 JSON 以外的文字。"""


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


class LLMProvider(ABC):
    @abstractmethod
    async def generate_plan(self, context: Any, protocol_result: Any, skills_desc: list[dict]) -> dict:
        ...


class OpenAICompatibleProvider(LLMProvider):
    def __init__(self, api_key: str, base_url: str, model: str, timeout: float = 30.0):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def generate_plan(self, context: Any, protocol_result: Any, skills_desc: list[dict]) -> dict:
        user_prompt = json.dumps(
            {
                "context": context.model_dump(),
                "protocol_result": protocol_result.model_dump(),
                "available_skills": skills_desc,
            },
            ensure_ascii=False,
            indent=2,
        )
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.3,
        }
        url = f"{self.base_url}/chat/completions"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            resp.raise_for_status()
            data = resp.json()
        content = data["choices"][0]["message"]["content"]
        return _extract_json(content)
