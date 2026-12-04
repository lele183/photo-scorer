from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:
    pass

from .config import ExportConfig, SourceFolderConfig
from .db import CuratorDB

_SAFE_NAME_RE = re.compile(r"[^\w\u4e00-\u9fff.-]+")
OWNERSHIP_FILENAME = ".photo-scorer-export-manifest.json"


class ExportValidationError(ValueError):
    def __init__(self, code: str, message: str, hint: str = "") -> None:
        self.code = code
        self.message = message
        self.hint = hint
        super().__init__(message)


def _safe_stem(name: str) -> str:
    cleaned = _SAFE_NAME_RE.sub("-", Path(name).stem).strip("-.")
    return cleaned or "photo"


def _is_same_or_subpath(child: Path, parent: Path) -> bool:
    c_str = os.path.normcase(str(child.resolve()))
    p_str = os.path.normcase(str(parent.resolve()))
    if c_str == p_str:
        return True
    if not p_str.endswith(os.sep):
        p_str += os.sep
    return c_str.startswith(p_str)


def validate_output_dir(
    output_dir: Path,
    sources: list[SourceFolderConfig],
    clean_stale: bool = False,
) -> Path:
    resolved_out = output_dir.expanduser().resolve()
    for src in sources:
        if not src.path:
            continue
        src_path = Path(src.path).expanduser().resolve()
        if _is_same_or_subpath(resolved_out, src_path):
            raise ExportValidationError(
                "OUTPUT_INSIDE_INPUT",
                f"Output folder '{resolved_out}' cannot be inside or equal to input source folder '{src_path}'.",
                "Choose a separate output folder outside all photo source directories.",
            )
        if clean_stale and _is_same_or_subpath(src_path, resolved_out):
            raise ExportValidationError(
                "OUTPUT_CONTAINS_INPUT",
                f"Output folder '{resolved_out}' contains input source folder '{src_path}', which is unsafe with stale cleanup enabled.",
                "Pick a dedicated empty or separate output folder.",
            )
    return resolved_out


