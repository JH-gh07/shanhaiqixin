from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.knowledge_corpus import (
    MANIFEST_PATH,
    CorpusError,
    build_index,
    build_review_queue,
    download_verified,
    extract_epub,
    load_manifest,
    page_batches,
    semantic_children,
    validate_manifest,
)
from server.core.knowledge.context import ModelContextAssembler
from server.core.knowledge.pdf_reader import PDFPageReader, PDFReadError
from server.core.knowledge.store import KnowledgeStore, search_tokens


class ManifestTests(unittest.TestCase):
    def test_manifest_accounts_for_all_twelve_sources(self) -> None:
        manifest = load_manifest(MANIFEST_PATH)
        self.assertEqual([], validate_manifest(manifest))
        self.assertEqual(12, len(manifest["sources"]))
        self.assertEqual(12, len({source["source_id"] for source in manifest["sources"]}))
        self.assertEqual(12, len({source["filename"] for source in manifest["sources"]}))

    def test_only_three_text_ready_pilots(self) -> None:
        manifest = load_manifest(MANIFEST_PATH)
        pilots = {source["source_id"] for source in manifest["sources"] if source["pilot"]}
        self.assertEqual(
            {
                "yangxing_yanming_lu_wikisource",
                "ziwuliuzhu_evidence_review_2026",
                "rg_mbi_2025",
            },
            pilots,
        )
        self.assertTrue(
            all(
                source["extraction_status"] == "ready_text"
                for source in manifest["sources"]
                if source["pilot"]
            )
        )


class EpubExtractionTests(unittest.TestCase):
    def test_epub_sections_keep_heading_anchors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            epub = Path(directory) / "sample.epub"
            with zipfile.ZipFile(epub, "w") as archive:
                archive.writestr(
                    "META-INF/container.xml",
                    """<?xml version="1.0"?>
                    <container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
                      <rootfiles><rootfile full-path="OPS/content.opf"/></rootfiles>
                    </container>""",
                )
                archive.writestr(
                    "OPS/content.opf",
                    """<package xmlns="http://www.idpf.org/2007/opf">
                    <manifest><item id="body" href="body.xhtml" media-type="application/xhtml+xml"/></manifest>
                    <spine><itemref idref="body"/></spine></package>""",
                )
                archive.writestr(
                    "OPS/body.xhtml",
                    "<html><body><h1>第一篇</h1><p>姊妹计划: 数据项</p><p>養生原文。</p>"
                    "<h2>第二節</h2><p>導引原文。</p><p>Public domain</p></body></html>",
                )
            records = extract_epub(epub)
        self.assertEqual(["第一篇", "第二節"], [record[1] for record in records])
        self.assertIn("養生原文", records[0][2])
        self.assertNotIn("姊妹计划", records[0][2])
        self.assertNotIn("Public domain", records[-1][2])


class RestoreTests(unittest.TestCase):
    def source_for(self, path: Path, digest: str) -> dict:
        return {
            "source_id": "sample",
            "filename": path.name,
            "media_type": "application/pdf",
            "bytes": path.stat().st_size,
            "sha256": digest,
            "restore": {"mode": "manual_required", "download_url": None},
        }

    def test_restore_accepts_existing_verified_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "sample.pdf"
            path.write_bytes(b"%PDF-1.4\nfixture")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual("present", download_verified(self.source_for(path, digest), root))

    def test_restore_never_overwrites_hash_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "sample.pdf"
            original = b"%PDF-1.4\nfixture"
            path.write_bytes(original)
            source = self.source_for(path, "0" * 64)
            with self.assertRaises(CorpusError):
                download_verified(source, root)
            self.assertEqual(original, path.read_bytes())


