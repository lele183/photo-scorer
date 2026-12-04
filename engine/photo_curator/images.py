from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:
    pass


def render_cached_image(filepath: str, photo_id: int, size_mode: str, thumbs_dir: Path) -> bytes:
    thumbs_dir.mkdir(parents=True, exist_ok=True)
    max_edge = 520 if size_mode == "thumb" else 1600
    cache_path = thumbs_dir / f"{photo_id}_{size_mode}.jpg"
    if cache_path.exists():
        return cache_path.read_bytes()

    with Image.open(filepath) as raw:
        img = ImageOps.exif_transpose(raw)
        if img.mode != "RGB":
            img = img.convert("RGB")
        img.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        tmp = cache_path.with_name(f"{cache_path.stem}.{os.getpid()}.tmp")
        img.save(tmp, format="JPEG", quality=85 if size_mode == "thumb" else 90)
        os.replace(tmp, cache_path)
    return cache_path.read_bytes()


def serve_stdio_worker(db_path: Path, thumbs_dir: Path) -> int:
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
                req_id = req.get("reqId")
                pid = int(req["photoId"])
                size_mode = req.get("size", "thumb")
                if size_mode not in ("thumb", "full"):
                    size_mode = "thumb"
                row = conn.execute("SELECT filepath FROM photos WHERE id = ?", (pid,)).fetchone()
                if not row:
                    resp = {"reqId": req_id, "ok": False, "error": "Photo not found"}
                else:
                    render_cached_image(row["filepath"], pid, size_mode, thumbs_dir)
                    cache_path = thumbs_dir / f"{pid}_{size_mode}.jpg"
                    resp = {"reqId": req_id, "ok": True, "path": str(cache_path)}
            except Exception as exc:
                resp = {"reqId": req.get("reqId") if "req" in locals() else None, "ok": False, "error": str(exc)}
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Thumbnail cache worker for Photo Scorer")
    parser.add_argument("--serve-stdio", action="store_true")
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--thumbs-dir", type=Path, required=True)
    ns = parser.parse_args()
    if ns.serve_stdio:
        raise SystemExit(serve_stdio_worker(ns.db, ns.thumbs_dir))
