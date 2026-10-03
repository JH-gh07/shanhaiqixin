"""Read-only access to the locally built knowledge index."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from opencc import OpenCC


_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[\u3400-\u9fff]+")
_HAN = re.compile(r"^[\u3400-\u9fff]+$")
_T2S = OpenCC("t2s")


def search_tokens(value: str) -> list[str]:
    """Tokenize Latin words and Han bigrams for precise Chinese retrieval."""
    canonical = _T2S.convert(value)
    tokens: list[str] = []
    for token in _TOKEN_RE.findall(canonical):
        if _HAN.fullmatch(token) and len(token) > 1:
            tokens.extend(token[index : index + 2] for index in range(len(token) - 1))
        else:
            tokens.append(token.casefold())
    return tokens


def searchable_text(value: str) -> str:
    return " ".join(search_tokens(value))


class KnowledgeStore:
    """Small read-only search surface for the local corpus."""

    def __init__(self, database: str | Path) -> None:
        self.database = Path(database)

    def search(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        tokens = search_tokens(query)
        if not tokens:
            return []
        if not self.database.is_file():
            raise FileNotFoundError(f"knowledge index not found: {self.database}")

        safe_limit = max(1, min(int(limit), 50))
        expression = " AND ".join(f'"{token.replace(chr(34), chr(34) * 2)}"' for token in tokens)
        uri = f"file:{self.database.resolve()}?mode=ro"
        with sqlite3.connect(uri, uri=True) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT c.chunk_id, c.chunk_kind, c.parent_id, c.raw_ids,
                       c.source_id, c.work_id, c.title, c.chapter,
                       c.source_type, c.evidence_role, c.languages, c.anchor_kind,
                       c.anchor_value, c.locator, c.text_quality, c.ocr_confidence,
                       c.review_required, c.modules, c.knowledge_type,
                       c.tradition_or_modern, c.source_level, c.text, c.safety_tags,
                       bm25(chunks_fts) AS rank
                FROM chunks_fts
                JOIN chunks AS c ON c.id = chunks_fts.rowid
                WHERE chunks_fts MATCH ? AND c.search_eligible = 1
                ORDER BY rank, c.source_id, c.chunk_id
                LIMIT ?
                """,
                (expression, safe_limit),
            ).fetchall()

        return [
            {
                "chunk_id": row["chunk_id"],
                "chunk_kind": row["chunk_kind"],
                "parent_id": row["parent_id"],
                "raw_ids": json.loads(row["raw_ids"]),
                "source_id": row["source_id"],
                "work_id": row["work_id"],
                "title": row["title"],
                "chapter": row["chapter"],
                "source_type": row["source_type"],
                "evidence_role": row["evidence_role"],
                "languages": json.loads(row["languages"]),
                "anchor": {"kind": row["anchor_kind"], "value": row["anchor_value"]},
                "locator": row["locator"],
                "text_quality": row["text_quality"],
                "ocr_confidence": row["ocr_confidence"],
                "review_required": bool(row["review_required"]),
                "modules": json.loads(row["modules"]),
                "knowledge_type": row["knowledge_type"],
                "tradition_or_modern": row["tradition_or_modern"],
                "source_level": row["source_level"],
                "text": row["text"],
                "safety_tags": json.loads(row["safety_tags"]),
                "rank": row["rank"],
            }
            for row in rows
        ]

    def parents(self, parent_ids: set[str]) -> dict[str, dict[str, Any]]:
        if not parent_ids:
            return {}
        uri = f"file:{self.database.resolve()}?mode=ro"
        placeholders = ",".join("?" for _ in parent_ids)
        with sqlite3.connect(uri, uri=True) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                f"""
                SELECT parent_id, source_id, title, chapter, raw_ids, locators,
                       structure_method, text_quality, ocr_confidence,
                       review_required, text
                FROM parents
                WHERE parent_id IN ({placeholders})
                """,
                tuple(sorted(parent_ids)),
            ).fetchall()
        return {
            row["parent_id"]: {
                "parent_id": row["parent_id"],
                "source_id": row["source_id"],
                "title": row["title"],
                "chapter": row["chapter"],
                "raw_ids": json.loads(row["raw_ids"]),
                "locators": json.loads(row["locators"]),
                "structure_method": row["structure_method"],
                "text_quality": row["text_quality"],
                "ocr_confidence": row["ocr_confidence"],
                "review_required": bool(row["review_required"]),
                "text": row["text"],
            }
            for row in rows
        }
