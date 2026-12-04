from __future__ import annotations

import io
import json
import sqlite3
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import numpy as np
from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:
    pass

from .config import PipelineConfig
from .db import CuratorDB
from .events import EventEmitter
from .vlm_client import UniversalVisionClient

STAGE3_AUDIT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "portfolio_score": {"type": "number"},
        "technical_sharpness": {"type": "number"},
        "has_watermark": {"type": "boolean"},
        "has_identifiable_front_face": {"type": "boolean"},
        "is_wide_or_atmospheric": {"type": "boolean"},
        "subject_type": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": [
        "portfolio_score",
        "technical_sharpness",
        "has_watermark",
        "has_identifiable_front_face",
        "is_wide_or_atmospheric",
        "subject_type",
        "reason",
    ],
    "additionalProperties": False,
}

STAGE3_CAPTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title_en": {"type": "string"},
        "title_zh": {"type": "string"},
        "location_en": {"type": "string"},
        "location_zh": {"type": "string"},
        "caption_en": {"type": "string"},
        "caption_zh": {"type": "string"},
        "tags": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "title_en",
        "title_zh",
        "location_en",
        "location_zh",
        "caption_en",
        "caption_zh",
        "tags",
    ],
    "additionalProperties": False,
}


def _encode_single_jpeg(filepath: str, max_edge: int, quality: int = 88) -> bytes:
    with Image.open(filepath) as raw:
        img = ImageOps.exif_transpose(raw)
        if img.mode != "RGB":
            img = img.convert("RGB")
        img.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        return buf.getvalue()


def _build_audit_prompt(row: sqlite3.Row, privacy_mode: str, prompt_hint: str) -> str:
    cat = row["category"]
    hint_line = f"User curation preference: {prompt_hint}\n" if prompt_hint else ""
    if privacy_mode == "strict":
        privacy = (
            "STRICT PRIVACY RULE: Set has_identifiable_front_face=true if ANY person's face is clearly "
            "recognizable looking toward or near the camera."
        )
    elif privacy_mode == "warn":
        privacy = (
            "PRIVACY CHECK: Set has_identifiable_front_face=true only if a distracting stranger's close front face dominates the frame."
        )
    else:
        privacy = "Portraits and people are allowed when part of an intentional strong photograph."

    return (
        "Inspect this full-resolution candidate photo for a curated photography portfolio.\n"
        f"Metadata context: category={cat}, album={row['album']}, date={row['date_str'] or 'unknown'}.\n"
        f"{hint_line}"
        f"{privacy}\n"
        "Also check carefully for ANY text watermark/corner logo (has_watermark=true) and true focus sharpness.\n"
        "Scoring rubric (1.0-10.0, use the full scale honestly):\n"
        "- 9.2-10.0: Gallery centerpiece — remarkable light, storytelling, composition, crisp detail.\n"
        "- 8.0-9.1: Strong portfolio piece — cohesive mood, deliberate framing, polished execution.\n"
        "- 6.5-7.9: Solid good photo, minor flaws.\n"
        "- Below 6.5: Casual snapshot, cluttered background, flat light, soft focus, or uninspiring subject.\n"
        "Respond strictly matching the JSON schema."
    )


def _audit_one(
    db: CuratorDB,
    client: UniversalVisionClient,
    row: sqlite3.Row,
    model: str,
    privacy_mode: str,
    prompt_hint: str,
) -> tuple[int, str]:
    pid = int(row["id"])
    raw_bytes = _encode_single_jpeg(row["filepath"], max_edge=1024, quality=88)
    prompt = _build_audit_prompt(row, privacy_mode=privacy_mode, prompt_hint=prompt_hint)
    res = client.call_json_schema(
        stage="stage3_audit",
        model=model,
        prompt=prompt,
        image_bytes_list=[raw_bytes],
        schema_name="stage3_portfolio_audit",
        schema=STAGE3_AUDIT_SCHEMA,
        max_tokens=300,
        temperature=0.1,
    )

    score = float(res["portfolio_score"])
    sharpness = float(res["technical_sharpness"])
    has_wm = bool(res["has_watermark"])
    has_face = bool(res["has_identifiable_front_face"])
    subject = str(res["subject_type"])[:120]
    reason = str(res["reason"])[:400]

    if privacy_mode == "strict" and has_face:
        status = "privacy_rejected"
        reject_reason = "stage3_front_face"
    elif has_wm:
        status = "stage3_rejected"
        reject_reason = "stage3_watermark"
    elif sharpness < 6.0 or score < 6.5:
        status = "stage3_rejected"
        reject_reason = "stage3_low_score_or_soft"
    else:
        status = "stage3_audited"
        reject_reason = None

    conn = db.conn
    conn.execute(
        """
        UPDATE photos SET
            stage3_score = ?,
            stage3_sharpness = ?,
            stage3_has_watermark = ?,
            stage3_has_front_face = ?,
            stage3_subject = ?,
            stage3_reason = ?,
            stage_status = ?,
            reject_reason = ?,
            updated_at = strftime('%s','now')
        WHERE id = ?
        """,
        (score, sharpness, int(has_wm), int(has_face), subject, reason, status, reject_reason, pid),
    )
    conn.commit()
    return (pid, status)


