"""Uniform API envelope."""
from __future__ import annotations

from typing import Any


def ok(data: Any) -> dict:
    return {"success": True, "data": data, "error": None}


def err(code: str, message: str, details: Any = None) -> dict:
    error: dict = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"success": False, "data": None, "error": error}
