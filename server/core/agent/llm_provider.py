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

from .prompts.system import SYSTEM_PROMPT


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
            "max_tokens": 2000,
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