def run_stage3a_audit(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
) -> dict[str, dict[str, int]]:
    client = UniversalVisionClient(db=db, api_config=cfg.api)
    cat_settings = cfg.category_settings()
    cats = sorted(set(db.fetch_categories()) | set(cat_settings.keys()))
    summary: dict[str, dict[str, int]] = {}
    model = cfg.api.stage3_model

    all_winners = [(cat, db.fetch_by_status("stage2_winner", category=cat, order_by="local_score DESC")) for cat in cats]
    total_audit = sum(len(rows) for _, rows in all_winners)
    done_audit = 0

    for cat, rows in all_winners:
        counts = {"total": len(rows), "audited": 0, "privacy_rejected": 0, "rejected": 0}
        if not rows:
            summary[cat] = counts
            continue

        settings = cat_settings.get(cat, {})
        privacy_mode = str(settings.get("privacy_mode") or "warn")
        prompt_hint = str(settings.get("prompt_hint") or "")

        with ThreadPoolExecutor(max_workers=cfg.stage3_workers) as ex:
            futures = [
                ex.submit(_audit_one, db, client, row, model, privacy_mode, prompt_hint)
                for row in rows
            ]
            for fut in as_completed(futures):
                _, status = fut.result()
                done_audit += 1
                if status == "stage3_audited":
                    counts["audited"] += 1
                elif status == "privacy_rejected":
                    counts["privacy_rejected"] += 1
                else:
                    counts["rejected"] += 1
                if emitter and (done_audit % 4 == 0 or done_audit == total_audit):
                    emitter.progress(
                        "stage3",
                        done_audit,
                        max(1, total_audit * (2 if cfg.enable_captions else 1)),
                        detail=f"Auditing [{cat}] {done_audit}/{total_audit}",
                        category=cat,
                    )

        summary[cat] = counts

    return summary


def run_stage3b_mmr(db: CuratorDB, cfg: PipelineConfig) -> dict[str, int]:
    cat_settings = cfg.category_settings()
    cats = sorted(set(db.fetch_categories()) | set(cat_settings.keys()))
    selected_counts: dict[str, int] = {}
    conn = db.conn
    mmr_lambda = cfg.mmr_lambda

    for cat in cats:
        pool = db.fetch_by_status(
            ["stage3_audited", "finalist"],
            category=cat,
            order_by="stage3_score DESC, local_score DESC",
        )
        if not pool:
            selected_counts[cat] = 0
            continue

        settings = cat_settings.get(cat, {})
        target = int(settings.get("finalist_target", 25))
        album_cap = int(settings.get("album_cap", 3))

        scores = np.array([float(r["stage3_score"] or r["local_score"] or 0.0) for r in pool], dtype=np.float32)
        rel = np.clip((scores - 5.0) / 5.0, 0.0, 1.0)

        has_embs = all(r["embedding"] is not None for r in pool)
        if has_embs:
            embs = []
            for r in pool:
                vec = np.frombuffer(r["embedding"], dtype=np.float16).astype(np.float32)
                norm = np.linalg.norm(vec)
                embs.append(vec / max(norm, 1e-6))
            sim_mat = np.vstack(embs) @ np.vstack(embs).T
        else:
            sim_mat = None

        chosen_indices: list[int] = []
        remaining = list(range(len(pool)))
        album_counts: dict[str, int] = defaultdict(int)

        while remaining and len(chosen_indices) < target:
            best_idx: int | None = None
            best_mmr = -1e9
            for idx in remaining:
                if album_counts[pool[idx]["album"]] >= album_cap:
                    continue
                if not chosen_indices or sim_mat is None:
                    mmr_val = float(rel[idx])
                else:
                    max_sim = float(np.max(sim_mat[idx, chosen_indices]))
                    mmr_val = mmr_lambda * float(rel[idx]) - (1.0 - mmr_lambda) * max_sim
                if mmr_val > best_mmr:
                    best_mmr = mmr_val
                    best_idx = idx
            if best_idx is None:
                break
            chosen_indices.append(best_idx)
            remaining.remove(best_idx)
            album_counts[pool[best_idx]["album"]] += 1

        chosen_set = set(chosen_indices)
        updates: list[tuple[Any, ...]] = [
            ("finalist", rank, int(pool[idx]["id"])) for rank, idx in enumerate(chosen_indices, start=1)
        ]
        for idx in range(len(pool)):
            if idx not in chosen_set:
                updates.append(("stage3_audited", None, int(pool[idx]["id"])))

        conn.executemany(
            """
            UPDATE photos SET
                stage_status = ?,
                mmr_rank = ?,
                updated_at = strftime('%s','now')
            WHERE id = ?
            """,
            updates,
        )
        conn.commit()
        selected_counts[cat] = len(chosen_indices)

    return selected_counts


