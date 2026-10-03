"""OPC server configuration.

All settings resolve from environment variables; no secrets are committed.
The Agent chooses an LLM provider only when a key is present, otherwise it
falls back to a deterministic rule planner so the demo runs keyless.
"""
from __future__ import annotations

import os
from pathlib import Path

SERVER_ROOT = Path(__file__).resolve().parent
REPO_ROOT = SERVER_ROOT.parent

DATA_ROOT = SERVER_ROOT / "data"
RESOURCE_ROOT = DATA_ROOT / "resources"
MUSIC_ROOT = RESOURCE_ROOT / "music"
RAW_ROOT = MUSIC_ROOT / "raw"
MUSIC_METADATA_DIR = MUSIC_ROOT / "metadata"
MUSIC_PROFILES_DIR = MUSIC_ROOT / "profiles"
MUSIC_INDEX_DIR = MUSIC_ROOT / "index"

PROTOCOLS_DIR = SERVER_ROOT / "protocols"
CONTRACTS_DIR = REPO_ROOT / "contracts"
CLIENT_DIR = REPO_ROOT / "client"

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("OPC_LLM_MODEL", "deepseek-chat")
LLM_TIMEOUT_SEC = float(os.getenv("OPC_LLM_TIMEOUT_SEC", "90"))

# SiliconFlow（硅基流动）—— 兼容 SICIFLOW_* 与 SILICONFLOW_* 两种拼写
SICIFLOW_API_KEY = os.getenv("SICIFLOW_API_KEY", "") or os.getenv("SILICONFLOW_API_KEY", "")
_siciflow_url = os.getenv("SICIFLOW_API_URL", "") or os.getenv("SILICONFLOW_API_URL", "https://api.siliconflow.cn/v1")
if _siciflow_url.endswith("/chat/completions"):
    _siciflow_url = _siciflow_url[: -len("/chat/completions")]
SICIFLOW_API_URL = _siciflow_url.rstrip("/")
SICIFLOW_MODEL = (
    os.getenv("SICIFLOW_MODEL", "")
    or os.getenv("SILICONFLOW_MODEL", "")
    or os.getenv("OPC_LLM_MODEL", "deepseek-ai/DeepSeek-V3")
)


def resolve_llm_provider() -> str:
    """Return 'siliconflow' | 'deepseek' | 'openai' | 'rule' based on credentials."""
    explicit = os.getenv("OPC_LLM_PROVIDER", "").strip().lower()
    if explicit in {"deepseek", "openai", "siliconflow", "siciflow", "rule"}:
        if explicit == "rule":
            return "rule"
        if explicit in ("siliconflow", "siciflow") and SICIFLOW_API_KEY:
            return "siliconflow"
        if explicit == "deepseek" and DEEPSEEK_API_KEY:
            return "deepseek"
        if explicit == "openai" and OPENAI_API_KEY:
            return "openai"
    if SICIFLOW_API_KEY:
        return "siliconflow"
    if DEEPSEEK_API_KEY:
        return "deepseek"
    if OPENAI_API_KEY:
        return "openai"
    return "rule"
