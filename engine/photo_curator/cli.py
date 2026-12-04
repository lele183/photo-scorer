from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import uuid
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from .config import (
    LAION_AESTHETIC_URL,
    YUNET_MODEL_URL,
    PipelineConfig,
    apply_below_normal_priority,
    default_cpu_workers,
)
from .db import CuratorDB
from .events import EventEmitter
from .exporter import ExportValidationError, export_photos
from .stage0_ingest import run_stage0_ingest
from .stage1_local import (
    run_local_finalists,
    run_stage1a_cpu,
    run_stage1a_dedup,
    run_stage1b_gpu,
    run_stage1c_semdedup_and_funnel,
)
from .stage2_contact_sheet import run_stage2
from .stage3_finalist import run_stage3
from .vlm_client import UniversalVisionClient


def _pkg_available(mod: str) -> bool:
    return importlib.util.find_spec(mod) is not None


def _run_doctor(cfg: PipelineConfig) -> dict[str, Any]:
    pkgs = {
        "pillow": _pkg_available("PIL"),
        "pillow_heif": _pkg_available("pillow_heif"),
        "imagehash": _pkg_available("imagehash"),
        "cv2": _pkg_available("cv2"),
        "numpy": _pkg_available("numpy"),
        "requests": _pkg_available("requests"),
        "torch": _pkg_available("torch"),
        "open_clip": _pkg_available("open_clip"),
    }
    gpu = {"cuda": False, "device_name": None}
    if pkgs["torch"]:
        try:
            import torch

            cuda_ok = bool(torch.cuda.is_available())
            gpu = {
                "cuda": cuda_ok,
                "device_name": torch.cuda.get_device_name(0) if cuda_ok else None,
            }
        except Exception:
            pass

    models = {
        "yunet": {"path": str(cfg.yunet_model_path()), "exists": cfg.yunet_model_path().exists()},
        "laion": {"path": str(cfg.laion_model_path()), "exists": cfg.laion_model_path().exists()},
    }
    core_ok = all(pkgs[m] for m in ("pillow", "imagehash", "cv2", "numpy", "requests"))
    return {
        "python_executable": sys.executable,
        "python_version": sys.version.split()[0],
        "core_ok": core_ok,
        "clip_ok": bool(pkgs["torch"] and pkgs["open_clip"]),
        "packages": pkgs,
        "gpu": gpu,
        "models": models,
        "cpu_workers": default_cpu_workers(cfg.cpu_workers),
    }


def _load_config(config_path: Path | None, base_dir: Path | None = None) -> PipelineConfig:
    if config_path and config_path.exists():
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        bdir = base_dir or config_path.parent
    else:
        raw = {}
        bdir = base_dir or Path.cwd()
    return PipelineConfig.from_dict(raw, base_dir=bdir)


def _row_to_dict(r: Any) -> dict[str, Any]:
    tags: list[str] = []
    if r["tags_json"]:
        try:
            tags = json.loads(r["tags_json"])
        except json.JSONDecodeError:
            tags = []
    return {
        "id": int(r["id"]),
        "filepath": r["filepath"],
        "filename": r["filename"],
        "source_root": r["source_root"],
        "category": r["category"],
        "privacy_mode": r["privacy_mode"],
        "album": r["album"],
        "date_str": r["date_str"],
        "width": r["width"],
        "height": r["height"],
        "tech_score": r["tech_score"],
        "local_score": r["local_score"],
        "aesthetic_score": r["aesthetic_score"],
        "stage_status": r["stage_status"],
        "reject_reason": r["reject_reason"],
        "stage2_sheet_id": r["stage2_sheet_id"],
        "stage2_tier": r["stage2_tier"],
        "stage2_reason": r["stage2_reason"],
        "stage3_score": r["stage3_score"],
        "stage3_sharpness": r["stage3_sharpness"],
        "stage3_subject": r["stage3_subject"],
        "stage3_reason": r["stage3_reason"],
        "mmr_rank": r["mmr_rank"],
        "title_en": r["title_en"],
        "title_zh": r["title_zh"],
        "location_en": r["location_en"],
        "location_zh": r["location_zh"],
        "caption_en": r["caption_en"],
        "caption_zh": r["caption_zh"],
        "tags": tags,
        "human_decision": r["human_decision"],
    }