def _caption_one(
    db: CuratorDB,
    client: UniversalVisionClient,
    row: sqlite3.Row,
    model: str,
) -> int:
    pid = int(row["id"])
    raw_bytes = _encode_single_jpeg(row["filepath"], max_edge=1024, quality=86)
    prompt = (
        "Write concise editorial gallery metadata for this selected portfolio photograph.\n"
        f"Context: category={row['category']}, album={row['album']}, date={row['date_str'] or 'unknown'}, "
        f"subject={row['stage3_subject'] or ''}.\n"
        "- title_en: short evocative 3-6 word English title.\n"
        "- title_zh: concise natural Chinese title.\n"
        "- location_en / location_zh: accurate place/venue inferred from context & image.\n"
        "- caption_en / caption_zh: 1-2 grounded editorial sentences (do not invent places).\n"
        "- tags: 3-5 lowercase hyphenated English tags.\n"
        "Respond strictly matching the JSON schema."
    )
    res = client.call_json_schema(
        stage="stage3_caption",
        model=model,
        prompt=prompt,
        image_bytes_list=[raw_bytes],
        schema_name="stage3_bilingual_caption",
        schema=STAGE3_CAPTION_SCHEMA,
        max_tokens=360,
        temperature=0.3,
    )
    tags = [str(t).strip().lower().replace(" ", "-") for t in (res.get("tags") or []) if str(t).strip()][:5]

    conn = db.conn
    conn.execute(
        """
        UPDATE photos SET
            title_en = ?,
            title_zh = ?,
            location_en = ?,
            location_zh = ?,
            caption_en = ?,
            caption_zh = ?,
            tags_json = ?,
            updated_at = strftime('%s','now')
        WHERE id = ?
        """,
        (
            str(res["title_en"]).strip(),
            str(res["title_zh"]).strip(),
            str(res["location_en"]).strip(),
            str(res["location_zh"]).strip(),
            str(res["caption_en"]).strip(),
            str(res["caption_zh"]).strip(),
            json.dumps(tags, ensure_ascii=False),
            pid,
        ),
    )
    conn.commit()
    return pid


def run_stage3c_captions(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
) -> int:
    if not cfg.enable_captions:
        return 0

    client = UniversalVisionClient(db=db, api_config=cfg.api)
    rows = db.conn.execute(
        """
        SELECT * FROM photos
        WHERE (stage_status = 'finalist' OR human_decision = 'approved')
          AND (caption_en IS NULL OR caption_en = '')
        ORDER BY category, COALESCE(mmr_rank, 9999) ASC
        """
    ).fetchall()
    if not rows:
        return 0

    done = 0
    model = cfg.api.caption_model or cfg.api.stage3_model
    with ThreadPoolExecutor(max_workers=cfg.stage3_workers) as ex:
        futures = [ex.submit(_caption_one, db, client, row, model) for row in rows]
        for fut in as_completed(futures):
            fut.result()
            done += 1
            if emitter:
                emitter.progress("stage3", done, len(rows), detail=f"Writing bilingual captions ({done}/{len(rows)})")
    return done


def run_stage3(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
) -> dict[str, Any]:
    if cfg.api.format == "local_only":
        from .stage1_local import run_local_finalists

        fin = run_local_finalists(db, cfg, emitter=emitter)
        return {"audit": {}, "finalists": fin, "captioned": 0, "mode": "local_only"}

    if emitter:
        emitter.stage_start("stage3", total=100, detail=f"Running Stage 3 audit & MMR with {cfg.api.stage3_model}...")
    audit_res = run_stage3a_audit(db, cfg, emitter=emitter)
    mmr_res = run_stage3b_mmr(db, cfg)
    captioned = run_stage3c_captions(db, cfg, emitter=emitter)
    summary = {"audit": audit_res, "finalists": mmr_res, "captioned": captioned}
    if emitter:
        emitter.progress("stage3", 100, 100, detail=f"Stage 3 complete: {mmr_res}")
        emitter.stage_done("stage3", summary)
    return summary
