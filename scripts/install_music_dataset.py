#!/usr/bin/env python3
"""Install the safe subset of the OPC music dataset into server resources."""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = REPO_ROOT / "dataset" / "OPC_music_dataset_download_list_v1.csv"
RESOURCE_ROOT = REPO_ROOT / "server" / "data" / "resources" / "music"
RAW_ROOT = RESOURCE_ROOT / "raw"
METADATA_ROOT = RESOURCE_ROOT / "metadata"
TRACKS_CSV = METADATA_ROOT / "tracks.csv"
MANIFEST_PATH = METADATA_ROOT / "download_manifest.json"
USER_AGENT = "OPC-Wellness-MusicInstaller/1.0"


def request_bytes(url: str, timeout: int = 45) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ValueError("only HTTPS URLs are supported")
    result = subprocess.run(
        [
            "curl",
            "--fail",
            "--location",
            "--silent",
            "--show-error",
            "--noproxy",
            "*",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--max-time",
            str(timeout),
            "--user-agent",
            USER_AGENT,
            url,
        ],
        check=True,
        capture_output=True,
    )
    return result.stdout


def extract_fma_file_url(page_url: str) -> str:
    page_host = urlparse(page_url).netloc
    if page_host not in {"freemusicarchive.org", "www.freemusicarchive.org"}:
        raise ValueError("source page is not hosted by Free Music Archive")
    page = request_bytes(page_url).decode("utf-8", errors="replace")
    if "creativecommons.org/publicdomain/zero/1.0/" not in page or "CC0 1.0 Universal License" not in page:
        raise ValueError("FMA page does not confirm CC0 1.0")
    for match in re.finditer(r"data-track-info='(.*?)'", page, flags=re.DOTALL):
        try:
            info = json.loads(html.unescape(match.group(1)))
        except json.JSONDecodeError:
            continue
        if info.get("url") == page_url:
            file_url = info.get("fileUrl", "")
            parsed = urlparse(file_url)
            if parsed.scheme == "https" and parsed.netloc == "files.freemusicarchive.org":
                return file_url
            break
    raise ValueError("FMA page did not expose a trusted files.freemusicarchive.org URL")


def safe_slug(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", normalized).strip("._-")
    return slug or "track"


def download(url: str, destination: Path) -> tuple[int, str]:
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "files.freemusicarchive.org"
        or not parsed.path.lower().endswith(".mp3")
    ):
        raise ValueError("download URL is not an approved Free Music Archive file URL")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="wb", prefix=f".{destination.name}.", suffix=".part", dir=destination.parent, delete=False
    ) as temp_file:
        temp_path = Path(temp_file.name)
        digest = hashlib.sha256()
        size = 0
        try:
            temp_file.close()
            subprocess.run(
                [
                    "curl",
                    "--fail",
                    "--location",
                    "--silent",
                    "--show-error",
                    "--noproxy",
                    "*",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    "--retry",
                    "2",
                    "--max-time",
                    "120",
                    "--user-agent",
                    USER_AGENT,
                    "--output",
                    str(temp_path),
                    url,
                ],
                check=True,
            )
            size = temp_path.stat().st_size
            with temp_path.open("rb") as downloaded:
                header = downloaded.read(4)
                if not (header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0)):
                    raise ValueError("download does not have an MP3 header")
                digest.update(header)
                for chunk in iter(lambda: downloaded.read(1024 * 1024), b""):
                    digest.update(chunk)
            if size == 0:
                raise ValueError("downloaded file is empty")
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise
    temp_path.replace(destination)
    return size, digest.hexdigest()


def existing_file_fingerprint(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as file_obj:
        header = file_obj.read(4)
        if not (header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0)):
            raise ValueError(f"existing file is not an MP3: {path}")
        digest.update(header)
        for chunk in iter(lambda: file_obj.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
        size += len(header)
    return size, digest.hexdigest()


def deferred_reason(row: dict[str, str]) -> str:
    if row["来源"] == "Freesound":
        return "完整文件下载需要登录；页面提供的试听预览不作为原始音源导入"
    if row["来源"] == "Musopen":
        return "作品本身为公版，但清单要求逐条复核具体录音 License"
    return "来源或授权状态未达到自动导入条件"


def read_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file_obj:
        rows = list(csv.DictReader(file_obj))
    required = {"track_id", "音乐名称", "来源", "原始页面", "License", "版权状态"}
    if not rows or not required.issubset(rows[0]):
        missing = sorted(required.difference(rows[0] if rows else {}))
        raise ValueError(f"CSV missing required columns: {missing}")
    ids = [row["track_id"] for row in rows]
    if any(not re.fullmatch(r"[A-Za-z0-9_-]+", track_id) for track_id in ids) or len(ids) != len(set(ids)):
        raise ValueError("CSV track_id values must be safe filename components and unique")
    return rows


def install(csv_path: Path, limit: int | None = None) -> int:
    rows = read_rows(csv_path)
    if limit is not None:
        rows = rows[:limit]
    RAW_ROOT.mkdir(parents=True, exist_ok=True)
    METADATA_ROOT.mkdir(parents=True, exist_ok=True)
    for generated_dir in (RESOURCE_ROOT / "profiles", RESOURCE_ROOT / "index"):
        generated_dir.mkdir(parents=True, exist_ok=True)
    if csv_path.resolve() != TRACKS_CSV.resolve():
        shutil.copyfile(csv_path, TRACKS_CSV)

    manifest_items = []
    failures = 0
    for number, row in enumerate(rows, start=1):
        item = {
            "track_id": row["track_id"],
            "title": row["音乐名称"],
            "artist": row["作者/上传者"],
            "source": row["来源"],
            "source_page": row["原始页面"],
            "license": row["License"],
            "copyright_status": row["版权状态"],
            "status": "deferred",
        }
        try:
            if row["来源"] != "Free Music Archive" or row["版权状态"] != "白名单可直接用":
                item["reason"] = deferred_reason(row)
            else:
                file_url = extract_fma_file_url(row["原始页面"])
                destination = RAW_ROOT / f"{row['track_id']}_{safe_slug(row['音乐名称'])}.mp3"
                item["source_file_url"] = file_url
                item["local_path"] = destination.relative_to(REPO_ROOT).as_posix()
                if destination.exists() and destination.stat().st_size > 0:
                    size, digest = existing_file_fingerprint(destination)
                    item["status"] = "downloaded_existing"
                else:
                    size, digest = download(file_url, destination)
                    item["status"] = "downloaded"
                destination.chmod(0o644)
                item["bytes"] = size
                item["sha256"] = digest
        except Exception as exc:  # Keep the batch auditable if one source fails.
            item["status"] = "error"
            item["error"] = f"{type(exc).__name__}: {exc}"
            failures += 1
        manifest_items.append(item)
        print(f"[{number}/{len(rows)}] {row['track_id']}: {item['status']}", file=sys.stderr)

    manifest = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_csv": csv_path.relative_to(REPO_ROOT).as_posix(),
        "resource_root": RESOURCE_ROOT.relative_to(REPO_ROOT).as_posix(),
        "items": manifest_items,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--limit", type=int, help="only process the first N rows")
    args = parser.parse_args()
    failures = install(args.csv.resolve(), args.limit)
    print(f"Manifest: {MANIFEST_PATH}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
