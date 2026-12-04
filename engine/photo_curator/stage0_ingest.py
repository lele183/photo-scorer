from __future__ import annotations

import hashlib
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterator

from .config import EXCLUDED_DIR_RE, IMAGE_EXTS, PipelineConfig, SourceFolderConfig
from .db import CuratorDB
from .events import EventEmitter

_TRAILING_INDEX_RE = re.compile(r"(?:[-_]\d+|\s*\(\d+\))$")
_YYYYMMDD_RE = re.compile(r"(?<!\d)(20\d{2})[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?!\d)")
_YYMMDD_ANY_RE = re.compile(r"(?<!\d)([2][0-9])(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)")
_YEAR_RE = re.compile(r"(?<!\d)(20[12]\d)(?!\d)")


def fast_file_hash(filepath: Path, file_size: int) -> str:
    h = hashlib.blake2b(digest_size=16)
    h.update(file_size.to_bytes(8, "little", signed=False))
    chunk = 65536
    with filepath.open("rb") as f:
        if file_size <= chunk * 3:
            while True:
                buf = f.read(chunk)
                if not buf:
                    break
                h.update(buf)
        else:
            h.update(f.read(chunk))
            mid = max(0, (file_size // 2) - (chunk // 2))
            f.seek(mid)
            h.update(f.read(chunk))
            f.seek(max(0, file_size - chunk))
            h.update(f.read(chunk))
    return h.hexdigest()


def _parse_date_from_text(text: str) -> str:
    m = _YYYYMMDD_RE.search(text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m_yy = _YYMMDD_ANY_RE.search(text)
    if m_yy:
        return f"20{m_yy.group(1)}-{m_yy.group(2)}-{m_yy.group(3)}"
    m_yr = _YEAR_RE.search(text)
    if m_yr:
        return m_yr.group(1)
    return ""


def infer_album_and_date(root: Path, filepath: Path) -> tuple[str, str]:
    rel = filepath.relative_to(root)
    parts = rel.parts
    stem = _TRAILING_INDEX_RE.sub("", filepath.stem).strip()
    if len(parts) >= 2:
        album = parts[0].strip() or root.name
    else:
        album = root.name or stem or "album"
    date_str = _parse_date_from_text(filepath.stem) or _parse_date_from_text(" ".join(parts[:-1]))
    return (album, date_str)


def _walk_clean_images(root: Path) -> Iterator[tuple[Path, os.stat_result, str, str]]:
    stack = [root]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                entries = sorted(it, key=lambda e: e.name.lower())
        except OSError:
            continue

        for entry in entries:
            name = entry.name
            if name.startswith(".") or name.startswith("~$"):
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    if EXCLUDED_DIR_RE.match(name):
                        continue
                    stack.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    ext = os.path.splitext(name)[1].lower()
                    if ext not in IMAGE_EXTS:
                        continue
                    stat = entry.stat(follow_symlinks=False)
                    if stat.st_size <= 0:
                        continue
                    fpath = Path(entry.path)
                    album, date_str = infer_album_and_date(root, fpath)
                    yield (fpath, stat, album, date_str)
            except OSError:
                continue


def _stratified_sample(
    items: list[tuple[Path, os.stat_result, str, str]],
    limit: int,
) -> list[tuple[Path, os.stat_result, str, str]]:
    if len(items) <= limit:
        return items
    by_album: dict[str, list[tuple[Path, os.stat_result, str, str]]] = defaultdict(list)
    for item in items:
        by_album[item[2]].append(item)
    albums = sorted(by_album.keys())
    for alb in albums:
        by_album[alb].sort(key=lambda x: str(x[0]).lower())

    selected: list[tuple[Path, os.stat_result, str, str]] = []
    idx = 0
    while len(selected) < limit:
        added = False
        for alb in albums:
            bucket = by_album[alb]
            if idx < len(bucket):
                selected.append(bucket[idx])
                added = True
                if len(selected) >= limit:
                    break
        if not added:
            break
        idx += 1
    return selected


def run_stage0_ingest(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
    batch_size: int = 500,
) -> dict[str, Any]:
    if not cfg.sources:
        raise ValueError("No source folders configured.")

    # Pre-scan folders to report exact progress totals
    discovered_per_source: list[tuple[SourceFolderConfig, Path, list[tuple[Path, os.stat_result, str, str]]]] = []
    total_files = 0
    missing_sources: list[str] = []

    if emitter:
        emitter.stage_start("stage0", total=len(cfg.sources), detail="Scanning selected photo directories...")

    for src in cfg.sources:
        root = Path(src.path).expanduser().resolve()
        if not root.exists() or not root.is_dir():
            missing_sources.append(str(root))
            if emitter:
                emitter.log(f"[Stage 0] Missing directory skipped: {root}", level="warn", stage="stage0")
            continue
        found = list(_walk_clean_images(root))
        if cfg.limit_per_source and cfg.limit_per_source > 0:
            found = _stratified_sample(found, cfg.limit_per_source)
        discovered_per_source.append((src, root, found))
        total_files += len(found)

    if total_files == 0 and missing_sources and not discovered_per_source:
        raise FileNotFoundError(f"All configured source folders are missing: {', '.join(missing_sources)}")

    if emitter:
        emitter.progress(
            "stage0",
            0,
            max(1, total_files),
            detail=f"Found {total_files} candidate images across {len(discovered_per_source)} folder(s)",
        )

    summary_by_category: dict[str, dict[str, int]] = {}
    processed = 0
    seen_hashes: set[str] = set()

    for src, root, discovered in discovered_per_source:
        cat_stat = summary_by_category.setdefault(
            src.category, {"scanned": 0, "inserted": 0, "updated": 0, "errors": 0}
        )
        cat_stat["scanned"] += len(discovered)
        batch: list[dict[str, Any]] = []

        for fpath, stat, album, date_str in discovered:
            try:
                content_hash = fast_file_hash(fpath, stat.st_size)
            except OSError:
                cat_stat["errors"] += 1
                processed += 1
                continue

            if content_hash in seen_hashes:
                processed += 1
                continue
            seen_hashes.add(content_hash)

            batch.append(
                {
                    "content_hash": content_hash,
                    "filepath": str(fpath),
                    "filename": fpath.name,
                    "source_root": str(root),
                    "category": src.category,
                    "privacy_mode": src.privacy_mode,
                    "prompt_hint": src.prompt_hint,
                    "album": album,
                    "date_str": date_str,
                    "file_size": stat.st_size,
                    "mtime": stat.st_mtime,
                    "ext": fpath.suffix.lower(),
                }
            )
            processed += 1
            if len(batch) >= batch_size:
                ins, upd = db.upsert_ingested_batch(batch)
                cat_stat["inserted"] += ins
                cat_stat["updated"] += upd
                batch.clear()
                if emitter:
                    emitter.progress(
                        "stage0",
                        processed,
                        max(1, total_files),
                        detail=f"Indexed {processed}/{total_files} ({src.category})",
                        category=src.category,
                    )

        if batch:
            ins, upd = db.upsert_ingested_batch(batch)
            cat_stat["inserted"] += ins
            cat_stat["updated"] += upd

    if emitter:
        emitter.progress(
            "stage0",
            total_files,
            max(1, total_files),
            detail=f"Stage 0 complete: {total_files} images indexed",
        )
        emitter.stage_done(
            "stage0",
            {"total_scanned": total_files, "categories": summary_by_category, "missing": missing_sources},
        )

    return {"total_scanned": total_files, "categories": summary_by_category, "missing": missing_sources}
