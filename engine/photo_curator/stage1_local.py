from __future__ import annotations

import math
import sqlite3
import threading
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any

import cv2
import imagehash
import numpy as np
from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
    HAS_HEIF = True
except Exception:
    HAS_HEIF = False

from .config import (
    BURST_WINDOW_SEC,
    DHASH_MAX_DIST,
    FACE_CONF_MIN,
    FACE_REJECT_AREA_RATIO,
    FACE_REJECT_H_RATIO,
    FACE_WARN_H_RATIO,
    JUNK_PROMPTS,
    LAION_AESTHETIC_URL,
    PHASH_BURST_DIST,
    YUNET_MODEL_URL,
    PipelineConfig,
    build_category_prompts,
    default_cpu_workers,
)
from .db import CuratorDB
from .events import EventEmitter

_thread_local = threading.local()


def has_clip_stack() -> bool:
    try:
        import open_clip  # noqa: F401
        import torch  # noqa: F401

        return True
    except Exception:
        return False


def ensure_local_models(cfg: PipelineConfig, need_laion: bool = False, emitter: EventEmitter | None = None) -> dict[str, bool]:
    cfg.ensure_dirs()
    yunet = cfg.yunet_model_path()
    laion = cfg.laion_model_path()
    if not yunet.exists():
        if emitter:
            emitter.log(f"Downloading YuNet face detector to {yunet} ...", stage="stage1a")
        urllib.request.urlretrieve(YUNET_MODEL_URL, yunet)
    if need_laion and not laion.exists():
        if emitter:
            emitter.log(f"Downloading LAION Aesthetic v2 weights to {laion} ...", stage="stage1b")
        urllib.request.urlretrieve(LAION_AESTHETIC_URL, laion)
    return {"yunet": yunet.exists(), "laion": laion.exists()}


def _get_yunet_detector(yunet_path: str) -> Any:
    det = getattr(_thread_local, "yunet", None)
    if det is None:
        det = cv2.FaceDetectorYN.create(
            yunet_path,
            "",
            (320, 320),
            score_threshold=0.65,
            nms_threshold=0.3,
            top_k=5000,
        )
        _thread_local.yunet = det
    return det


def _extract_exif_datetime(img: Image.Image) -> tuple[str, str]:
    try:
        exif = img.getexif()
        if not exif:
            return ("", "")
        dt_raw = exif.get(36867) or exif.get(306) or ""
        if not isinstance(dt_raw, str):
            return ("", "")
        dt_raw = dt_raw.strip()
        if len(dt_raw) >= 10 and dt_raw[4] == ":" and dt_raw[7] == ":":
            date_part = dt_raw[:10].replace(":", "-")
            return (dt_raw, date_part)
        return (dt_raw, "")
    except Exception:
        return ("", "")


def _parse_exif_ts(exif_dt: str | None) -> float | None:
    if not exif_dt:
        return None
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(exif_dt[:19], fmt).timestamp()
        except ValueError:
            continue
    return None