def _emit_result(ok: bool, command: str, data: Any = None, error: dict[str, str] | None = None) -> int:
    envelope: dict[str, Any] = {"contract": 1, "ok": ok, "command": command}
    if ok:
        envelope["data"] = data
    else:
        envelope["error"] = error or {"code": "UNKNOWN_ERROR", "message": "Unknown error"}
    print(json.dumps(envelope, ensure_ascii=False))
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m photo_curator")
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor")
    p_doc.add_argument("--config", type=Path, default=None)
    p_doc.add_argument("--base-dir", type=Path, default=None)

    p_dl = sub.add_parser("download-models")
    p_dl.add_argument("--config", type=Path, default=None)
    p_dl.add_argument("--base-dir", type=Path, default=None)

    p_api = sub.add_parser("test-api")
    p_api.add_argument("--config", type=Path, required=True)
    p_api.add_argument("--base-dir", type=Path, default=None)
    p_api.add_argument("--model", default=None)

    p_run = sub.add_parser("run")
    p_run.add_argument("--config", type=Path, required=True)
    p_run.add_argument("--base-dir", type=Path, default=None)
    p_run.add_argument("--stages", default="0,1,2,3")
    p_run.add_argument("--events-jsonl", type=Path, default=None)
    p_run.add_argument("--no-stdout-events", action="store_true")

    p_stats = sub.add_parser("stats")
    p_stats.add_argument("--db", type=Path, required=True)

    p_photos = sub.add_parser("photos")
    p_photos.add_argument("--db", type=Path, required=True)
    p_photos.add_argument("--view", default="finalists")
    p_photos.add_argument("--category", default="all")
    p_photos.add_argument("--limit", type=int, default=300)

    p_dec = sub.add_parser("decision")
    p_dec.add_argument("--db", type=Path, required=True)
    p_dec.add_argument("--payload-stdin", action="store_true")
    p_dec.add_argument("--payload-json", default=None)

    p_sh = sub.add_parser("sheets")
    p_sh.add_argument("--db", type=Path, required=True)
    p_sh.add_argument("--category", default="all")

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--config", type=Path, required=True)
    p_exp.add_argument("--base-dir", type=Path, default=None)
    p_exp.add_argument("--output-dir", type=Path, default=None)
    p_exp.add_argument("--mode", default=None)
    p_exp.add_argument("--layout", default=None)
    p_exp.add_argument("--use-finalists", action="store_true")
    p_exp.add_argument("--clean-stale", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    apply_below_normal_priority()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        cfg = _load_config(args.config, args.base_dir)
        return _emit_result(True, "doctor", _run_doctor(cfg))

    if args.command == "download-models":
        import urllib.request

        cfg = _load_config(args.config, args.base_dir)
        cfg.ensure_dirs()
        downloaded: list[str] = []
        if not cfg.yunet_model_path().exists():
            urllib.request.urlretrieve(YUNET_MODEL_URL, cfg.yunet_model_path())
            downloaded.append("yunet")
        if not cfg.laion_model_path().exists():
            urllib.request.urlretrieve(LAION_AESTHETIC_URL, cfg.laion_model_path())
            downloaded.append("laion")
        return _emit_result(
            True,
            "download-models",
            {
                "downloaded": downloaded,
                "yunet": str(cfg.yunet_model_path()),
                "laion": str(cfg.laion_model_path()),
            },
        )

    if args.command == "test-api":
        cfg = _load_config(args.config, args.base_dir)
        client = UniversalVisionClient(db=None, api_config=cfg.api)
        res = client.test_connection(model=args.model)
        if res.get("ok"):
            return _emit_result(True, "test-api", res)
        return _emit_result(
            False,
            "test-api",
            error={
                "code": "API_TEST_FAILED",
                "message": str(res.get("error") or "Vision API test failed"),
                "hint": "Verify api.format, baseUrl, apiKey, and stage2Model support image inputs.",
            },
        )

    if args.command == "run":
        cfg = _load_config(args.config, args.base_dir)
        cfg.ensure_dirs()
        raw_stages = [s.strip().lower() for s in str(args.stages).split(",") if s.strip()]
        emitter = EventEmitter(jsonl_path=args.events_jsonl, stdout_events=not args.no_stdout_events)
        db = CuratorDB(cfg.db_path)
        run_id = str(uuid.uuid4())[:12]
        categories = [s.category for s in cfg.sources]
        emitter.run_start(raw_stages, categories, len(cfg.sources))
        db.record_run_start(
            run_id,
            raw_stages,
            [{"path": s.path, "category": s.category, "privacy_mode": s.privacy_mode} for s in cfg.sources],
            cfg.api.format,
        )

        summary: dict[str, Any] = {}
        try:
            if "0" in raw_stages or "stage0" in raw_stages:
                summary["stage0"] = run_stage0_ingest(db, cfg, emitter=emitter)

            run_1 = any(s in raw_stages for s in ("1", "1a", "1b", "1c", "stage1"))
            if run_1:
                s1: dict[str, Any] = {}
                if any(s in raw_stages for s in ("1", "1a", "stage1")):
                    s1["stage1a"] = run_stage1a_cpu(db, cfg, emitter=emitter)
                    s1["dedup_hash"] = run_stage1a_dedup(db, emitter=emitter)
                if any(s in raw_stages for s in ("1", "1b", "stage1")):
                    s1["stage1b"] = run_stage1b_gpu(db, cfg, emitter=emitter)
                if any(s in raw_stages for s in ("1", "1c", "stage1")):
                    s1["stage1c"] = run_stage1c_semdedup_and_funnel(db, cfg, emitter=emitter)
                summary["stage1"] = s1

            run_2 = any(s in raw_stages for s in ("2", "stage2"))
            run_3 = any(s in raw_stages for s in ("3", "stage3"))

            if cfg.api.format == "local_only" or (run_1 and not run_2 and not run_3):
                if run_2:
                    run_stage2(db, cfg, emitter=emitter)
                summary["local_finalists"] = run_local_finalists(db, cfg, emitter=emitter)
            else:
                if run_2:
                    summary["stage2"] = run_stage2(db, cfg, emitter=emitter)
                if run_3:
                    summary["stage3"] = run_stage3(db, cfg, emitter=emitter)

            summary["stats"] = db.get_funnel_stats()
            db.record_run_finish(run_id, "completed", summary=summary)
            emitter.run_done(summary)
            return _emit_result(True, "run", summary)
        except Exception as exc:
            db.record_run_finish(run_id, "failed", error_message=str(exc))
            emitter.error("RUN_FAILED", str(exc))
            return _emit_result(
                False,
                "run",
                error={"code": "RUN_FAILED", "message": str(exc)},
            )
        finally:
            db.close()

    if args.command == "stats":
        db = CuratorDB(args.db)
        try:
            return _emit_result(True, "stats", db.get_funnel_stats())
        finally:
            db.close()

    if args.command == "photos":
        db = CuratorDB(args.db)
        try:
            view = args.view
            cat = args.category
            params: list[Any] = []
            if view == "finalists":
                where = "stage_status = 'finalist'"
                order = "COALESCE(mmr_rank, 9999) ASC, COALESCE(stage3_score, local_score, 0) DESC"
            elif view == "audited":
                where = "stage_status IN ('finalist', 'stage3_audited')"
                order = "COALESCE(stage3_score, local_score, 0) DESC"
            elif view == "approved":
                where = "human_decision = 'approved'"
                order = "category ASC, COALESCE(mmr_rank, 9999) ASC"
            elif view == "rejected":
                where = "human_decision = 'rejected'"
                order = "category ASC, updated_at DESC"
            elif view == "privacy":
                where = "stage_status = 'privacy_rejected'"
                order = "COALESCE(local_score, tech_score, 0) DESC"
            elif view == "top_local":
                where = "stage_status IN ('finalist', 'stage3_audited', 'stage2_winner', 'stage2_candidate', 'stage1_scored')"
                order = "COALESCE(local_score, tech_score, 0) DESC"
            else:
                where = "1=1"
                order = "id DESC"

            if cat and cat != "all":
                where += " AND category = ?"
                params.append(cat)
            params.append(max(1, min(1000, args.limit)))
            rows = db.conn.execute(
                f"SELECT * FROM photos WHERE {where} ORDER BY {order} LIMIT ?",
                params,
            ).fetchall()
            return _emit_result(True, "photos", [_row_to_dict(r) for r in rows])
        finally:
            db.close()

    if args.command == "decision":
        raw_text = sys.stdin.read() if args.payload_stdin else (args.payload_json or "{}")
        payload = json.loads(raw_text)
        items = payload if isinstance(payload, list) else [payload]
        allowed = (
            "human_decision",
            "title_en",
            "title_zh",
            "location_en",
            "location_zh",
            "caption_en",
            "caption_zh",
            "category",
        )
        db = CuratorDB(args.db)
        try:
            updated = 0
            for item in items:
                pid = item.get("id")
                if not pid:
                    continue
                sets: list[str] = []
                vals: list[Any] = []
                for f in allowed:
                    if f in item:
                        if f == "human_decision" and item[f] not in ("pending", "approved", "rejected"):
                            return _emit_result(
                                False,
                                "decision",
                                error={"code": "INVALID_DECISION", "message": f"Invalid human_decision: {item[f]}"},
                            )
                        sets.append(f"{f} = ?")
                        vals.append(item[f])
                if sets:
                    sets.append("updated_at = strftime('%s','now')")
                    vals.append(int(pid))
                    db.conn.execute(f"UPDATE photos SET {', '.join(sets)} WHERE id = ?", vals)
                    updated += 1
            db.conn.commit()
            return _emit_result(True, "decision", {"updated": updated})
        finally:
            db.close()

    if args.command == "sheets":
        db = CuratorDB(args.db)
        try:
            if args.category and args.category != "all":
                rows = db.conn.execute(
                    "SELECT sheet_id, category, round_num, image_path, model, created_at FROM contact_sheets WHERE category = ? ORDER BY created_at DESC",
                    (args.category,),
                ).fetchall()
            else:
                rows = db.conn.execute(
                    "SELECT sheet_id, category, round_num, image_path, model, created_at FROM contact_sheets ORDER BY created_at DESC"
                ).fetchall()
            return _emit_result(True, "sheets", [dict(r) for r in rows])
        finally:
            db.close()

    if args.command == "export":
        cfg = _load_config(args.config, args.base_dir)
        exp_cfg = cfg.export
        if args.output_dir:
            exp_cfg.output_dir = str(args.output_dir)
        if args.mode:
            exp_cfg.mode = args.mode
        if args.layout:
            exp_cfg.layout = args.layout
        if args.use_finalists:
            exp_cfg.use_finalists = True
        if args.clean_stale:
            exp_cfg.clean_stale = True
        db = CuratorDB(cfg.db_path)
        try:
            if not exp_cfg.use_finalists:
                cnt = db.conn.execute(
                    "SELECT COUNT(*) FROM photos WHERE human_decision = 'approved'"
                ).fetchone()[0]
                if cnt == 0:
                    return _emit_result(
                        False,
                        "export",
                        error={
                            "code": "NO_APPROVED_PHOTOS",
                            "message": "No photos have been Accepted yet.",
                            "hint": "Accept photos in the Darkroom UI or pass --use-finalists.",
                        },
                    )
            res = export_photos(db, exp_cfg, sources=cfg.sources)
            return _emit_result(True, "export", res)
        except ExportValidationError as exc:
            return _emit_result(
                False,
                "export",
                error={"code": exc.code, "message": exc.message, "hint": exc.hint},
            )
        finally:
            db.close()

    return _emit_result(False, args.command, error={"code": "UNKNOWN_COMMAND", "message": "Unknown subcommand"})
