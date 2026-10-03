#!/usr/bin/env python3
"""Audit, restore, OCR, hierarchically build, and search the local corpus.

The default build remains the text-ready pilot. ``ocr`` creates resumable page
caches and ``build --all`` accepts only OCR children that pass the quality gate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Any, Iterable
from xml.etree import ElementTree


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
MANIFEST_PATH = REPO_ROOT / "server/data/resources/knowledge/metadata/sources.json"
KNOWLEDGE_ROOT = REPO_ROOT / "server/data/resources/knowledge"
RAW_UNITS_PATH = KNOWLEDGE_ROOT / "chunks/raw.jsonl"
PARENTS_PATH = KNOWLEDGE_ROOT / "chunks/parents.jsonl"
CHUNKS_PATH = KNOWLEDGE_ROOT / "chunks/children.jsonl"
KNOWLEDGE_OBJECTS_PATH = KNOWLEDGE_ROOT / "chunks/knowledge_objects.jsonl"
INDEX_PATH = KNOWLEDGE_ROOT / "index/knowledge.sqlite3"
REVIEW_PATH = KNOWLEDGE_ROOT / "review/corpus_review.json"
OCR_ROOT = KNOWLEDGE_ROOT / "text"
PADDLE_PYLIBS = OCR_ROOT / "pylibs"
PADDLE_CACHE = OCR_ROOT / "paddle-models"
OCR_ENGINE = "paddleocr-ppocrv5-mobile-960-v1"
_PADDLE_OCR: Any = None


class CorpusError(RuntimeError):
    pass


def load_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("sources"), list):
        raise CorpusError(f"unsupported or malformed manifest: {path}")
    return data


def raw_root(manifest: dict[str, Any]) -> Path:
    value = Path(manifest["raw_root"])
    if value.is_absolute() or ".." in value.parts:
        raise CorpusError("manifest raw_root must be a repository-relative path")
    return REPO_ROOT / value


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def selected_sources(manifest: dict[str, Any], only: set[str] | None) -> list[dict[str, Any]]:
    sources = manifest["sources"]
    if only is None:
        return sources
    found = {source["source_id"] for source in sources}
    missing = sorted(only - found)
    if missing:
        raise CorpusError(f"unknown source_id: {', '.join(missing)}")
    return [source for source in sources if source["source_id"] in only]


def parse_only(value: str | None) -> set[str] | None:
    if not value:
        return None
    return {item.strip() for item in value.split(",") if item.strip()}


def validate_manifest(manifest: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    source_ids: set[str] = set()
    filenames: set[str] = set()
    for index, source in enumerate(manifest["sources"], start=1):
        prefix = f"sources[{index}]"
        source_id = source.get("source_id")
        filename = source.get("filename")
        if not isinstance(source_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]+", source_id):
            errors.append(f"{prefix}: invalid source_id")
        elif source_id in source_ids:
            errors.append(f"{prefix}: duplicate source_id {source_id}")
        else:
            source_ids.add(source_id)
        if not isinstance(filename, str) or not filename or Path(filename).name != filename:
            errors.append(f"{prefix}: filename must be a basename")
        elif filename in filenames:
            errors.append(f"{prefix}: duplicate filename {filename}")
        else:
            filenames.add(filename)
        if not re.fullmatch(r"[a-f0-9]{64}", str(source.get("sha256", ""))):
            errors.append(f"{prefix}: invalid sha256")
        if source.get("pilot") and source.get("extraction_status") != "ready_text":
            errors.append(f"{prefix}: pilot source must be ready_text")
        restore = source.get("restore", {})
        if restore.get("mode") == "download_verify" and not restore.get("download_url"):
            errors.append(f"{prefix}: download_verify requires download_url")
    return errors


def file_signature_ok(path: Path, media_type: str) -> bool:
    with path.open("rb") as handle:
        signature = handle.read(8)
    if media_type == "application/pdf":
        return signature.startswith(b"%PDF-")
    if media_type == "application/epub+zip":
        return signature.startswith(b"PK") and zipfile.is_zipfile(path)
    return False


def pdf_page_count(path: Path) -> int | None:
    if shutil.which("pdfinfo") is None:
        return None
    result = subprocess.run(
        ["pdfinfo", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if result.returncode != 0:
        return None
    match = re.search(r"^Pages:\s+(\d+)$", result.stdout, re.MULTILINE)
    return int(match.group(1)) if match else None


def audit_source(source: dict[str, Any], root: Path, verify_hash: bool = True) -> list[str]:
    errors: list[str] = []
    path = root / source["filename"]
    if not path.is_file():
        return ["missing"]
    if path.stat().st_size != source["bytes"]:
        errors.append(f"size expected={source['bytes']} actual={path.stat().st_size}")
    if not file_signature_ok(path, source["media_type"]):
        errors.append("file signature does not match media_type")
    if verify_hash:
        actual_hash = sha256_file(path)
        if actual_hash != source["sha256"]:
            errors.append(f"sha256 expected={source['sha256']} actual={actual_hash}")
    if source["media_type"] == "application/pdf" and "page_count" in source:
        actual_pages = pdf_page_count(path)
        if actual_pages is not None and actual_pages != source["page_count"]:
            errors.append(f"pages expected={source['page_count']} actual={actual_pages}")
    return errors


def command_audit(args: argparse.Namespace) -> int:
    manifest = load_manifest()
    manifest_errors = validate_manifest(manifest)
    if manifest_errors:
        for error in manifest_errors:
            print(f"[error] manifest {error}")
        return 1

    root = raw_root(manifest)
    failed = 0
    for source in selected_sources(manifest, parse_only(args.only)):
        errors = audit_source(source, root, verify_hash=not args.quick)
        if errors:
            failed += 1
            print(f"[error] {source['source_id']}: {'; '.join(errors)}")
        else:
            print(
                f"[ok] {source['source_id']} status={source['extraction_status']} "
                f"pilot={str(source['pilot']).lower()}"
            )
    return 1 if failed else 0


def iri_to_uri(value: str) -> str:
    parts = urllib.parse.urlsplit(value)
    return urllib.parse.urlunsplit(
        (
            parts.scheme,
            parts.netloc.encode("idna").decode("ascii"),
            urllib.parse.quote(urllib.parse.unquote(parts.path), safe="/%:@"),
            urllib.parse.quote(urllib.parse.unquote(parts.query), safe="=&%:@/?"),
            "",
        )
    )


def download_verified(source: dict[str, Any], root: Path) -> str:
    destination = root / source["filename"]
    if destination.exists():
        errors = audit_source(source, root)
        if errors:
            raise CorpusError(
                f"refusing to overwrite {destination}; existing file failed audit: {'; '.join(errors)}"
            )
        return "present"
    if source["restore"]["mode"] != "download_verify":
        return "manual_required"

    root.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        iri_to_uri(source["restore"]["download_url"]),
        headers={"User-Agent": "ShanhaiQixinKnowledgeCorpus/1.0"},
    )
    with tempfile.NamedTemporaryFile(prefix="knowledge-", suffix=".download", dir=root, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                shutil.copyfileobj(response, tmp)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    try:
        if temporary.stat().st_size != source["bytes"]:
            raise CorpusError(
                f"download size mismatch for {source['source_id']}: "
                f"expected {source['bytes']}, got {temporary.stat().st_size}"
            )
        actual_hash = sha256_file(temporary)
        if actual_hash != source["sha256"]:
            raise CorpusError(
                f"download hash mismatch for {source['source_id']}: "
                f"expected {source['sha256']}, got {actual_hash}"
            )
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return "restored"


def command_restore(args: argparse.Namespace) -> int:
    manifest = load_manifest()
    root = raw_root(manifest)
    failed = 0
    for source in selected_sources(manifest, parse_only(args.only)):
        try:
            status = download_verified(source, root)
            print(f"[{status}] {source['source_id']}")
        except (CorpusError, OSError) as exc:
            failed += 1
            print(f"[error] {source['source_id']}: {exc}", file=sys.stderr)
    return 1 if failed else 0


def normalize_text(value: str) -> str:
    value = value.replace("\u00ad", "").replace("\x00", "")
    value = re.sub(r"[\x01-\x08\x0b\x0e-\x1f\x7f]", "", value)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in value.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def split_text(value: str, max_chars: int = 2200) -> list[str]:
    text = normalize_text(value)
    if not text:
        return []
    pieces: list[str] = []
    while len(text) > max_chars:
        cut = max(text.rfind("\n", 0, max_chars), text.rfind("。", 0, max_chars), text.rfind(". ", 0, max_chars))
        if cut < max_chars // 2:
            cut = max_chars
        else:
            cut += 1
        pieces.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        pieces.append(text)
    return pieces


def extract_pdf(path: Path) -> list[tuple[str, str, str]]:
    if shutil.which("pdftotext") is None:
        raise CorpusError("pdftotext is required to extract pilot PDFs")
    result = subprocess.run(
        ["pdftotext", "-layout", str(path), "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise CorpusError(f"pdftotext failed for {path.name}: {result.stderr.strip()}")
    extracted: list[tuple[str, str, str]] = []
    for page_number, page in enumerate(result.stdout.split("\f"), start=1):
        text = normalize_text(page)
        if text:
            extracted.append(("page", str(page_number), text))
    if sum(len(text) for _, _, text in extracted) < 200:
        raise CorpusError(f"too little embedded text in {path.name}; OCR is required")
    return extracted


def paddle_ocr() -> Any:
    global _PADDLE_OCR
    if _PADDLE_OCR is not None:
        return _PADDLE_OCR
    if PADDLE_PYLIBS.is_dir():
        sys.path.insert(0, str(PADDLE_PYLIBS))
    os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(PADDLE_CACHE))
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    try:
        from paddleocr import PaddleOCR
        import paddle  # noqa: F401
    except ImportError as exc:
        raise CorpusError(
            "PaddleOCR runtime is missing; install paddleocr==3.7.0 and "
            f"paddlepaddle==3.0.0 under {PADDLE_PYLIBS}"
        ) from exc
    _PADDLE_OCR = PaddleOCR(
        text_detection_model_name="PP-OCRv5_mobile_det",
        text_recognition_model_name="PP-OCRv5_mobile_rec",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        text_det_limit_side_len=960,
    )
    return _PADDLE_OCR


def paddle_recognize(images: list[Path]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for result in paddle_ocr().predict(
        [str(image) for image in images], text_rec_score_thresh=0.45
    ):
        payload = result.json
        if isinstance(payload, str):
            payload = json.loads(payload)
        data = payload.get("res", payload)
        texts = list(data.get("rec_texts", []))
        scores = [float(value) for value in data.get("rec_scores", [])]
        boxes = data.get("rec_boxes", [])
        if hasattr(boxes, "tolist"):
            boxes = boxes.tolist()
        items = [
            (text, score, box)
            for text, score, box in zip(texts, scores, boxes)
            if normalize_text(str(text))
        ]
        vertical = bool(items) and sum(
            (box[3] - box[1]) > (box[2] - box[0]) * 1.5 for _, _, box in items
        ) > len(items) / 2
        if vertical:
            items.sort(key=lambda item: (-item[2][0], item[2][1]))
        else:
            items.sort(key=lambda item: (item[2][1], item[2][0]))
        confidence = sum(item[1] for item in items) / len(items) if items else 0.0
        results.append(
            {
                "text": "\n".join(normalize_text(str(item[0])) for item in items),
                "mean_confidence": confidence,
                "line_count": len(items),
                "vertical_layout": vertical,
            }
        )
    return results


def ocr_cache_path(source_id: str, page: int) -> Path:
    return OCR_ROOT / source_id / f"page-{page:04d}.json"


def load_ocr_cache(source: dict[str, Any], page: int, dpi: int) -> dict[str, Any] | None:
    path = ocr_cache_path(source["source_id"], page)
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    if (
        record.get("source_sha256") != source["sha256"]
        or record.get("engine") != OCR_ENGINE
        or record.get("dpi") != dpi
        or record.get("page") != page
    ):
        return None
    return record


def write_ocr_cache(source: dict[str, Any], page: int, dpi: int, result: dict[str, Any]) -> dict[str, Any]:
    text = normalize_text(str(result.get("text", "")))
    confidence = float(result.get("mean_confidence", 0.0))
    record = {
        "schema_version": 1,
        "source_id": source["source_id"],
        "source_sha256": source["sha256"],
        "engine": OCR_ENGINE,
        "dpi": dpi,
        "page": page,
        "languages": source["language"],
        "mean_confidence": round(confidence, 6),
        "line_count": int(result.get("line_count", 0)),
        "vertical_layout": bool(result.get("vertical_layout", False)),
        "review_required": confidence < 0.85 or len(text) < 40,
        "text": text,
    }
    path = ocr_cache_path(source["source_id"], page)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return record


def page_batches(pages: list[int], batch_size: int) -> list[list[int]]:
    batches: list[list[int]] = []
    current: list[int] = []
    for page in pages:
        if current and (page != current[-1] + 1 or len(current) >= batch_size):
            batches.append(current)
            current = []
        current.append(page)
    if current:
        batches.append(current)
    return batches


def extract_pdf_ocr(
    source: dict[str, Any],
    path: Path,
    *,
    dpi: int = 180,
    batch_size: int = 8,
    pages: list[int] | None = None,
) -> list[dict[str, Any]]:
    if shutil.which("pdftoppm") is None:
        raise CorpusError("pdftoppm is required for OCR")
    page_count = int(source.get("page_count", 0))
    if page_count < 1:
        raise CorpusError(f"missing page_count for OCR source {source['source_id']}")

    selected_pages = pages or list(range(1, page_count + 1))
    if not selected_pages or min(selected_pages) < 1 or max(selected_pages) > page_count:
        raise CorpusError(f"invalid OCR page range for {source['source_id']}")
    cached = {
        page: record
        for page in selected_pages
        if (record := load_ocr_cache(source, page, dpi)) is not None
    }
    missing = [page for page in selected_pages if page not in cached]
    if missing:
        for batch in page_batches(missing, max(1, min(batch_size, 32))):
            with tempfile.TemporaryDirectory(prefix="shanhai-ocr-") as directory:
                prefix = Path(directory) / "page"
                render = subprocess.run(
                    [
                        "pdftoppm", "-f", str(batch[0]), "-l", str(batch[-1]),
                        "-r", str(dpi), "-jpeg", "-jpegopt", "quality=85",
                        str(path), str(prefix),
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                if render.returncode != 0:
                    raise CorpusError(
                        f"page render failed for {source['source_id']} p.{batch[0]}-{batch[-1]}: "
                        f"{render.stderr.strip()}"
                    )
                images = sorted(Path(directory).glob("page-*.jpg"))
                if len(images) != len(batch):
                    raise CorpusError(
                        f"rendered {len(images)} images for {len(batch)} pages in {source['source_id']}"
                    )
                outputs = paddle_recognize(images)
                if len(outputs) != len(batch):
                    raise CorpusError(
                        f"PaddleOCR returned incomplete results for {source['source_id']} "
                        f"p.{batch[0]}-{batch[-1]}"
                    )
                for page, output in zip(batch, outputs):
                    cached[page] = write_ocr_cache(source, page, dpi, output)
            print(f"[ocr] {source['source_id']} pages={batch[0]}-{batch[-1]}/{page_count}", flush=True)
    else:
        print(f"[ocr-cache] {source['source_id']} pages={page_count}")
    return [cached[page] for page in selected_pages]


class BlockHTMLParser(HTMLParser):
    BLOCKS = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.current_tag: str | None = None
        self.buffer: list[str] = []
        self.blocks: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.BLOCKS:
            self._flush()
            self.current_tag = tag

    def handle_endtag(self, tag: str) -> None:
        if self.current_tag == tag:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self.current_tag:
            self.buffer.append(data)

    def _flush(self) -> None:
        if self.current_tag:
            text = normalize_text("".join(self.buffer))
            if text:
                self.blocks.append((self.current_tag, text))
        self.current_tag = None
        self.buffer = []


EPUB_BOILERPLATE_PREFIXES = (
    "姊妹计划:",
    "姊妹計劃:",
    "此作品在全世界都属于公有领域",
    "此作品在全世界都屬於公有領域",
    "Public domain",
    "華陽陶隱居集",
)


def epub_content_paths(archive: zipfile.ZipFile) -> list[str]:
    container = ElementTree.fromstring(archive.read("META-INF/container.xml"))
    rootfile = container.find(".//{*}rootfile")
    if rootfile is None or not rootfile.attrib.get("full-path"):
        raise CorpusError("EPUB has no rootfile")
    opf_path = PurePosixPath(rootfile.attrib["full-path"])
    package = ElementTree.fromstring(archive.read(str(opf_path)))
    manifest_items = {
        item.attrib["id"]: item.attrib["href"]
        for item in package.findall(".//{*}manifest/{*}item")
        if item.attrib.get("media-type") == "application/xhtml+xml"
    }
    paths: list[str] = []
    for itemref in package.findall(".//{*}spine/{*}itemref"):
        href = manifest_items.get(itemref.attrib.get("idref", ""))
        if href and PurePosixPath(href).name not in {"title.xhtml", "about.xhtml", "nav.xhtml"}:
            paths.append(str(opf_path.parent / href))
    return paths


def extract_epub(path: Path) -> list[tuple[str, str, str]]:
    extracted: list[tuple[str, str, str]] = []
    with zipfile.ZipFile(path) as archive:
        current_heading = path.stem
        section_blocks: list[str] = []

        def flush_section() -> None:
            nonlocal section_blocks
            body = normalize_text("\n".join(section_blocks))
            if body:
                extracted.append(("section", current_heading, body))
            section_blocks = []

        for content_path in epub_content_paths(archive):
            parser = BlockHTMLParser()
            parser.feed(archive.read(content_path).decode("utf-8", errors="replace"))
            parser._flush()
            for tag, text in parser.blocks:
                if text.startswith(EPUB_BOILERPLATE_PREFIXES):
                    continue
                if tag.startswith("h"):
                    flush_section()
                    current_heading = text
                else:
                    section_blocks.append(text)
        flush_section()
    if not extracted:
        raise CorpusError(f"no readable sections in {path.name}")
    return extracted


def raw_units_for_source(
    source: dict[str, Any], path: Path, *, ocr_dpi: int = 180, ocr_batch_size: int = 8
) -> list[dict[str, Any]]:
    extracted: list[dict[str, Any]] = []
    if source["extraction_status"] == "needs_ocr":
        for page in extract_pdf_ocr(source, path, dpi=ocr_dpi, batch_size=ocr_batch_size):
            extracted.append(
                {
                    "anchor_kind": "page",
                    "anchor_value": str(page["page"]),
                    "text": page["text"],
                    "text_quality": "ocr",
                    "ocr_confidence": page["mean_confidence"],
                    "review_required": page["review_required"],
                }
            )
    elif source["media_type"] == "application/pdf":
        for anchor_kind, anchor_value, text in extract_pdf(path):
            extracted.append(
                {
                    "anchor_kind": anchor_kind,
                    "anchor_value": anchor_value,
                    "text": text,
                    "text_quality": "embedded_text",
                    "ocr_confidence": None,
                    "review_required": False,
                }
            )
    elif source["media_type"] == "application/epub+zip":
        for anchor_kind, anchor_value, text in extract_epub(path):
            extracted.append(
                {
                    "anchor_kind": anchor_kind,
                    "anchor_value": anchor_value,
                    "text": text,
                    "text_quality": "digital_text",
                    "ocr_confidence": None,
                    "review_required": False,
                }
            )
    else:
        raise CorpusError(f"unsupported media type: {source['media_type']}")

    raw_units: list[dict[str, Any]] = []
    for sequence, record in enumerate(extracted, start=1):
        anchor_kind = record["anchor_kind"]
        anchor_value = record["anchor_value"]
        locator = f"p.{anchor_value}" if anchor_kind == "page" else f"§{anchor_value}"
        raw_units.append(
            {
                "raw_id": f"{source['source_id']}:raw:{sequence:04d}",
                "source_id": source["source_id"],
                "work_id": source["work_id"],
                "title": source["title"],
                "source_type": source["source_type"],
                "evidence_role": source["evidence_role"],
                "languages": source["language"],
                "source_sha256": source["sha256"],
                "anchor": {"kind": anchor_kind, "value": anchor_value},
                "locator": locator,
                "text_quality": record["text_quality"],
                "ocr_confidence": record["ocr_confidence"],
                "review_required": record["review_required"],
                "safety_tags": source["safety_tags"],
                "text": record["text"],
            }
        )
    return raw_units


_HEADING = re.compile(
    r"^(?:\d+(?:\.\d+)*[.、\s]|第[一二三四五六七八九十百\d]+[章节篇卷]|"
    r"摘\s*要|关键词|引\s*言|结\s*论|讨\s*论|参考文献|references\b)",
    re.IGNORECASE,
)


def parent_parts(raw_unit: dict[str, Any]) -> list[tuple[str | None, str, str]]:
    """Use explicit sections first; conservatively detect headings in digital PDFs."""
    if raw_unit["anchor"]["kind"] == "section":
        return [(raw_unit["anchor"]["value"], raw_unit["text"], "source_heading")]
    if raw_unit["text_quality"] == "ocr":
        return [(None, raw_unit["text"], "ocr_page_fallback")]

    parts: list[tuple[str | None, str, str]] = []
    heading: str | None = None
    body: list[str] = []
    for line in raw_unit["text"].splitlines():
        if 2 <= len(line) <= 80 and _HEADING.match(line):
            if body:
                parts.append((heading, normalize_text("\n".join(body)), "detected_heading"))
                body = []
            heading = line
        else:
            body.append(line)
    if body:
        parts.append((heading, normalize_text("\n".join(body)), "detected_heading" if heading else "page_fallback"))
    return [part for part in parts if part[1]] or [(None, raw_unit["text"], "page_fallback")]


def semantic_children(text: str, minimum: int = 300, target: int = 600, maximum: int = 800) -> list[str]:
    """Pack sentence/paragraph units without crossing a parent boundary."""
    units: list[str] = []
    for block in re.split(r"\n+|(?<=[。！？；.!?;])\s*", normalize_text(text)):
        block = block.strip()
        if not block:
            continue
        units.extend(split_text(block, maximum))
    if not units:
        return []

    children: list[str] = []
    current: list[str] = []
    for unit in units:
        candidate = "\n".join([*current, unit])
        current_length = len("\n".join(current))
        if current and (
            len(candidate) > maximum or (len(candidate) > target and current_length >= minimum)
        ):
            children.append("\n".join(current))
            overlap: list[str] = []
            overlap_chars = 0
            for prior in reversed(current):
                if overlap_chars + len(prior) > max(1, target // 10):
                    break
                overlap.insert(0, prior)
                overlap_chars += len(prior)
            if len("\n".join([*overlap, unit])) > maximum:
                overlap = []
            current = [*overlap, unit]
        else:
            current.append(unit)
    if current:
        tail = "\n".join(current)
        if children and len(tail) < minimum // 2 and len(children[-1]) + 1 + len(tail) <= maximum:
            children[-1] = f"{children[-1]}\n{tail}"
        else:
            children.append(tail)
    return children


def hierarchy_for_source(
    source: dict[str, Any], raw_units: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    parents: list[dict[str, Any]] = []
    children: list[dict[str, Any]] = []
    tradition = "traditional" if source["source_type"] == "historical_primary" else "modern"
    source_level = {
        "historical_primary": "classical_primary",
        "reporting_guideline": "guideline",
        "critical_review": "academic",
    }.get(source["source_type"], "secondary")
    knowledge_type = "principle" if tradition == "traditional" else "evidence"

    for raw_unit in raw_units:
        for chapter, text, structure_method in parent_parts(raw_unit):
            parent_texts = semantic_children(text, minimum=1200, target=2200, maximum=2500)
            for parent_text in parent_texts:
                parent_id = f"{source['source_id']}:parent:{len(parents) + 1:04d}"
                parent = {
                    "parent_id": parent_id,
                    "source_id": source["source_id"],
                    "title": source["title"],
                    "chapter": chapter,
                    "raw_ids": [raw_unit["raw_id"]],
                    "locators": [raw_unit["locator"]],
                    "structure_method": structure_method,
                    "text_quality": raw_unit["text_quality"],
                    "ocr_confidence": raw_unit["ocr_confidence"],
                    "review_required": raw_unit["review_required"],
                    "text": parent_text,
                }
                parents.append(parent)
                for child_text in semantic_children(parent_text):
                    child = {
                        "chunk_id": f"{source['source_id']}:child:{len(children) + 1:04d}",
                        "chunk_kind": "child",
                        "parent_id": parent_id,
                        "raw_ids": [raw_unit["raw_id"]],
                        "source_id": source["source_id"],
                        "work_id": source["work_id"],
                        "title": source["title"],
                        "chapter": chapter,
                        "source_type": source["source_type"],
                        "evidence_role": source["evidence_role"],
                        "languages": source["language"],
                        "source_sha256": source["sha256"],
                        "anchor": raw_unit["anchor"],
                        "locator": raw_unit["locator"],
                        "text_quality": raw_unit["text_quality"],
                        "ocr_confidence": raw_unit["ocr_confidence"],
                        "review_required": raw_unit["review_required"],
                        "search_eligible": not raw_unit["review_required"],
                        "modules": source.get("domains", []),
                        "knowledge_type": knowledge_type,
                        "tradition_or_modern": tradition,
                        "source_level": source_level,
                        "safety_tags": source["safety_tags"],
                        "text": child_text,
                    }
                    children.append(child)
    return parents, children


def atomic_write_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    os.replace(temporary, path)


def build_index(
    path: Path,
    chunks: list[dict[str, Any]],
    parents: list[dict[str, Any]] | None = None,
    raw_units: list[dict[str, Any]] | None = None,
    knowledge_objects: list[dict[str, Any]] | None = None,
) -> None:
    from server.core.knowledge.store import searchable_text

    parents = parents or []
    raw_units = raw_units or []
    knowledge_objects = knowledge_objects or []
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.unlink(missing_ok=True)
    with sqlite3.connect(temporary) as connection:
        connection.executescript(
            """
            PRAGMA journal_mode=DELETE;
            CREATE TABLE chunks (
                id INTEGER PRIMARY KEY,
                chunk_id TEXT NOT NULL UNIQUE,
                chunk_kind TEXT NOT NULL,
                parent_id TEXT,
                raw_ids TEXT NOT NULL,
                source_id TEXT NOT NULL,
                work_id TEXT NOT NULL,
                title TEXT NOT NULL,
                chapter TEXT,
                source_type TEXT NOT NULL,
                evidence_role TEXT NOT NULL,
                languages TEXT NOT NULL,
                anchor_kind TEXT NOT NULL,
                anchor_value TEXT NOT NULL,
                locator TEXT NOT NULL,
                text_quality TEXT NOT NULL,
                ocr_confidence REAL,
                review_required INTEGER NOT NULL,
                search_eligible INTEGER NOT NULL,
                modules TEXT NOT NULL,
                knowledge_type TEXT NOT NULL,
                tradition_or_modern TEXT NOT NULL,
                source_level TEXT NOT NULL,
                text TEXT NOT NULL,
                safety_tags TEXT NOT NULL,
                search_text TEXT NOT NULL
            );
            CREATE TABLE parents (
                parent_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                title TEXT NOT NULL,
                chapter TEXT,
                raw_ids TEXT NOT NULL,
                locators TEXT NOT NULL,
                structure_method TEXT NOT NULL,
                text_quality TEXT NOT NULL,
                ocr_confidence REAL,
                review_required INTEGER NOT NULL,
                text TEXT NOT NULL
            );
            CREATE TABLE raw_units (
                raw_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                locator TEXT NOT NULL,
                text_quality TEXT NOT NULL,
                ocr_confidence REAL,
                review_required INTEGER NOT NULL,
                text TEXT NOT NULL
            );
            CREATE TABLE knowledge_objects (
                object_id TEXT PRIMARY KEY,
                object_type TEXT NOT NULL,
                name TEXT NOT NULL,
                data_json TEXT NOT NULL,
                source_chunk_ids TEXT NOT NULL,
                review_status TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE chunks_fts USING fts5(
                search_text,
                content='chunks',
                content_rowid='id',
                tokenize='unicode61'
            );
            """
        )
        for chunk in chunks:
            connection.execute(
                """
                INSERT INTO chunks (
                    chunk_id, chunk_kind, parent_id, raw_ids,
                    source_id, work_id, title, chapter, source_type,
                    evidence_role, languages, anchor_kind, anchor_value, locator,
                    text_quality, ocr_confidence, review_required, search_eligible,
                    modules, knowledge_type, tradition_or_modern, source_level,
                    text, safety_tags, search_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk["chunk_id"],
                    chunk.get("chunk_kind", "child"),
                    chunk.get("parent_id"),
                    json.dumps(chunk.get("raw_ids", []), ensure_ascii=False),
                    chunk["source_id"],
                    chunk["work_id"],
                    chunk["title"],
                    chunk.get("chapter"),
                    chunk["source_type"],
                    chunk["evidence_role"],
                    json.dumps(chunk["languages"], ensure_ascii=False),
                    chunk["anchor"]["kind"],
                    chunk["anchor"]["value"],
                    chunk["locator"],
                    chunk["text_quality"],
                    chunk["ocr_confidence"],
                    int(chunk["review_required"]),
                    int(chunk.get("search_eligible", True)),
                    json.dumps(chunk.get("modules", []), ensure_ascii=False),
                    chunk.get("knowledge_type", "evidence"),
                    chunk.get("tradition_or_modern", "modern"),
                    chunk.get("source_level", "secondary"),
                    chunk["text"],
                    json.dumps(chunk["safety_tags"], ensure_ascii=False),
                    searchable_text(f"{chunk['title']} {chunk['text']}"),
                ),
            )
        connection.executemany(
            """
            INSERT INTO parents (
                parent_id, source_id, title, chapter, raw_ids, locators,
                structure_method, text_quality, ocr_confidence,
                review_required, text
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    parent["parent_id"], parent["source_id"], parent["title"],
                    parent["chapter"], json.dumps(parent["raw_ids"], ensure_ascii=False),
                    json.dumps(parent["locators"], ensure_ascii=False),
                    parent["structure_method"], parent["text_quality"],
                    parent["ocr_confidence"], int(parent["review_required"]), parent["text"],
                )
                for parent in parents
            ],
        )
        connection.executemany(
            """
            INSERT INTO raw_units (
                raw_id, source_id, locator, text_quality, ocr_confidence,
                review_required, text
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    raw["raw_id"], raw["source_id"], raw["locator"], raw["text_quality"],
                    raw["ocr_confidence"], int(raw["review_required"]), raw["text"],
                )
                for raw in raw_units
            ],
        )
        connection.executemany(
            """
            INSERT INTO knowledge_objects (
                object_id, object_type, name, data_json,
                source_chunk_ids, review_status
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    item["object_id"], item["object_type"], item["name"],
                    json.dumps(item["data"], ensure_ascii=False),
                    json.dumps(item["source_chunk_ids"], ensure_ascii=False),
                    item["review_status"],
                )
                for item in knowledge_objects
            ],
        )
        connection.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('rebuild')")
        connection.execute("CREATE INDEX chunks_source_idx ON chunks(source_id)")
        connection.execute("CREATE INDEX chunks_parent_idx ON chunks(parent_id)")
    os.replace(temporary, path)


def build_review_queue(
    chunks: list[dict[str, Any]], previous: dict[str, Any] | None = None
) -> dict[str, Any]:
    prior = {
        sample.get("chunk_id"): sample
        for sample in (previous or {}).get("samples", [])
        if isinstance(sample, dict) and sample.get("chunk_id")
    }
    grouped: dict[str, list[dict[str, Any]]] = {}
    for chunk in chunks:
        grouped.setdefault(chunk["source_id"], []).append(chunk)
    samples: list[dict[str, Any]] = []
    for source_id, records in sorted(grouped.items()):
        positions = [(0, "first"), (len(records) // 2, "middle"), (len(records) - 1, "last")]
        selected = [(records[position], reason) for position, reason in positions]
        low_quality_pages: set[str] = set()
        low_quality = sorted(
            (chunk for chunk in records if chunk.get("review_required")),
            key=lambda chunk: (chunk.get("ocr_confidence") or 0.0, chunk["chunk_id"]),
        )
        for chunk in low_quality:
            page = chunk["locator"].split("#", 1)[0]
            if chunk.get("review_required") and page not in low_quality_pages:
                selected.append((chunk, "lowest_ocr_confidence"))
                low_quality_pages.add(page)
            if len(low_quality_pages) >= 5:
                break
        seen: set[str] = set()
        for chunk, reason in selected:
            if chunk["chunk_id"] in seen:
                continue
            seen.add(chunk["chunk_id"])
            content_sha256 = hashlib.sha256(chunk["text"].encode("utf-8")).hexdigest()
            old = prior.get(chunk["chunk_id"], {})
            unchanged = old.get("content_sha256") == content_sha256
            samples.append(
                {
                    "chunk_id": chunk["chunk_id"],
                    "source_id": source_id,
                    "locator": chunk["locator"],
                    "reason": reason,
                    "text_quality": chunk.get("text_quality"),
                    "ocr_confidence": chunk.get("ocr_confidence"),
                    "content_sha256": content_sha256,
                    "review_status": old.get("review_status", "pending") if unchanged else "pending",
                    "reviewer": old.get("reviewer") if unchanged else None,
                    "notes": old.get("notes", "") if unchanged else "",
                    "text_preview": chunk["text"][:300],
                }
            )
    return {"schema_version": 1, "sampling": "first-middle-last", "samples": samples}


def command_build(args: argparse.Namespace) -> int:
    manifest = load_manifest()
    errors = validate_manifest(manifest)
    if errors:
        raise CorpusError("manifest failed validation: " + "; ".join(errors))
    root = raw_root(manifest)
    indexable = [
        source
        for source in manifest["sources"]
        if source["extraction_status"] in {"ready_text", "needs_ocr"}
    ]
    if args.all:
        selected = indexable
    else:
        selected = [source for source in indexable if source["pilot"]]
    if args.only:
        only = parse_only(args.only) or set()
        selected = [source for source in indexable if source["source_id"] in only]
        unknown = only - {source["source_id"] for source in manifest["sources"]}
        if unknown:
            raise CorpusError(f"unknown source_id: {', '.join(sorted(unknown))}")
        unavailable = only - {source["source_id"] for source in indexable}
        if unavailable:
            raise CorpusError(f"source is not indexable: {', '.join(sorted(unavailable))}")
    if not selected:
        raise CorpusError("no sources selected")

    all_raw_units: list[dict[str, Any]] = []
    all_parents: list[dict[str, Any]] = []
    all_chunks: list[dict[str, Any]] = []
    for source in selected:
        source_errors = audit_source(source, root)
        if source_errors:
            raise CorpusError(f"{source['source_id']} failed audit: {'; '.join(source_errors)}")
        raw_units = raw_units_for_source(
            source,
            root / source["filename"],
            ocr_dpi=args.ocr_dpi,
            ocr_batch_size=args.ocr_batch_size,
        )
        parents, chunks = hierarchy_for_source(source, raw_units)
        all_raw_units.extend(raw_units)
        all_parents.extend(parents)
        all_chunks.extend(chunks)
        print(
            f"[built] {source['source_id']} raw={len(raw_units)} "
            f"parents={len(parents)} children={len(chunks)}"
        )

    atomic_write_jsonl(RAW_UNITS_PATH, all_raw_units)
    atomic_write_jsonl(PARENTS_PATH, all_parents)
    atomic_write_jsonl(CHUNKS_PATH, all_chunks)
    atomic_write_jsonl(KNOWLEDGE_OBJECTS_PATH, [])
    build_index(INDEX_PATH, all_chunks, all_parents, all_raw_units, [])
    REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    previous_review: dict[str, Any] | None = None
    if REVIEW_PATH.is_file():
        try:
            previous_review = json.loads(REVIEW_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            print("[warn] unreadable prior review queue; review statuses will reset", file=sys.stderr)
    review_tmp = REVIEW_PATH.with_suffix(".json.tmp")
    review_tmp.write_text(
        json.dumps(build_review_queue(all_chunks, previous_review), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(review_tmp, REVIEW_PATH)
    print(
        f"[done] raw={len(all_raw_units)} parents={len(all_parents)} "
        f"children={len(all_chunks)} index={INDEX_PATH.relative_to(REPO_ROOT)}"
    )
    print(f"[review] {REVIEW_PATH.relative_to(REPO_ROOT)}")
    return 0


def command_ocr(args: argparse.Namespace) -> int:
    manifest = load_manifest()
    root = raw_root(manifest)
    sources = [source for source in manifest["sources"] if source["extraction_status"] == "needs_ocr"]
    if args.only:
        only = parse_only(args.only) or set()
        known = {source["source_id"] for source in sources}
        unavailable = only - known
        if unavailable:
            raise CorpusError(f"source is not an OCR source: {', '.join(sorted(unavailable))}")
        sources = [source for source in sources if source["source_id"] in only]
    page_selection: list[int] | None = None
    if args.pages:
        if len(sources) != 1:
            raise CorpusError("--pages requires exactly one --only source")
        match = re.fullmatch(r"(\d+)(?:-(\d+))?", args.pages)
        if not match:
            raise CorpusError("--pages must be PAGE or START-END")
        start = int(match.group(1))
        end = int(match.group(2) or start)
        if end < start:
            raise CorpusError("--pages end must be greater than or equal to start")
        page_selection = list(range(start, end + 1))
    for source in sources:
        errors = audit_source(source, root)
        if errors:
            raise CorpusError(f"{source['source_id']} failed audit: {'; '.join(errors)}")
        pages = extract_pdf_ocr(
            source,
            root / source["filename"],
            dpi=args.ocr_dpi,
            batch_size=args.ocr_batch_size,
            pages=page_selection,
        )
        review_count = sum(bool(page["review_required"]) for page in pages)
        print(f"[ocr-done] {source['source_id']} pages={len(pages)} review={review_count}")
    return 0


def command_search(args: argparse.Namespace) -> int:
    from server.core.knowledge.store import KnowledgeStore

    results = KnowledgeStore(INDEX_PATH).search(args.query, args.limit)
    for result in results:
        preview = normalize_text(result["text"])[:240]
        print(
            f"{result['source_id']} {result['locator']} "
            f"role={result['evidence_role']} safety={','.join(result['safety_tags']) or '-'}"
        )
        print(preview)
    return 0 if results else 1


def command_context(args: argparse.Namespace) -> int:
    from server.core.knowledge.context import ModelContextAssembler

    payload = ModelContextAssembler(INDEX_PATH).assemble(
        args.query,
        limit=args.limit,
        max_content_chars=args.max_content_chars,
    )
    print(payload["context"])
    return 0 if payload["document_count"] else 1


def command_page(args: argparse.Namespace) -> int:
    from server.core.knowledge.pdf_reader import PDFPageReader, PDFReadError

    try:
        payload = PDFPageReader().read_page(args.source_id, args.page, render=args.render)
    except PDFReadError as exc:
        raise CorpusError(str(exc)) from exc
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)

    audit = commands.add_parser("audit", help="verify manifest entries and local originals")
    audit.add_argument("--only", help="comma-separated source IDs")
    audit.add_argument("--quick", action="store_true", help="skip SHA-256 verification")
    audit.set_defaults(func=command_audit)

    restore = commands.add_parser("restore", help="restore missing originals and verify hashes")
    restore.add_argument("--only", help="comma-separated source IDs")
    restore.set_defaults(func=command_restore)

    build = commands.add_parser("build", help="build the pilot or full local corpus")
    scope = build.add_mutually_exclusive_group()
    scope.add_argument("--all", action="store_true", help="include all text and OCR sources")
    scope.add_argument("--only", help="comma-separated source IDs")
    build.add_argument("--ocr-dpi", type=int, choices=range(120, 301), default=180)
    build.add_argument("--ocr-batch-size", type=int, choices=range(1, 33), default=8)
    build.set_defaults(func=command_build)

    ocr = commands.add_parser("ocr", help="populate resumable OCR page caches")
    ocr.add_argument("--only", help="comma-separated OCR source IDs; default is all")
    ocr.add_argument("--pages", help="single page or inclusive START-END; requires one source")
    ocr.add_argument("--ocr-dpi", type=int, choices=range(120, 301), default=180)
    ocr.add_argument("--ocr-batch-size", type=int, choices=range(1, 33), default=8)
    ocr.set_defaults(func=command_ocr)

    search = commands.add_parser("search", help="search the internal pilot index")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=8)
    search.set_defaults(func=command_search)

    context = commands.add_parser("context", help="assemble citation-bearing model context")
    context.add_argument("query")
    context.add_argument("--limit", type=int, default=6)
    context.add_argument("--max-content-chars", type=int, default=12000)
    context.set_defaults(func=command_context)

    page = commands.add_parser("page", help="read or render one original PDF page")
    page.add_argument("source_id")
    page.add_argument("page", type=int)
    page.add_argument("--render", action="store_true", help="render even when usable text exists")
    page.set_defaults(func=command_page)
    return root


def main() -> int:
    args = parser().parse_args()
    try:
        return args.func(args)
    except (CorpusError, OSError, sqlite3.Error, zipfile.BadZipFile) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
