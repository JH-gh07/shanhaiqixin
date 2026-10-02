#!/usr/bin/env python3
"""Build lightweight music profiles + search index from metadata + ffprobe.

For each MP3 already present in raw/:
  - ffprobe extracts duration (fast)
  - ffmpeg volumedetect extracts mean/max loudness (needs decode; slower)
Outputs profiles/<track_id>.json and index/music_index.json.

Run: python3 scripts/build_music_index.py [--no-volume] [--only M001,M002]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TRACKS_CSV = REPO_ROOT / "server" / "data" / "resources" / "music" / "metadata" / "tracks.csv"
RAW_ROOT = REPO_ROOT / "server" / "data" / "resources" / "music" / "raw"
PROFILES_DIR = REPO_ROOT / "server" / "data" / "resources" / "music" / "profiles"
INDEX_DIR = REPO_ROOT / "server" / "data" / "resources" / "music" / "index"

CATEGORY_TAGS = {
    "完整环境/舒缓音乐": ["ambient", "calm", "relaxing"],
    "完整环境/冥想音乐": ["ambient", "meditation", "relaxing"],
    "完整环境/自然音": ["ambient", "nature", "relaxing"],
}


def ffprobe_duration(path: Path) -> float:
    out = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(out.stdout.strip())


def ffmpeg_volume(path: Path) -> tuple[float | None, float | None]:
    out = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    mean = re.search(r"mean_volume:\s*(-?[\d.]+) dB", out.stderr)
    maxv = re.search(r"max_volume:\s*(-?[\d.]+) dB", out.stderr)
    return (
        float(mean.group(1)) if mean else None,
        float(maxv.group(1)) if maxv else None,
    )


def intensity_tag(mean_db: float | None) -> str:
    if mean_db is None:
        return "medium"
    if mean_db < -28:
        return "low_stimulation"
    if mean_db < -18:
        return "medium"
    return "energetic"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-volume", action="store_true", help="skip loudness analysis")
    parser.add_argument("--only", type=str, default="", help="comma list of track_ids to process")
    args = parser.parse_args()

    rows: dict[str, dict] = {}
    with TRACKS_CSV.open("r", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows[row["track_id"]] = row

    only = {t.strip() for t in args.only.split(",") if t.strip()} if args.only else None

    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    tracks: list[dict] = []
    files = sorted(RAW_ROOT.glob("*.mp3"))
    for path in files:
        m = re.match(r"(M\d{3})", path.name)
        if not m:
            continue
        track_id = m.group(1)
        if only and track_id not in only:
            continue
        meta = rows.get(track_id)
        if meta is None:
            print(f"[warn] no metadata for {path.name}", file=sys.stderr)
            continue

        duration = ffprobe_duration(path)
        mean_db: float | None = None
        max_db: float | None = None
        if not args.no_volume:
            mean_db, max_db = ffmpeg_volume(path)

        category = meta.get("数据类别", "")
        tags = list(CATEGORY_TAGS.get(category, ["ambient", "calm"]))
        tags.append(intensity_tag(mean_db))

        profile = {
            "track_id": track_id,
            "file": path.name,
            "duration_sec": round(duration, 2),
            "mean_volume_db": mean_db,
            "max_volume_db": max_db,
        }
        (PROFILES_DIR / f"{track_id}.json").write_text(
            json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        tracks.append(
            {
                "track_id": track_id,
                "name": meta.get("音乐名称", ""),
                "artist": meta.get("作者/上传者", ""),
                "source": meta.get("来源", ""),
                "license": meta.get("License", ""),
                "category": category,
                "file": path.name,
                "duration_sec": round(duration, 2),
                "mean_volume_db": mean_db,
                "max_volume_db": max_db,
                "tags": tags,
            }
        )
        print(f"[ok] {track_id} {path.name} dur={duration:.1f}s mean={mean_db}")

    index = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "track_count": len(tracks),
        "tracks": tracks,
    }
    (INDEX_DIR / "music_index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nDone: {len(tracks)} tracks indexed -> {INDEX_DIR / 'music_index.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
