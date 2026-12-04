from __future__ import annotations

import io
import json
import sqlite3
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:
    pass

from .config import CANVAS_SIZE, CELL_SIZE, GRID_COLS, GRID_ROWS, SHEET_JPEG_QUALITY, PipelineConfig
from .db import CuratorDB
from .events import EventEmitter
from .vlm_client import UniversalVisionClient

SHEET_LETTERS = "ABCDEFGH"

STAGE2_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "selections": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "mark": {"type": "string"},
                    "tier": {"type": "string", "enum": ["strong", "maybe"]},
                    "has_front_face": {"type": "boolean"},
                    "reason": {"type": "string"},
                },
                "required": ["mark", "tier", "has_front_face", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["selections"],
    "additionalProperties": False,
}


def _load_badge_font(size: int = 22) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    for candidate in (
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        "arialbd.ttf",
        "DejaVuSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _interleave_by_album(rows: list[sqlite3.Row]) -> list[sqlite3.Row]:
    by_album: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for row in rows:
        by_album[row["album"]].append(row)
    for alb in by_album:
        by_album[alb].sort(key=lambda r: float(r["local_score"] or 0.0), reverse=True)
    albums = sorted(
        by_album.keys(),
        key=lambda a: float(by_album[a][0]["local_score"] or 0.0),
        reverse=True,
    )
    out: list[sqlite3.Row] = []
    idx = 0
    while len(out) < len(rows):
        progressed = False
        for alb in albums:
            bucket = by_album[alb]
            if idx < len(bucket):
                out.append(bucket[idx])
                progressed = True
        if not progressed:
            break
        idx += 1
    return out


def _render_cell_image(filepath: str, cell_size: int = CELL_SIZE) -> Image.Image:
    inner = cell_size - 4
    with Image.open(filepath) as raw:
        img = ImageOps.exif_transpose(raw)
        if img.mode != "RGB":
            img = img.convert("RGB")
        img.thumbnail((inner, inner), Image.Resampling.LANCZOS)
        tile = Image.new("RGB", (cell_size, cell_size), (17, 17, 22))
        ox = (cell_size - img.width) // 2
        oy = (cell_size - img.height) // 2
        tile.paste(img, (ox, oy))
    return tile


def render_contact_sheet(
    rows: list[sqlite3.Row],
    sheet_letter: str,
    sheet_id: str,
    sheets_dir: Path,
) -> tuple[bytes, Path, dict[str, dict[str, Any]]]:
    sheets_dir.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("RGB", (CANVAS_SIZE, CANVAS_SIZE), (17, 17, 22))
    draw = ImageDraw.Draw(canvas, "RGBA")
    font = _load_badge_font(22)

    marks_meta: dict[str, dict[str, Any]] = {}
    max_cells = GRID_ROWS * GRID_COLS

    for idx, row in enumerate(rows[:max_cells]):
        r = idx // GRID_COLS
        c = idx % GRID_COLS
        x0 = c * CELL_SIZE
        y0 = r * CELL_SIZE
        mark = f"{sheet_letter}{idx + 1}"

        try:
            tile = _render_cell_image(row["filepath"], CELL_SIZE)
            canvas.paste(tile, (x0, y0))
        except Exception:
            draw.rectangle([x0 + 2, y0 + 2, x0 + CELL_SIZE - 3, y0 + CELL_SIZE - 3], fill=(35, 20, 20))

        draw.rectangle(
            [x0, y0, x0 + CELL_SIZE - 1, y0 + CELL_SIZE - 1],
            outline=(42, 42, 50, 255),
            width=2,
        )

        bbox = draw.textbbox((0, 0), mark, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        pill_w = tw + 18
        pill_h = th + 12
        draw.rounded_rectangle(
            [x0 + 8, y0 + 8, x0 + 8 + pill_w, y0 + 8 + pill_h],
            radius=6,
            fill=(0, 0, 0, 210),
            outline=(250, 204, 21, 200),
            width=1,
        )
        draw.text((x0 + 17, y0 + 11), mark, fill=(250, 204, 21, 255), font=font)

        marks_meta[mark] = {
            "photo_id": int(row["id"]),
            "filename": row["filename"],
            "album": row["album"],
            "date_str": row["date_str"],
            "privacy_warn": int(row["privacy_warn"] or 0),
        }

    out_path = sheets_dir / f"{sheet_id}.jpg"
    buf = io.BytesIO()
    canvas.save(buf, format="JPEG", quality=SHEET_JPEG_QUALITY, optimize=True)
    raw_bytes = buf.getvalue()
    out_path.write_bytes(raw_bytes)
    return (raw_bytes, out_path, marks_meta)


def _build_stage2_prompt(
    category: str,
    prompt_hint: str,
    privacy_mode: str,
    round_num: int,
    valid_marks: list[str],
    picks_per_sheet: str,
    privacy_warn_marks: list[str],
) -> str:
    hint_line = f"- Custom focus requested by user: {prompt_hint}\n" if prompt_hint else ""
    if privacy_mode == "strict":
        privacy_line = (
            "- STRICT PRIVACY REJECT: DO NOT select close-up or clearly identifiable front-facing portraits; "
            "set has_front_face=true on any candidate containing a recognizable front face.\n"
        )
    elif privacy_mode == "warn":
        privacy_line = (
            "- Privacy awareness: set has_front_face=true only if an unintended stranger's close front face dominates the frame.\n"
        )
    else:
        privacy_line = "- Faces and portraits are explicitly permitted if natural and well-composed.\n"

    warn_line = ""
    if privacy_warn_marks and privacy_mode != "off":
        warn_line = (
            f"- Extra face check on marks [{', '.join(privacy_warn_marks[:24])}]: "
            "set has_front_face=true if clearly identifiable front-facing subjects dominate.\n"
        )

    return (
        f"You are curating a personal photography collection (Category: '{category}', Round {round_num} Set-of-Mark contact sheets).\n"
        f"You are shown {len(valid_marks)} labeled cells across 3x3 contact sheets (marks: {', '.join(valid_marks)}).\n"
        f"{hint_line}"
        "- Prefer: strong lighting, deliberate framing, crisp focus, expressive color/mood, clean composition, minimal clutter.\n"
        "- Reject: blurry/out-of-focus frames, messy snapshots, receipts/menus/screenshots, visible watermarks.\n"
        f"{privacy_line}"
        f"{warn_line}"
        f"- Select ONLY the top {picks_per_sheet} genuinely strongest cells per 3x3 sheet; skip an entire sheet if none stand out.\n"
        "- Never invent mark IDs outside the valid list above. Respond strictly matching the JSON schema."
    )


def _process_sheet_batch(
    db: CuratorDB,
    cfg: PipelineConfig,
    client: UniversalVisionClient,
    category: str,
    prompt_hint: str,
    privacy_mode: str,
    round_num: int,
    batch_idx: int,
    sheet_chunks: list[list[sqlite3.Row]],
    model: str,
    picks_per_sheet: str,
    emitter: EventEmitter | None = None,
) -> dict[str, int]:
    image_bytes_list: list[bytes] = []
    batch_marks: dict[str, dict[str, Any]] = {}
    sheet_records: list[tuple[str, Path, dict[str, Any]]] = []
    privacy_warn_marks: list[str] = []

    for s_idx, chunk in enumerate(sheet_chunks):
        letter = SHEET_LETTERS[s_idx]
        sheet_id = f"{category}_r{round_num}_b{batch_idx:03d}_{letter}"
        raw_bytes, sheet_path, marks_meta = render_contact_sheet(
            chunk, letter, sheet_id, sheets_dir=cfg.sheets_dir
        )
        image_bytes_list.append(raw_bytes)
        sheet_records.append((sheet_id, sheet_path, marks_meta))
        for mark, info in marks_meta.items():
            info["sheet_id"] = sheet_id
            batch_marks[mark] = info
            if info["privacy_warn"]:
                privacy_warn_marks.append(mark)
        db.record_contact_sheet(
            sheet_id=sheet_id,
            category=category,
            round_num=round_num,
            image_path=str(sheet_path),
            marks_json=json.dumps(marks_meta, ensure_ascii=False),
            model=model,
        )
        if emitter:
            emitter.sheet_ready(sheet_id, category, round_num, model)

    valid_marks = list(batch_marks.keys())
    prompt = _build_stage2_prompt(
        category=category,
        prompt_hint=prompt_hint,
        privacy_mode=privacy_mode,
        round_num=round_num,
        valid_marks=valid_marks,
        picks_per_sheet=picks_per_sheet,
        privacy_warn_marks=privacy_warn_marks,
    )

    result = client.call_json_schema(
        stage=f"stage2_r{round_num}",
        model=model,
        prompt=prompt,
        image_bytes_list=image_bytes_list,
        schema_name="stage2_contact_sheet_picks",
        schema=STAGE2_SCHEMA,
        max_tokens=900,
        temperature=0.15,
    )

    selections = result.get("selections") or []
    resp_json = json.dumps(result, ensure_ascii=False)
    for sheet_id, sheet_path, marks_meta in sheet_records:
        db.record_contact_sheet(
            sheet_id=sheet_id,
            category=category,
            round_num=round_num,
            image_path=str(sheet_path),
            marks_json=json.dumps(marks_meta, ensure_ascii=False),
            model=model,
            response_json=resp_json,
        )

    selected_by_mark: dict[str, dict[str, Any]] = {}
    for item in selections:
        mark = str(item.get("mark", "")).strip().upper()
        if mark in batch_marks and mark not in selected_by_mark:
            selected_by_mark[mark] = item

    winners = 0
    privacy_rejected = 0
    eliminated = 0
    updates: list[tuple[Any, ...]] = []

    for mark, info in batch_marks.items():
        pid = info["photo_id"]
        sheet_id = info["sheet_id"]
        sel = selected_by_mark.get(mark)
        if sel:
            has_face = bool(sel.get("has_front_face", False))
            tier = str(sel.get("tier", "maybe"))
            reason = str(sel.get("reason", ""))[:300]
            if has_face and privacy_mode == "strict":
                privacy_rejected += 1
                updates.append(
                    (sheet_id, mark, tier, reason, round_num, "privacy_rejected", "stage2_front_face", pid)
                )
            else:
                winners += 1
                updates.append(
                    (sheet_id, mark, tier, reason, round_num, "stage2_winner", None, pid)
                )
        else:
            eliminated += 1
            updates.append(
                (sheet_id, mark, None, None, round_num, "stage2_eliminated", "stage2_not_selected", pid)
            )

    conn = db.conn
    conn.executemany(
        """
        UPDATE photos SET
            stage2_sheet_id = ?,
            stage2_mark = ?,
            stage2_tier = ?,
            stage2_reason = ?,
            stage2_round = ?,
            stage_status = ?,
            reject_reason = ?,
            updated_at = strftime('%s','now')
        WHERE id = ?
        """,
        updates,
    )
    conn.commit()
    return {"winners": winners, "privacy_rejected": privacy_rejected, "eliminated": eliminated}


def run_stage2(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
) -> dict[str, Any]:
    if cfg.api.format == "local_only":
        if emitter:
            emitter.stage_start("stage2", total=0, detail="Skipped Stage 2 (API format is local_only)")
            emitter.stage_done("stage2", {"skipped": True, "reason": "local_only"})
        return {"skipped": True}

    model = cfg.api.stage2_model
    sheets_per_call = max(1, min(len(SHEET_LETTERS), cfg.api.max_images_per_request))
    if "deepseek" in model.lower():
        sheets_per_call = min(sheets_per_call, 8)

    client = UniversalVisionClient(db=db, api_config=cfg.api)
    cat_settings = cfg.category_settings()
    cats = sorted(set(db.fetch_categories()) | set(cat_settings.keys()))

    # Pre-count Stage 2 work for accurate progress reporting
    per_cat_rows: dict[str, list[sqlite3.Row]] = {}
    total_sheets = 0
    for cat in cats:
        cand = db.fetch_by_status("stage2_candidate", category=cat, order_by="local_score DESC")
        if cand:
            per_cat_rows[cat] = cand
            per_sheet = GRID_ROWS * GRID_COLS
            total_sheets += (len(cand) + per_sheet - 1) // per_sheet

    if emitter:
        emitter.stage_start(
            "stage2",
            total=max(1, total_sheets),
            detail=f"Ranking {total_sheets} contact sheets with {model}...",
        )

    summary: dict[str, Any] = {}
    completed_sheets = 0

    for cat, rows in per_cat_rows.items():
        settings = cat_settings.get(cat, {})
        prompt_hint = str(settings.get("prompt_hint") or "")
        privacy_mode = str(settings.get("privacy_mode") or "warn")
        finalist_target = int(settings.get("finalist_target", 25))
        audit_cap = max(finalist_target * 2, 40)

        ordered = _interleave_by_album(rows)
        per_sheet = GRID_ROWS * GRID_COLS
        sheets = [ordered[i : i + per_sheet] for i in range(0, len(ordered), per_sheet)]
        batches = [sheets[i : i + sheets_per_call] for i in range(0, len(sheets), sheets_per_call)]

        totals = {"winners": 0, "privacy_rejected": 0, "eliminated": 0, "sheets": len(sheets), "calls": len(batches)}
        with ThreadPoolExecutor(max_workers=cfg.stage2_workers) as ex:
            future_map = {
                ex.submit(
                    _process_sheet_batch,
                    db,
                    cfg,
                    client,
                    cat,
                    prompt_hint,
                    privacy_mode,
                    1,
                    b_idx,
                    batch,
                    model,
                    "1 to 2",
                    emitter,
                ): len(batch)
                for b_idx, batch in enumerate(batches, start=1)
            }
            for fut in as_completed(future_map):
                res = fut.result()
                completed_sheets += future_map[fut]
                totals["winners"] += res["winners"]
                totals["privacy_rejected"] += res["privacy_rejected"]
                totals["eliminated"] += res["eliminated"]
                if emitter:
                    emitter.progress(
                        "stage2",
                        completed_sheets,
                        max(1, total_sheets),
                        detail=f"Stage 2 [{cat}] winners={totals['winners']}",
                        category=cat,
                        metrics=totals,
                    )

        winners = db.fetch_by_status("stage2_winner", category=cat, order_by="local_score DESC")
        if len(winners) > audit_cap:
            ranked = sorted(
                winners,
                key=lambda r: (1 if r["stage2_tier"] == "strong" else 0, float(r["local_score"] or 0.0)),
                reverse=True,
            )
            overflow = ranked[audit_cap:]
            if overflow:
                conn = db.conn
                conn.executemany(
                    """
                    UPDATE photos
                    SET stage_status = 'stage2_eliminated',
                        reject_reason = 'stage2_cap_trim',
                        updated_at = strftime('%s','now')
                    WHERE id = ?
                    """,
                    [(int(r["id"]),) for r in overflow],
                )
                conn.commit()
            winners = ranked[:audit_cap]

        summary[cat] = {"round1": totals, "final_winners": len(winners)}

    if emitter:
        emitter.progress("stage2", max(1, total_sheets), max(1, total_sheets), detail="Stage 2 complete")
        emitter.stage_done("stage2", summary)
    return summary