def _compute_patch_sharpness_and_exposure(rgb_np: np.ndarray) -> tuple[float, float, float, float]:
    gray = cv2.cvtColor(rgb_np, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape

    lap_vals: list[float] = []
    ten_vals: list[float] = []
    gx_full = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy_full = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad2_full = gx_full * gx_full + gy_full * gy_full

    for r in range(4):
        y0 = (r * h) // 4
        y1 = ((r + 1) * h) // 4
        for c in range(4):
            x0 = (c * w) // 4
            x1 = ((c + 1) * w) // 4
            if y1 - y0 < 16 or x1 - x0 < 16:
                continue
            patch = gray[y0:y1, x0:x1]
            lap_vals.append(float(cv2.Laplacian(patch, cv2.CV_64F).var()))
            ten_vals.append(float(np.mean(grad2_full[y0:y1, x0:x1])))

    if lap_vals:
        lap_vals.sort(reverse=True)
        ten_vals.sort(reverse=True)
        top_k = max(1, len(lap_vals) // 4)
        sharpness = float(np.mean(lap_vals[:top_k]))
        tenengrad = float(np.mean(ten_vals[:top_k]))
    else:
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        tenengrad = float(np.mean(grad2_full))

    blown_pct = float(np.mean(gray > 250))
    crushed_pct = float(np.mean(gray < 8))
    p5, p95 = np.percentile(gray, [5, 95])
    dyn_range = float(p95 - p5)
    mean_luma = float(np.mean(gray))

    exp_score = 10.0
    if blown_pct > 0.25:
        exp_score -= min(5.0, (blown_pct - 0.25) * 14.0)
    if crushed_pct > 0.35:
        exp_score -= min(4.5, (crushed_pct - 0.35) * 12.0)
    if mean_luma < 25.0:
        exp_score -= min(4.5, (25.0 - mean_luma) * 0.2)
    elif mean_luma > 235.0:
        exp_score -= min(4.5, (mean_luma - 235.0) * 0.25)
    if dyn_range < 45.0:
        exp_score -= min(3.5, (45.0 - dyn_range) * 0.1)
    exp_score = max(0.0, min(10.0, exp_score))

    r_ch = rgb_np[:, :, 0].astype(np.float32)
    g_ch = rgb_np[:, :, 1].astype(np.float32)
    b_ch = rgb_np[:, :, 2].astype(np.float32)
    rg = r_ch - g_ch
    yb = 0.5 * (r_ch + g_ch) - b_ch
    std_root = math.sqrt(float(np.std(rg) ** 2 + np.std(yb) ** 2))
    mean_root = math.sqrt(float(np.mean(rg) ** 2 + np.mean(yb) ** 2))
    colorfulness = std_root + 0.3 * mean_root

    sharp_norm = min(
        10.0,
        (math.log1p(sharpness) / math.log1p(650.0)) * 9.0
        + (math.log1p(tenengrad) / math.log1p(12000.0)) * 1.5,
    )
    color_norm = min(10.0, colorfulness / 9.0)
    tech_score = max(0.0, min(10.0, 0.50 * sharp_norm + 0.35 * exp_score + 0.15 * color_norm))
    return (sharpness, exp_score, colorfulness, tech_score)


def _detect_front_faces(rgb_np: np.ndarray, yunet_path: str) -> tuple[int, float, float, float, int, int]:
    h, w = rgb_np.shape[:2]
    scale = min(1.0, 640.0 / max(h, w))
    fw = max(32, int(round(w * scale)))
    fh = max(32, int(round(h * scale)))
    resized = cv2.resize(rgb_np, (fw, fh), interpolation=cv2.INTER_AREA) if scale < 1.0 else rgb_np
    bgr = np.ascontiguousarray(resized[:, :, ::-1])

    det = _get_yunet_detector(yunet_path)
    det.setInputSize((fw, fh))
    _, faces = det.detect(bgr)

    if faces is None or len(faces) == 0:
        return (0, 0.0, 0.0, 0.0, 0, 0)

    face_count = 0
    max_h_ratio = 0.0
    max_area_ratio = 0.0
    max_conf = 0.0
    clear_front = 0
    privacy_warn = 0

    for f in faces:
        conf = float(f[14])
        if conf < FACE_CONF_MIN:
            continue
        face_count += 1
        bw = max(0.0, float(f[2]))
        bh = max(0.0, float(f[3]))
        h_ratio = bh / fh
        area_ratio = (bw * bh) / (fw * fh)
        max_h_ratio = max(max_h_ratio, h_ratio)
        max_area_ratio = max(max_area_ratio, area_ratio)
        max_conf = max(max_conf, conf)

        le_x, re_x, nose_x = float(f[4]), float(f[6]), float(f[8])
        min_eye = min(le_x, re_x)
        max_eye = max(le_x, re_x)
        eye_span = max(max_eye - min_eye, 1.0)
        frontal_landmarks = (min_eye - 0.15 * eye_span) <= nose_x <= (max_eye + 0.15 * eye_span)

        if (h_ratio >= FACE_REJECT_H_RATIO or area_ratio >= FACE_REJECT_AREA_RATIO) and (
            frontal_landmarks or conf >= 0.82
        ):
            clear_front = 1
        if h_ratio >= FACE_WARN_H_RATIO:
            privacy_warn = 1

    return (face_count, max_h_ratio, max_area_ratio, max_conf, clear_front, privacy_warn)


def _process_stage1a_row(
    row: sqlite3.Row,
    cfg: PipelineConfig,
    yunet_path: str,
) -> tuple[Any, ...]:
    pid = int(row["id"])
    filepath = row["filepath"]
    privacy_mode = str(row["privacy_mode"] or "warn")
    now = time.time()

    try:
        with Image.open(filepath) as raw:
            orig_w, orig_h = raw.size
            exif_dt, exif_date = _extract_exif_datetime(raw)
            try:
                exif_orient = raw.getexif().get(274, 1)
            except Exception:
                exif_orient = 1
            if exif_orient in (5, 6, 7, 8):
                w, h = orig_h, orig_w
            else:
                w, h = orig_w, orig_h

            aspect = round(w / max(h, 1), 4)
            orient = "landscape" if w > h * 1.05 else ("portrait" if h > w * 1.05 else "square")

            if min(w, h) < cfg.min_short_edge:
                return (
                    w, h, aspect, orient, exif_dt, exif_date, exif_date,
                    None, None, 0.0, 0.0, 0.0, 0.0,
                    0, 0.0, 0.0, 0.0, 0, 0,
                    "tech_rejected", "too_small", now, pid,
                )

            if raw.format == "JPEG":
                raw.draft("RGB", (1024, 1024))
            work = ImageOps.exif_transpose(raw)
            if work.mode != "RGB":
                work = work.convert("RGB")
            work.thumbnail((1024, 1024), Image.Resampling.BILINEAR)
            dhash_str = str(imagehash.dhash(work))
            phash_str = str(imagehash.phash(work))
            rgb_np = np.asarray(work, dtype=np.uint8)
    except Exception:
        return (
            None, None, None, None, "", "", "",
            None, None, 0.0, 0.0, 0.0, 0.0,
            0, 0.0, 0.0, 0.0, 0, 0,
            "tech_rejected", "corrupt_unreadable", now, pid,
        )

    sharpness, exp_score, colorfulness, tech_score = _compute_patch_sharpness_and_exposure(rgb_np)

    if privacy_mode in ("strict", "warn") and yunet_path:
        face_count, max_h_r, max_a_r, max_conf, clear_front, priv_warn = _detect_front_faces(
            rgb_np, yunet_path
        )
    else:
        face_count, max_h_r, max_a_r, max_conf, clear_front, priv_warn = (0, 0.0, 0.0, 0.0, 0, 0)

    if sharpness < cfg.min_patch_sharpness:
        status = "tech_rejected"
        reason = "blurry"
    elif exp_score < 2.0:
        status = "tech_rejected"
        reason = "bad_exposure"
    elif privacy_mode == "strict" and clear_front == 1:
        status = "privacy_rejected"
        reason = "clear_front_face"
    else:
        status = "stage1a_ok"
        reason = None

    return (
        w, h, aspect, orient, exif_dt, exif_date, exif_date,
        dhash_str, phash_str, sharpness, exp_score, colorfulness, tech_score,
        face_count, max_h_r, max_a_r, max_conf, clear_front, priv_warn,
        status, reason, now, pid,
    )


def run_stage1a_cpu(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
) -> dict[str, int]:
    need_faces = any(s.privacy_mode in ("strict", "warn") for s in cfg.sources)
    yunet_path = ""
    if need_faces:
        ensure_local_models(cfg, need_laion=False, emitter=emitter)
        if cfg.yunet_model_path().exists():
            yunet_path = str(cfg.yunet_model_path())

    cv2.setNumThreads(1)
    rows = db.fetch_by_status("ingested", order_by="id ASC")
    total = len(rows)
    if emitter:
        emitter.stage_start("stage1a", total=total, detail=f"Analyzing {total} images on CPU...")
    if not rows:
        if emitter:
            emitter.stage_done("stage1a", {"processed": 0, "ok": 0, "tech_rejected": 0, "privacy_rejected": 0})
        return {"processed": 0, "ok": 0, "tech_rejected": 0, "privacy_rejected": 0}

    max_workers = default_cpu_workers(cfg.cpu_workers)
    counts = {"processed": 0, "ok": 0, "tech_rejected": 0, "privacy_rejected": 0}
    batch: list[tuple[Any, ...]] = []

    def _job(r: sqlite3.Row) -> tuple[Any, ...]:
        return _process_stage1a_row(r, cfg, yunet_path)

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        for res in ex.map(_job, rows, chunksize=8):
            counts["processed"] += 1
            st = res[19]
            if st == "stage1a_ok":
                counts["ok"] += 1
            elif st == "privacy_rejected":
                counts["privacy_rejected"] += 1
            else:
                counts["tech_rejected"] += 1
            batch.append(res)
            if len(batch) >= 128:
                db.update_stage1a_batch(batch)
                batch.clear()
                if emitter:
                    emitter.progress(
                        "stage1a",
                        counts["processed"],
                        total,
                        detail=f"Stage 1A: {counts['processed']}/{total} (ok={counts['ok']}, privacy_rej={counts['privacy_rejected']})",
                        metrics=counts,
                    )

    if batch:
        db.update_stage1a_batch(batch)

    if emitter:
        emitter.progress(
            "stage1a",
            total,
            total,
            detail=f"Stage 1A complete: ok={counts['ok']}, rejected={counts['tech_rejected']}, privacy={counts['privacy_rejected']}",
            metrics=counts,
        )
        emitter.stage_done("stage1a", counts)
    return counts


def run_stage1a_dedup(db: CuratorDB, emitter: EventEmitter | None = None) -> int:
    rows = db.fetch_by_status("stage1a_ok", order_by="tech_score DESC, id ASC")
    if not rows:
        return 0

    by_bucket: dict[tuple[str, str], list[sqlite3.Row]] = defaultdict(list)
    for r in rows:
        by_bucket[(r["category"], r["album"])].append(r)

    now = time.time()
    dup_updates: list[tuple[Any, ...]] = []

    for (_cat, _alb), items in by_bucket.items():
        kept: list[tuple[int, int, int, float | None]] = []
        for r in items:
            pid = int(r["id"])
            try:
                dh = int(r["dhash"], 16)
                ph = int(r["phash"], 16)
            except (TypeError, ValueError):
                continue
            ts = _parse_exif_ts(r["exif_datetime"])

            dup_of: int | None = None
            for k_pid, k_dh, k_ph, k_ts in kept:
                if (dh ^ k_dh).bit_count() <= DHASH_MAX_DIST:
                    dup_of = k_pid
                    break
                if ts is not None and k_ts is not None and abs(ts - k_ts) <= BURST_WINDOW_SEC:
                    if (ph ^ k_ph).bit_count() <= PHASH_BURST_DIST:
                        dup_of = k_pid
                        break

            if dup_of is not None:
                dup_updates.append(("dedup_hash", "near_duplicate_hash", dup_of, now, pid))
            else:
                kept.append((pid, dh, ph, ts))

    if dup_updates:
        db.update_dedup_batch(dup_updates)

    if emitter:
        emitter.log(f"Perceptual hash dedup collapsed {len(dup_updates)} duplicates.", stage="stage1a")
    return len(dup_updates)


def _worker_init_heif(_worker_id: int) -> None:
    if HAS_HEIF:
        pillow_heif.register_heif_opener()


def run_stage1b_gpu(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
) -> dict[str, Any]:
    rows = db.fetch_by_status("stage1a_ok", order_by="id ASC")
    total = len(rows)
    if emitter:
        emitter.stage_start("stage1b", total=total, detail=f"Scoring aesthetics for {total} images...")

    if not rows:
        if emitter:
            emitter.stage_done("stage1b", {"scored": 0, "mode": "empty"})
        return {"scored": 0, "mode": "empty"}

    if not has_clip_stack():
        # Graceful CPU NR-IQA fallback when torch / open_clip are not installed
        now = time.time()
        updates = [
            (None, 0.0, 0.5, float(r["tech_score"] or 0.0), None, "stage1_scored", now, int(r["id"]))
            for r in rows
        ]
        db.update_stage1b_batch(updates)
        if emitter:
            emitter.log(
                "PyTorch/open_clip not installed; using fast local technical quality score fallback.",
                level="warn",
                stage="stage1b",
            )
            emitter.progress("stage1b", total, total, detail=f"Scored {total} images (NR-IQA fallback)")
            emitter.stage_done("stage1b", {"scored": len(updates), "mode": "tech_fallback"})
        return {"scored": len(updates), "mode": "tech_fallback"}

    import open_clip
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    from torch.utils.data import DataLoader, Dataset

    class LAIONAestheticMLP(nn.Module):
        def __init__(self, input_size: int = 768) -> None:
            super().__init__()
            self.layers = nn.Sequential(
                nn.Linear(input_size, 1024),
                nn.Dropout(0.2),
                nn.Linear(1024, 128),
                nn.Dropout(0.2),
                nn.Linear(128, 64),
                nn.Dropout(0.1),
                nn.Linear(64, 16),
                nn.Linear(16, 1),
            )

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.layers(x)

    class ClipPhotoDataset(Dataset):
        def __init__(self, row_list: list[sqlite3.Row], preprocess_fn: Any) -> None:
            self.items = [
                (int(r["id"]), r["filepath"], r["category"], float(r["tech_score"] or 0.0))
                for r in row_list
            ]
            self.preprocess = preprocess_fn

        def __len__(self) -> int:
            return len(self.items)

        def __getitem__(self, index: int) -> tuple[int, str, float, Any]:
            pid, filepath, cat, tech_score = self.items[index]
            try:
                with Image.open(filepath) as raw:
                    if raw.format == "JPEG":
                        raw.draft("RGB", (512, 512))
                    img = ImageOps.exif_transpose(raw)
                    if img.mode != "RGB":
                        img = img.convert("RGB")
                    img.thumbnail((512, 512), Image.Resampling.BILINEAR)
                    tensor = self.preprocess(img)
                    return (pid, cat, tech_score, tensor)
            except Exception:
                return (pid, cat, tech_score, None)

    def collate_valid(batch: list[tuple[int, str, float, Any]]):
        valid = [b for b in batch if b[3] is not None]
        failed = [b[0] for b in batch if b[3] is None]
        if not valid:
            return ([], [], [], None, failed)
        return (
            [b[0] for b in valid],
            [b[1] for b in valid],
            [b[2] for b in valid],
            torch.stack([b[3] for b in valid], dim=0),
            failed,
        )

    ensure_local_models(cfg, need_laion=True, emitter=emitter)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if emitter:
        emitter.log(f"Loading CLIP ViT-L-14 + LAION Aesthetic v2 on {device}...", stage="stage1b")

    model, _, preprocess = open_clip.create_model_and_transforms("ViT-L-14-quickgelu", pretrained="openai")
    model = model.to(device).eval()

    mlp = LAIONAestheticMLP(768)
    sd = torch.load(cfg.laion_model_path(), map_location="cpu", weights_only=True)
    mlp.load_state_dict(sd, strict=True)
    mlp = mlp.to(device).eval()

    cat_settings = cfg.category_settings()
    categories_in_rows = sorted({str(r["category"]) for r in rows})
    tokenizer = open_clip.get_tokenizer("ViT-L-14-quickgelu")
    with torch.no_grad():
        cat_text_feats: dict[str, torch.Tensor] = {}
        for cat in categories_in_rows:
            hint = str((cat_settings.get(cat) or {}).get("prompt_hint") or "")
            prompts = build_category_prompts(cat, hint)
            toks = tokenizer(prompts).to(device)
            cat_text_feats[cat] = F.normalize(model.encode_text(toks).float(), dim=-1)

        junk_feats = F.normalize(model.encode_text(tokenizer(JUNK_PROMPTS).to(device)).float(), dim=-1)

    ds = ClipPhotoDataset(rows, preprocess)
    dl_workers = 0 if len(rows) < 64 else 4
    loader = DataLoader(
        ds,
        batch_size=cfg.gpu_batch_size,
        shuffle=False,
        num_workers=dl_workers,
        pin_memory=(device == "cuda"),
        collate_fn=collate_valid,
        worker_init_fn=_worker_init_heif if dl_workers > 0 else None,
    )

    scored = 0
    now = time.time()
    db_batch: list[tuple[Any, ...]] = []
    fail_batch: list[tuple[Any, ...]] = []

    with torch.no_grad():
        for pids, cats, techs, tensors, failed in loader:
            for fpid in failed:
                fail_batch.append(("tech_rejected", "corrupt_clip_decode", now, fpid))
            if tensors is None or len(pids) == 0:
                continue

            tensors = tensors.to(device, non_blocking=True)
            if device == "cuda":
                with torch.amp.autocast("cuda", dtype=torch.float16):
                    img_feats = model.encode_image(tensors)
            else:
                img_feats = model.encode_image(tensors)

            img_feats_f = F.normalize(img_feats.float(), dim=-1)
            aesthetic_preds = mlp(img_feats_f).squeeze(-1).cpu().numpy()
            junk_sims = (img_feats_f @ junk_feats.T).max(dim=-1).values.cpu().numpy()

            cat_sims_map: dict[str, np.ndarray] = {}
            for cat, tf in cat_text_feats.items():
                sims = img_feats_f @ tf.T
                top2 = torch.topk(sims, k=min(2, tf.shape[0]), dim=-1).values.mean(dim=-1)
                cat_sims_map[cat] = top2.cpu().numpy()

            embs_fp16 = img_feats_f.half().cpu().numpy()
            for idx, pid in enumerate(pids):
                cat = cats[idx]
                tech = techs[idx]
                aes = float(aesthetic_preds[idx])
                junk = float(junk_sims[idx])
                fit = float(cat_sims_map[cat][idx])
                local_score = 0.55 * aes + 0.25 * tech + 20.0 * (fit - junk)
                db_batch.append(
                    (aes, junk, fit, local_score, embs_fp16[idx].tobytes(), "stage1_scored", now, pid)
                )
                scored += 1

            if len(db_batch) >= 128:
                db.update_stage1b_batch(db_batch)
                db_batch.clear()
                if emitter:
                    emitter.progress(
                        "stage1b",
                        scored + len(fail_batch),
                        total,
                        detail=f"CLIP/LAION scored {scored}/{total} on {device}",
                    )
            if len(fail_batch) >= 64:
                db.update_status_batch(fail_batch)
                fail_batch.clear()

    if db_batch:
        db.update_stage1b_batch(db_batch)
    if fail_batch:
        db.update_status_batch(fail_batch)

    if emitter:
        emitter.progress("stage1b", total, total, detail=f"Scored {scored} photos on {device}")
        emitter.stage_done("stage1b", {"scored": scored, "device": device, "mode": "clip_laion"})
    return {"scored": scored, "device": device, "mode": "clip_laion"}


def run_stage1c_semdedup_and_funnel(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
) -> dict[str, Any]:
    rows = db.fetch_by_status("stage1_scored", order_by="local_score DESC")
    total = len(rows)
    if emitter:
        emitter.stage_start("stage1c", total=total, detail="Applying semantic deduplication & album balancing...")

    if not rows:
        if emitter:
            emitter.stage_done("stage1c", {"candidates": {}})
        return {"candidates": {}, "junk_rejected": 0, "sem_dedup": 0}

    now = time.time()
    junk_updates: list[tuple[Any, ...]] = []
    clean_by_cat_album: dict[str, dict[str, list[sqlite3.Row]]] = defaultdict(lambda: defaultdict(list))

    for r in rows:
        pid = int(r["id"])
        has_clip = r["aesthetic_score"] is not None
        if has_clip:
            aes = float(r["aesthetic_score"] or 0.0)
            junk = float(r["junk_score"] or 0.0)
            fit = float(r["portfolio_fit"] or 0.0)
            if junk > fit + 0.035 or aes < 4.5:
                junk_updates.append(("junk_rejected", "clip_junk_or_low_aesthetic", now, pid))
                continue
        clean_by_cat_album[r["category"]][r["album"]].append(r)

    if junk_updates:
        db.update_status_batch(junk_updates)

    sem_dup_updates: list[tuple[Any, ...]] = []
    survivors_by_cat_album: dict[str, dict[str, list[sqlite3.Row]]] = defaultdict(dict)
    sim_thresh = cfg.semdedup_sim

    for cat, album_map in clean_by_cat_album.items():
        for alb, items in album_map.items():
            if len(items) == 1 or any(r["embedding"] is None for r in items):
                survivors_by_cat_album[cat][alb] = items
                continue

            vecs = np.vstack(
                [np.frombuffer(r["embedding"], dtype=np.float16).astype(np.float32) for r in items]
            )
            norms = np.linalg.norm(vecs, axis=1, keepdims=True)
            vecs = vecs / np.maximum(norms, 1e-6)

            kept_rows: list[sqlite3.Row] = []
            kept_vecs: list[np.ndarray] = []

            for idx, r in enumerate(items):
                v = vecs[idx]
                if not kept_vecs:
                    kept_rows.append(r)
                    kept_vecs.append(v)
                    continue
                sims = np.dot(np.vstack(kept_vecs), v)
                max_sim = float(np.max(sims))
                if max_sim >= sim_thresh:
                    dup_pid = int(kept_rows[int(np.argmax(sims))]["id"])
                    sem_dup_updates.append(("dedup_sem", "semantic_duplicate", dup_pid, now, int(r["id"])))
                else:
                    kept_rows.append(r)
                    kept_vecs.append(v)

            survivors_by_cat_album[cat][alb] = kept_rows

    if sem_dup_updates:
        db.update_dedup_batch(sem_dup_updates)

    cat_settings = cfg.category_settings()
    all_cats = sorted(set(clean_by_cat_album.keys()) | set(cat_settings.keys()))
    cand_updates: list[tuple[Any, ...]] = []
    pruned_updates: list[tuple[Any, ...]] = []
    counts: dict[str, int] = {}

    for cat in all_cats:
        album_map = survivors_by_cat_album.get(cat, {})
        settings = cat_settings.get(cat, {})
        cap = int(settings.get("stage2_cap", 400))
        alb_cap = int(settings.get("stage2_album_cap", 30))

        albums = sorted(
            album_map.keys(),
            key=lambda a: float(album_map[a][0]["local_score"] or 0.0),
            reverse=True,
        )
        selected_ids: set[int] = set()
        selected_list: list[sqlite3.Row] = []
        alb_taken: dict[str, int] = defaultdict(int)
        idx = 0

        while len(selected_list) < cap:
            progressed = False
            for alb in albums:
                if alb_taken[alb] >= alb_cap:
                    continue
                bucket = album_map[alb]
                if idx < len(bucket):
                    row = bucket[idx]
                    selected_list.append(row)
                    selected_ids.add(int(row["id"]))
                    alb_taken[alb] += 1
                    progressed = True
                    if len(selected_list) >= cap:
                        break
            if not progressed:
                break
            idx += 1

        if len(selected_list) < cap:
            leftover = [r for alb in albums for r in album_map[alb] if int(r["id"]) not in selected_ids]
            leftover.sort(key=lambda r: float(r["local_score"] or 0.0), reverse=True)
            for r in leftover[: cap - len(selected_list)]:
                selected_list.append(r)
                selected_ids.add(int(r["id"]))

        for r in selected_list:
            cand_updates.append(("stage2_candidate", None, now, int(r["id"])))
        for alb, bucket in album_map.items():
            for r in bucket:
                pid = int(r["id"])
                if pid not in selected_ids:
                    pruned_updates.append(("stage1_pruned", "below_stage2_cap", now, pid))

        counts[cat] = len(selected_list)

    if cand_updates:
        db.update_status_batch(cand_updates)
    if pruned_updates:
        db.update_status_batch(pruned_updates)

    result = {
        "candidates": counts,
        "junk_rejected": len(junk_updates),
        "sem_dedup": len(sem_dup_updates),
    }
    if emitter:
        emitter.progress("stage1c", total, max(1, total), detail=f"Selected Stage 2 candidates: {counts}")
        emitter.stage_done("stage1c", result)
    return result


def run_local_finalists(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
) -> dict[str, int]:
    """Select diverse finalists purely locally when remote VLM Stages 2-3 are skipped."""
    cat_settings = cfg.category_settings()
    all_cats = sorted(set(db.fetch_categories()) | set(cat_settings.keys()))
    selected_counts: dict[str, int] = {}
    conn = db.conn
    mmr_lambda = cfg.mmr_lambda

    if emitter:
        emitter.stage_start("stage3", total=len(all_cats), detail="Selecting local MMR finalists (offline mode)...")

    for cat in all_cats:
        pool = db.fetch_by_status(
            ["stage2_candidate", "stage1_scored", "finalist"],
            category=cat,
            order_by="local_score DESC, tech_score DESC",
        )
        if not pool:
            selected_counts[cat] = 0
            continue

        settings = cat_settings.get(cat, {})
        target = int(settings.get("finalist_target", 25))
        album_cap = int(settings.get("album_cap", 3))

        scores = np.array([float(r["local_score"] or r["tech_score"] or 0.0) for r in pool], dtype=np.float32)
        s_min = float(np.min(scores))
        s_max = float(np.max(scores))
        rel = (scores - s_min) / max(s_max - s_min, 1e-6)

        has_embs = all(r["embedding"] is not None for r in pool)
        if has_embs:
            embs = []
            for r in pool:
                vec = np.frombuffer(r["embedding"], dtype=np.float16).astype(np.float32)
                norm = np.linalg.norm(vec)
                embs.append(vec / max(norm, 1e-6))
            mat = np.vstack(embs)
            sim_mat = mat @ mat.T
        else:
            sim_mat = None

        chosen_indices: list[int] = []
        remaining = list(range(len(pool)))
        album_counts: dict[str, int] = defaultdict(int)

        while remaining and len(chosen_indices) < target:
            best_idx: int | None = None
            best_val = -1e9
            for idx in remaining:
                if album_counts[pool[idx]["album"]] >= album_cap:
                    continue
                if not chosen_indices or sim_mat is None:
                    mmr_val = float(rel[idx])
                else:
                    max_sim = float(np.max(sim_mat[idx, chosen_indices]))
                    mmr_val = mmr_lambda * float(rel[idx]) - (1.0 - mmr_lambda) * max_sim
                if mmr_val > best_val:
                    best_val = mmr_val
                    best_idx = idx
            if best_idx is None:
                break
            chosen_indices.append(best_idx)
            remaining.remove(best_idx)
            album_counts[pool[best_idx]["album"]] += 1

        # Top up if album caps constrained target and pool still has items
        if len(chosen_indices) < target and remaining:
            for idx in remaining:
                if len(chosen_indices) >= target:
                    break
                chosen_indices.append(idx)

        chosen_set = set(chosen_indices)
        updates = [("finalist", rank, int(pool[idx]["id"])) for rank, idx in enumerate(chosen_indices, start=1)]
        for idx in range(len(pool)):
            if idx not in chosen_set and pool[idx]["stage_status"] == "finalist":
                updates.append(("stage2_candidate", None, int(pool[idx]["id"])))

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

    if emitter:
        emitter.progress("stage3", len(all_cats), max(1, len(all_cats)), detail=f"Local finalists: {selected_counts}")
        emitter.stage_done("stage3", {"finalists": selected_counts, "mode": "local_only"})
    return selected_counts


def run_stage1(
    db: CuratorDB,
    cfg: PipelineConfig,
    emitter: EventEmitter | None = None,
) -> dict[str, Any]:
    s1a = run_stage1a_cpu(db, cfg, emitter=emitter)
    dedup_h = run_stage1a_dedup(db, emitter=emitter)
    s1b = run_stage1b_gpu(db, cfg, emitter=emitter)
    s1c = run_stage1c_semdedup_and_funnel(db, cfg, emitter=emitter)
    return {
        "stage1a": s1a,
        "dedup_hash": dedup_h,
        "stage1b": s1b,
        "stage1c": s1c,
    }
