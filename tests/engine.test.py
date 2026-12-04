from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from PIL import Image, ImageDraw

ENGINE_DIR = Path(__file__).resolve().parent.parent / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from photo_curator.config import ApiConfig, ExportConfig, PipelineConfig, SourceFolderConfig
from photo_curator.db import CuratorDB
from photo_curator.exporter import ExportValidationError, export_photos
from photo_curator.stage0_ingest import run_stage0_ingest
from photo_curator.stage1_local import run_local_finalists, run_stage1a_cpu, run_stage1a_dedup, run_stage1c_semdedup_and_funnel
from photo_curator.vlm_client import UniversalVisionClient


def _make_detailed_jpeg(path: Path, size: tuple[int, int] = (720, 560), tint: tuple[int, int, int] = (200, 120, 60)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", size, (22, 26, 34))
    draw = ImageDraw.Draw(im)
    # Draw crisp high-contrast checkerboard/bars so patch Laplacian sharpness passes > 22
    for x in range(40, size[0] - 40, 32):
        for y in range(40, size[1] - 40, 32):
            c = tint if ((x + y) // 32) % 2 == 0 else (240, 236, 224)
            draw.rectangle([x, y, x + 22, y + 22], fill=c)
    im.save(path, format="JPEG", quality=92)


class _MockVisionHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        self.server.last_requests.append({"path": self.path, "headers": dict(self.headers), "body": body})

        if self.path.endswith("/chat/completions"):
            # Simulate strict json_schema fallback check: succeed on json_schema or raw
            resp = {
                "usage": {"prompt_tokens": 120, "completion_tokens": 18, "total_tokens": 138},
                "choices": [{"message": {"content": json.dumps({"ok": True, "seen": "amber rectangle"})}}],
            }
        elif self.path.endswith("/responses"):
            resp = {
                "usage": {"input_tokens": 110, "output_tokens": 15, "total_tokens": 125},
                "output_text": json.dumps({"ok": True, "seen": "responses api image"}),
            }
        elif self.path.endswith("/messages"):
            resp = {
                "usage": {"input_tokens": 100, "output_tokens": 14},
                "content": [{"type": "text", "text": "```json\n{\"ok\": true, \"seen\": \"claude frame\"}\n```"}],
            }
        elif ":generateContent" in self.path:
            resp = {
                "usageMetadata": {"promptTokenCount": 90, "candidatesTokenCount": 12, "totalTokenCount": 102},
                "candidates": [{"content": {"parts": [{"text": json.dumps({"ok": True, "seen": "gemini frame"})}]}}],
            }
        elif self.path.endswith("/api/chat"):
            resp = {
                "prompt_eval_count": 80,
                "eval_count": 10,
                "message": {"content": "Sure! Here is JSON: {\"ok\": true, \"seen\": \"ollama frame\"}"},
            }
        else:
            self.send_response(404)
            self.end_headers()
            return

        raw = json.dumps(resp).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class EngineTests(unittest.TestCase):
    def test_all_five_vision_api_formats(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _MockVisionHandler)
        server.last_requests = []
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            cases = [
                ("openai_compatible", f"http://127.0.0.1:{port}/v1", "gpt-4o-mini"),
                ("openai_responses", f"http://127.0.0.1:{port}/v1", "gpt-4o-mini"),
                ("anthropic", f"http://127.0.0.1:{port}/v1", "claude-sonnet-4-20250514"),
                ("gemini", f"http://127.0.0.1:{port}/v1beta", "gemini-2.5-flash"),
                ("ollama", f"http://127.0.0.1:{port}", "qwen2.5vl:7b"),
            ]
            for fmt, base, model in cases:
                cfg = ApiConfig(format=fmt, base_url=base, api_key="test-key", stage2_model=model)
                client = UniversalVisionClient(db=None, api_config=cfg, max_retries=1)
                res = client.test_connection()
                self.assertTrue(res["ok"], f"{fmt} failed: {res}")
                self.assertEqual(res["response"]["ok"], True)
        finally:
            server.shutdown()
            server.server_close()

    def test_ingest_stage1_offline_finalists_and_safe_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            food_dir = root / "inputs" / "food"
            street_dir = root / "inputs" / "street"
            data_dir = root / "data"
            export_dir = root / "exports"

            _make_detailed_jpeg(food_dir / "RamenBar" / "dish_20260401_1.jpg", tint=(220, 140, 70))
            _make_detailed_jpeg(food_dir / "Bakery" / "bread_20260402_1.jpg", tint=(210, 170, 90))
            _make_detailed_jpeg(street_dir / "SoHo" / "walk_20260403_1.jpg", tint=(70, 140, 210))

            cfg = PipelineConfig.from_dict(
                {
                    "dataDir": str(data_dir),
                    "sources": [
                        {"path": str(food_dir), "category": "culinary", "privacyMode": "off", "finalistTarget": 2},
                        {"path": str(street_dir), "category": "street", "privacyMode": "off", "finalistTarget": 1},
                    ],
                    "api": {"format": "local_only"},
                    "export": {"outputDir": str(export_dir), "mode": "jpeg", "layout": "by_category", "cleanStale": True},
                },
                base_dir=root,
            )
            cfg.ensure_dirs()
            db = CuratorDB(cfg.db_path)
            try:
                s0 = run_stage0_ingest(db, cfg)
                self.assertEqual(s0["total_scanned"], 3)

                s1a = run_stage1a_cpu(db, cfg)
                self.assertEqual(s1a["ok"], 3)
                run_stage1a_dedup(db)

                # Simulate Stage 1B scoring without downloading CLIP during unit test
                db.conn.execute("UPDATE photos SET local_score = tech_score, stage_status = 'stage1_scored'")
                db.conn.commit()
                run_stage1c_semdedup_and_funnel(db, cfg)
                fin = run_local_finalists(db, cfg)
                self.assertEqual(fin["culinary"], 2)
                self.assertEqual(fin["street"], 1)

                # Ensure output inside input is rejected cleanly
                with self.assertRaises(ExportValidationError) as ctx:
                    export_photos(
                        db,
                        ExportConfig(output_dir=str(food_dir / "nested"), use_finalists=True),
                        sources=cfg.sources,
                    )
                self.assertEqual(ctx.exception.code, "OUTPUT_INSIDE_INPUT")

                # Place an unrelated file in export_dir to verify non-destructive stale cleanup
                export_dir.mkdir(parents=True, exist_ok=True)
                unrelated = export_dir / "keep-user-notes.txt"
                unrelated.write_text("do not delete", encoding="utf-8")

                # Approve 2 photos and export JPEG
                rows = db.fetch_by_status("finalist")
                for row in rows[:2]:
                    db.conn.execute("UPDATE photos SET human_decision = 'approved' WHERE id = ?", (row["id"],))
                db.conn.commit()

                exp1 = export_photos(db, cfg.export, sources=cfg.sources)
                self.assertEqual(exp1["total"], 2)
                self.assertTrue((export_dir / "manifest.json").exists())
                self.assertTrue(unrelated.exists())

                # Reject one photo and re-export with clean_stale=True -> removes only stale exported jpg, keeps user note
                db.conn.execute("UPDATE photos SET human_decision = 'rejected' WHERE id = ?", (rows[0]["id"],))
                db.conn.commit()
                exp2 = export_photos(db, cfg.export, sources=cfg.sources)
                self.assertEqual(exp2["total"], 1)
                self.assertEqual(exp2["pruned"], 1)
                self.assertTrue(unrelated.exists())

                # Verify copy mode
                copy_dir = root / "exports-raw"
                exp_copy = export_photos(
                    db,
                    ExportConfig(output_dir=str(copy_dir), mode="copy", layout="flat"),
                    sources=cfg.sources,
                )
                self.assertEqual(exp_copy["total"], 1)
                self.assertEqual(len(list(copy_dir.glob("*.jpg"))), 1)
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
