"""Deterministic-enough unique ID generation for OPC entities."""
from __future__ import annotations

import secrets
import time

_COUNTER = 0


def gen_id(prefix: str) -> str:
    global _COUNTER
    _COUNTER += 1
    return f"{prefix}_{int(time.time() * 1000)}_{secrets.token_hex(3)}"
