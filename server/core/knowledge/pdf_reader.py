"""Read one cited PDF page as text or a cached image for model verification."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[3]
MANIFEST_PATH = REPO_ROOT / "server/data/resources/knowledge/metadata/sources.json"
CACHE_ROOT = REPO_ROOT / "server/data/resources/knowledge/text"


class PDFReadError(RuntimeError):
    pass


class PDFPageReader:
    """Resolve a manifest source and expose exactly one bounded PDF page."""

    def __init__(
        self,
        manifest_path: str | Path = MANIFEST_PATH,
        *,
        repo_root: str | Path = REPO_ROOT,
        cache_root: str | Path = CACHE_ROOT,
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.cache_root = Path(cache_root).resolve()
        manifest_file = Path(manifest_path)
        data = json.loads(manifest_file.read_text(encoding="utf-8"))
        raw_value = Path(data["raw_root"])
        if raw_value.is_absolute() or ".." in raw_value.parts:
            raise PDFReadError("manifest raw_root must be repository-relative")
        self.raw_root = (self.repo_root / raw_value).resolve()
        self.sources = {source["source_id"]: source for source in data["sources"]}

    def read_page(self, source_id: str, page: int, *, render: bool = False) -> dict[str, Any]:
        source = self.sources.get(source_id)
        if source is None:
            raise PDFReadError(f"unknown source_id: {source_id}")
        if source.get("media_type") != "application/pdf":
            raise PDFReadError(f"source is not a PDF: {source_id}")
        if isinstance(page, bool) or not isinstance(page, int) or not 1 <= page <= int(source["page_count"]):
            raise PDFReadError(f"page must be between 1 and {source['page_count']}")

        filename = source.get("filename", "")
        if not filename or Path(filename).name != filename:
            raise PDFReadError(f"unsafe manifest filename for {source_id}")
        pdf_path = (self.raw_root / filename).resolve()
        if pdf_path.parent != self.raw_root or not pdf_path.is_file():
            raise PDFReadError(f"local PDF not found: {source_id}")

        cached = self._cached_ocr(source_id, page)
        if cached:
            text = str(cached.get("text", "")).strip()
            quality = "ocr"
            confidence = cached.get("mean_confidence")
            review_required = bool(cached.get("review_required", True))
            read_mode = "ocr_cache"
        else:
            text = self._extract_text(pdf_path, page)
            quality = "embedded_text" if text else "image_only"
            confidence = None
            review_required = not bool(text)
            read_mode = quality

        image_path = None
        if render or review_required:
            image_path = str(self._render_page(pdf_path, source_id, page))

        return {
            "source_id": source_id,
            "title": source["title"],
            "page": page,
            "locator": f"p.{page}",
            "citation": f"{source['title']} p.{page}",
            "read_mode": read_mode,
            "text_quality": quality,
            "ocr_confidence": confidence,
            "review_required": review_required,
            "text": text,
            "image_path": image_path,
        }

    def _cached_ocr(self, source_id: str, page: int) -> dict[str, Any] | None:
        path = self.cache_root / source_id / f"page-{page:04d}.json"
        if not path.is_file():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("source_id") != source_id or data.get("page") != page:
            raise PDFReadError(f"stale OCR cache: {path}")
        return data

    @staticmethod
    def _extract_text(pdf_path: Path, page: int) -> str:
        executable = shutil.which("pdftotext")
        if not executable:
            raise PDFReadError("pdftotext is required to read embedded PDF text")
        result = subprocess.run(
            [
                executable,
                "-f",
                str(page),
                "-l",
                str(page),
                "-layout",
                "-enc",
                "UTF-8",
                str(pdf_path),
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if result.returncode:
            raise PDFReadError(result.stderr.strip() or "pdftotext failed")
        return "\n".join(line.rstrip() for line in result.stdout.replace("\f", "").splitlines()).strip()

    def _render_page(self, pdf_path: Path, source_id: str, page: int) -> Path:
        executable = shutil.which("pdftoppm")
        if not executable:
            raise PDFReadError("pdftoppm is required to render scanned PDF pages")
        target_dir = self.cache_root / "page-images" / source_id
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"page-{page:04d}.png"
        if target.is_file():
            return target

        with tempfile.TemporaryDirectory(dir=target_dir) as directory:
            prefix = Path(directory) / "page"
            result = subprocess.run(
                [
                    executable,
                    "-f",
                    str(page),
                    "-l",
                    str(page),
                    "-r",
                    "160",
                    "-png",
                    "-singlefile",
                    str(pdf_path),
                    str(prefix),
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
                env={**os.environ, "LC_ALL": "en_US.UTF-8", "LANG": "en_US.UTF-8"},
            )
            rendered = prefix.with_suffix(".png")
            if result.returncode or not rendered.is_file():
                raise PDFReadError(result.stderr.strip() or "pdftoppm failed")
            os.replace(rendered, target)
        return target