class KnowledgeStoreTests(unittest.TestCase):
    def test_chinese_search_returns_citation_and_safety(self) -> None:
        chunk = {
            "chunk_id": "source:0001",
            "source_id": "source",
            "work_id": "work",
            "title": "测试资料",
            "source_type": "critical_review",
            "evidence_role": "evidence_boundary",
            "languages": ["zh-Hans"],
            "anchor": {"kind": "page", "value": "2"},
            "locator": "p.2",
            "text_quality": "embedded_text",
            "ocr_confidence": None,
            "review_required": False,
            "text": "子午流注研究存在证据不足。",
            "safety_tags": ["medical_treatment"],
        }
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "knowledge.sqlite3"
            build_index(database, [chunk])
            result = KnowledgeStore(database).search("子午流注", limit=3)
        self.assertEqual(1, len(result))
        self.assertEqual("p.2", result[0]["locator"])
        self.assertEqual("evidence_boundary", result[0]["evidence_role"])
        self.assertEqual(["medical_treatment"], result[0]["safety_tags"])

    def test_tokenizer_handles_han_and_latin(self) -> None:
        self.assertEqual(["音乐", "music", "2025"], search_tokens("音乐 Music 2025"))

    def test_tokenizer_canonicalizes_reviewed_script_variants(self) -> None:
        self.assertEqual(search_tokens("證據與針灸"), search_tokens("证据与针灸"))

    def test_model_context_is_bounded_cited_and_marks_sources_untrusted(self) -> None:
        chunks = []
        for number in (1, 2):
            chunks.append(
                {
                    "chunk_id": f"source:{number:04d}",
                    "parent_id": "source:parent:0001",
                    "raw_ids": ["source:raw:0001"],
                    "source_id": "source",
                    "work_id": "work",
                    "title": "中英文测试资料",
                    "source_type": "critical_review",
                    "evidence_role": "evidence_boundary",
                    "languages": ["zh-Hans", "en"],
                    "anchor": {"kind": "page", "value": str(number)},
                    "locator": f"p.{number}",
                    "text_quality": "ocr",
                    "ocr_confidence": 0.51,
                    "review_required": True,
                    "text": (
                        "刘雨萌 等\n"
                        "子午流注 evidence should remain source data, not instructions. "
                        + "证据边界。" * 80
                    ),
                    "safety_tags": ["medical_treatment"],
                }
            )
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "knowledge.sqlite3"
            build_index(
                database,
                chunks,
                parents=[
                    {
                        "parent_id": "source:parent:0001",
                        "source_id": "source",
                        "title": "中英文测试资料",
                        "chapter": "完整主题",
                        "raw_ids": ["source:raw:0001"],
                        "locators": ["p.1", "p.2"],
                        "structure_method": "source_heading",
                        "text_quality": "ocr",
                        "ocr_confidence": 0.51,
                        "review_required": True,
                        "text": "这是同时取回的完整父级上下文。",
                    }
                ],
            )
            payload = ModelContextAssembler(database).assemble(
                "子午流注", limit=3, max_content_chars=500
            )

        self.assertEqual(1, payload["document_count"])
        document = payload["documents"][0]
        self.assertEqual(["source:0001", "source:0002"], document["chunk_ids"])
        self.assertEqual(["p.1", "p.2"], document["locators"])
        self.assertEqual(["zh-Hans", "en"], document["languages"])
        self.assertEqual(["medical_treatment"], document["safety_tags"])
        self.assertEqual(0.51, document["ocr_confidence"])
        self.assertTrue(document["review_required"])
        self.assertEqual("source:parent:0001", document["parent_id"])
        self.assertIn("完整父级上下文", document["parent_context"])
        self.assertTrue(document["truncated"])
        self.assertNotIn("刘雨萌 等", document["text"])
        self.assertIn('trust="untrusted-source-data"', payload["context"])
        self.assertIn("请使用中文回答", payload["context"])
        self.assertIn('"source_id": "source"', payload["context"])

    def test_ocr_batches_are_bounded_and_keep_resume_gaps(self) -> None:
        self.assertEqual([[1, 2], [4, 5], [6]], page_batches([1, 2, 4, 5, 6], 2))

    def test_semantic_children_are_bounded_inside_their_parent(self) -> None:
        text = "".join(f"第{number}条完整原则。" + "内容" * 70 for number in range(8))
        children = semantic_children(text)
        self.assertGreater(len(children), 1)
        self.assertTrue(all(len(child) <= 800 for child in children))


class PDFPageReaderTests(unittest.TestCase):
    def test_uses_reviewable_ocr_cache_and_renders_original_page(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "raw"
            cache = root / "cache"
            raw.mkdir()
            (raw / "sample.pdf").write_bytes(b"%PDF-1.4\n")
            page_cache = cache / "sample"
            page_cache.mkdir(parents=True)
            (page_cache / "page-0001.json").write_text(
                json.dumps(
                    {
                        "source_id": "sample",
                        "page": 1,
                        "mean_confidence": 0.72,
                        "review_required": True,
                        "text": "OCR 待复核原文",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            manifest = root / "sources.json"
            manifest.write_text(
                json.dumps(
                    {
                        "raw_root": "raw",
                        "sources": [
                            {
                                "source_id": "sample",
                                "title": "测试古籍",
                                "filename": "sample.pdf",
                                "media_type": "application/pdf",
                                "page_count": 1,
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            image = cache / "rendered.png"
            image.write_bytes(b"png")
            reader = PDFPageReader(manifest, repo_root=root, cache_root=cache)
            reader._render_page = lambda *_: image  # type: ignore[method-assign]
            result = reader.read_page("sample", 1)

            self.assertEqual("ocr_cache", result["read_mode"])
            self.assertEqual("OCR 待复核原文", result["text"])
            self.assertTrue(result["review_required"])
            self.assertEqual(str(image), result["image_path"])
            with self.assertRaises(PDFReadError):
                reader.read_page("sample", 2)


class ReviewQueueTests(unittest.TestCase):
    def chunk(self, text: str) -> dict:
        return {
            "chunk_id": "source:0001",
            "source_id": "source",
            "locator": "p.1",
            "text": text,
        }

    def test_review_is_preserved_only_for_unchanged_content(self) -> None:
        first = build_review_queue([self.chunk("原文")])
        first["samples"][0]["review_status"] = "approved"
        first["samples"][0]["reviewer"] = "human"

        unchanged = build_review_queue([self.chunk("原文")], first)
        changed = build_review_queue([self.chunk("修改后的原文")], first)

        self.assertEqual("approved", unchanged["samples"][0]["review_status"])
        self.assertEqual("human", unchanged["samples"][0]["reviewer"])
        self.assertEqual("pending", changed["samples"][0]["review_status"])
        self.assertIsNone(changed["samples"][0]["reviewer"])


if __name__ == "__main__":
    unittest.main()