def export_photos(
    db: CuratorDB,
    export_cfg: ExportConfig,
    sources: list[SourceFolderConfig] | None = None,
) -> dict[str, Any]:
    target = validate_output_dir(
        Path(export_cfg.output_dir),
        sources or [],
        clean_stale=export_cfg.clean_stale,
    )
    target.mkdir(parents=True, exist_ok=True)
    conn = db.conn

    if export_cfg.use_finalists:
        rows = conn.execute(
            """
            SELECT * FROM photos
            WHERE human_decision = 'approved'
               OR (stage_status = 'finalist' AND human_decision != 'rejected')
            ORDER BY category ASC, COALESCE(mmr_rank, 9999) ASC, COALESCE(stage3_score, local_score, 0) DESC
            """
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT * FROM photos
            WHERE human_decision = 'approved'
            ORDER BY category ASC, COALESCE(mmr_rank, 9999) ASC, COALESCE(stage3_score, local_score, 0) DESC
            """
        ).fetchall()

    used_names: dict[str, set[str]] = {}
    manifest: list[dict[str, Any]] = []
    exported_rel_paths: list[str] = []

    for r in rows:
        cat = str(r["category"] or "general")
        src_file = Path(r["filepath"])
        stem = _safe_stem(r["filename"])
        ext = ".jpg" if export_cfg.mode != "copy" else (src_file.suffix.lower() or ".jpg")

        if export_cfg.layout == "flat":
            dest_dir = target
            base_name = f"{cat}__{stem}"
            bucket_key = "_flat"
        else:
            dest_dir = target / cat
            base_name = stem
            bucket_key = cat

        bucket_used = used_names.setdefault(bucket_key, set())
        candidate = f"{base_name}{ext}"
        if candidate in bucket_used:
            candidate = f"{base_name}-{r['id']}{ext}"
        bucket_used.add(candidate)

        out_path = dest_dir / candidate
        rel_path = out_path.relative_to(target).as_posix()

        w = int(r["width"] or 0)
        h = int(r["height"] or 0)

        if export_cfg.mode == "copy":
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, out_path)
            exported_rel_paths.append(rel_path)
        elif export_cfg.mode == "jpeg":
            dest_dir.mkdir(parents=True, exist_ok=True)
            with Image.open(src_file) as raw:
                img = ImageOps.exif_transpose(raw)
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img.thumbnail((export_cfg.max_edge, export_cfg.max_edge), Image.Resampling.LANCZOS)
                w, h = img.size
                # Strip EXIF metadata for clean web/share outputs
                clean_img = Image.new("RGB", (w, h))
                clean_img.paste(img)
                clean_img.save(
                    out_path,
                    format="JPEG",
                    quality=export_cfg.quality,
                    optimize=True,
                )
            exported_rel_paths.append(rel_path)

        tags: list[str] = []
        if r["tags_json"]:
            try:
                tags = json.loads(r["tags_json"])
            except json.JSONDecodeError:
                tags = []

        score = float(
            r["stage3_score"]
            if r["stage3_score"] is not None
            else (r["local_score"] if r["local_score"] is not None else (r["tech_score"] or 0.0))
        )
        aspect = round(w / max(h, 1), 4) if h else float(r["aspect_ratio"] or 1.0)
        orient = "landscape" if w > h * 1.05 else ("portrait" if h > w * 1.05 else "square")

        manifest.append(
            {
                "id": int(r["id"]),
                "filename": candidate,
                "relativePath": rel_path if export_cfg.mode != "manifest" else None,
                "sourcePath": str(src_file) if export_cfg.mode == "manifest" else None,
                "category": cat,
                "album": r["album"],
                "dateLabel": str(r["date_str"] or "").replace("-", "."),
                "titleEn": r["title_en"] or r["album"],
                "titleZh": r["title_zh"] or r["album"],
                "location": r["location_en"] or r["album"],
                "locationZh": r["location_zh"] or r["album"],
                "caption": r["caption_en"] or "",
                "captionZh": r["caption_zh"] or "",
                "tags": tags,
                "score": round(score, 2),
                "mmrRank": int(r["mmr_rank"]) if r["mmr_rank"] is not None else None,
                "width": w,
                "height": h,
                "aspectRatio": aspect,
                "orientation": orient,
            }
        )

    # Safe ownership-tracked stale cleanup: only delete files previously written by photo-scorer
    pruned_count = 0
    ownership_file = target / OWNERSHIP_FILENAME
    previous_owned: set[str] = set()
    if ownership_file.exists():
        try:
            prev_data = json.loads(ownership_file.read_text(encoding="utf-8"))
            if isinstance(prev_data, dict) and isinstance(prev_data.get("files"), list):
                previous_owned = {str(p) for p in prev_data["files"]}
        except Exception:
            previous_owned = set()

    current_owned = set(exported_rel_paths)
    if export_cfg.clean_stale and previous_owned:
        for stale_rel in sorted(previous_owned - current_owned):
            stale_path = (target / stale_rel).resolve()
            if _is_same_or_subpath(stale_path, target) and stale_path.is_file():
                try:
                    stale_path.unlink()
                    pruned_count += 1
                    parent = stale_path.parent
                    if parent != target and parent.exists() and not any(parent.iterdir()):
                        parent.rmdir()
                except OSError:
                    pass

    ownership_file.write_text(
        json.dumps({"version": 1, "files": sorted(current_owned)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    manifest_path = target / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    counts: dict[str, int] = {}
    for item in manifest:
        c = item["category"]
        counts[c] = counts.get(c, 0) + 1

    return {
        "total": len(manifest),
        "counts": counts,
        "pruned": pruned_count,
        "mode": export_cfg.mode,
        "layout": export_cfg.layout,
        "manifest_path": str(manifest_path),
        "target_dir": str(target),
    }
