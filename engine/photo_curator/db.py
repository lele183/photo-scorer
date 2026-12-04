from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Iterable

SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 30000;

CREATE TABLE IF NOT EXISTS photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_hash TEXT NOT NULL UNIQUE,
    filepath TEXT NOT NULL,
    filename TEXT NOT NULL,
    source_root TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL,
    privacy_mode TEXT NOT NULL DEFAULT 'warn',
    prompt_hint TEXT NOT NULL DEFAULT '',
    album TEXT NOT NULL,
    date_str TEXT NOT NULL DEFAULT '',
    file_size INTEGER NOT NULL DEFAULT 0,
    mtime REAL NOT NULL DEFAULT 0,
    ext TEXT NOT NULL DEFAULT '',
    width INTEGER,
    height INTEGER,
    aspect_ratio REAL,
    orientation TEXT,
    exif_datetime TEXT,
    dhash TEXT,
    phash TEXT,
    sharpness REAL,
    exposure_score REAL,
    colorfulness REAL,
    tech_score REAL,
    face_count INTEGER DEFAULT 0,
    max_face_h_ratio REAL DEFAULT 0,
    max_face_area_ratio REAL DEFAULT 0,
    max_face_conf REAL DEFAULT 0,
    has_clear_front_face INTEGER DEFAULT 0,
    privacy_warn INTEGER DEFAULT 0,
    aesthetic_score REAL,
    junk_score REAL,
    portfolio_fit REAL,
    local_score REAL,
    embedding BLOB,
    stage_status TEXT NOT NULL DEFAULT 'ingested',
    reject_reason TEXT,
    dup_of_id INTEGER,
    stage2_sheet_id TEXT,
    stage2_mark TEXT,
    stage2_tier TEXT,
    stage2_reason TEXT,
    stage2_round INTEGER DEFAULT 0,
    stage3_score REAL,
    stage3_sharpness REAL,
    stage3_has_watermark INTEGER,
    stage3_has_front_face INTEGER,
    stage3_subject TEXT,
    stage3_reason TEXT,
    mmr_rank INTEGER,
    title_en TEXT,
    title_zh TEXT,
    location_en TEXT,
    location_zh TEXT,
    caption_en TEXT,
    caption_zh TEXT,
    tags_json TEXT,
    human_decision TEXT NOT NULL DEFAULT 'pending',
    updated_at REAL NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_photos_cat_status ON photos(category, stage_status);
CREATE INDEX IF NOT EXISTS idx_photos_cat_album_status ON photos(category, album, stage_status);
CREATE INDEX IF NOT EXISTS idx_photos_decision ON photos(human_decision, category);
CREATE INDEX IF NOT EXISTS idx_photos_mmr ON photos(category, mmr_rank);
CREATE INDEX IF NOT EXISTS idx_photos_local ON photos(stage_status, local_score DESC);

CREATE TABLE IF NOT EXISTS contact_sheets (
    sheet_id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    round_num INTEGER NOT NULL,
    image_path TEXT NOT NULL,
    marks_json TEXT NOT NULL,
    model TEXT,
    response_json TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS api_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    stage TEXT NOT NULL,
    model TEXT NOT NULL,
    num_images INTEGER NOT NULL DEFAULT 0,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    error TEXT
);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    started_at REAL NOT NULL,
    finished_at REAL,
    status TEXT NOT NULL,
    stages_json TEXT NOT NULL,
    sources_json TEXT NOT NULL,
    api_format TEXT NOT NULL,
    summary_json TEXT,
    error_message TEXT
);
"""


class CuratorDB:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._write_lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
            conn.execute("PRAGMA busy_timeout = 30000;")
            self._local.conn = conn
        return conn

    @property
    def conn(self) -> sqlite3.Connection:
        return self._connect()

    def _init_schema(self) -> None:
        conn = self._connect()
        conn.executescript(SCHEMA_SQL)
        # Forward migrations for older DBs missing newer columns
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(photos)").fetchall()}
        migrations = [
            ("source_root", "ALTER TABLE photos ADD COLUMN source_root TEXT NOT NULL DEFAULT ''"),
            ("privacy_mode", "ALTER TABLE photos ADD COLUMN privacy_mode TEXT NOT NULL DEFAULT 'warn'"),
            ("prompt_hint", "ALTER TABLE photos ADD COLUMN prompt_hint TEXT NOT NULL DEFAULT ''"),
        ]
        for col, sql in migrations:
            if col not in cols:
                conn.execute(sql)
        conn.commit()

    def close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None

    def upsert_ingested_batch(self, rows: Iterable[dict[str, Any]]) -> tuple[int, int]:
        now = time.time()
        payload = [
            (
                r["content_hash"],
                r["filepath"],
                r["filename"],
                r.get("source_root", ""),
                r["category"],
                r.get("privacy_mode", "warn"),
                r.get("prompt_hint", ""),
                r["album"],
                r["date_str"],
                r["file_size"],
                r["mtime"],
                r["ext"],
                now,
            )
            for r in rows
        ]
        if not payload:
            return (0, 0)
        with self._write_lock:
            conn = self._connect()
            before = conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
            conn.executemany(
                """
                INSERT INTO photos (
                    content_hash, filepath, filename, source_root, category,
                    privacy_mode, prompt_hint, album, date_str,
                    file_size, mtime, ext, stage_status, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ingested', ?)
                ON CONFLICT(content_hash) DO UPDATE SET
                    filepath = excluded.filepath,
                    filename = excluded.filename,
                    source_root = excluded.source_root,
                    category = excluded.category,
                    privacy_mode = excluded.privacy_mode,
                    prompt_hint = excluded.prompt_hint,
                    album = excluded.album,
                    date_str = CASE WHEN photos.date_str = '' THEN excluded.date_str ELSE photos.date_str END,
                    file_size = excluded.file_size,
                    mtime = excluded.mtime,
                    ext = excluded.ext,
                    updated_at = excluded.updated_at
                """,
                payload,
            )
            conn.commit()
            after = conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
        inserted = after - before
        updated = len(payload) - inserted
        return (inserted, updated)

    def fetch_categories(self) -> list[str]:
        rows = self._connect().execute(
            "SELECT DISTINCT category FROM photos ORDER BY category ASC"
        ).fetchall()
        return [str(r["category"]) for r in rows if r["category"]]

    def fetch_by_status(
        self,
        statuses: str | list[str],
        category: str | None = None,
        order_by: str = "id ASC",
        limit: int | None = None,
    ) -> list[sqlite3.Row]:
        if isinstance(statuses, str):
            statuses = [statuses]
        placeholders = ",".join("?" for _ in statuses)
        params: list[Any] = list(statuses)
        where = f"stage_status IN ({placeholders})"
        if category and category != "all":
            where += " AND category = ?"
            params.append(category)
        sql = f"SELECT * FROM photos WHERE {where} ORDER BY {order_by}"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        return self._connect().execute(sql, params).fetchall()

    def update_stage1a_batch(self, rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        with self._write_lock:
            conn = self._connect()
            conn.executemany(
                """
                UPDATE photos SET
                    width = ?,
                    height = ?,
                    aspect_ratio = ?,
                    orientation = ?,
                    exif_datetime = ?,
                    date_str = CASE WHEN ? != '' THEN ? ELSE date_str END,
                    dhash = ?,
                    phash = ?,
                    sharpness = ?,
                    exposure_score = ?,
                    colorfulness = ?,
                    tech_score = ?,
                    face_count = ?,
                    max_face_h_ratio = ?,
                    max_face_area_ratio = ?,
                    max_face_conf = ?,
                    has_clear_front_face = ?,
                    privacy_warn = ?,
                    stage_status = ?,
                    reject_reason = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                rows,
            )
            conn.commit()

    def update_dedup_batch(self, rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        with self._write_lock:
            conn = self._connect()
            conn.executemany(
                """
                UPDATE photos SET
                    stage_status = ?,
                    reject_reason = ?,
                    dup_of_id = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                rows,
            )
            conn.commit()

    def update_stage1b_batch(self, rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        with self._write_lock:
            conn = self._connect()
            conn.executemany(
                """
                UPDATE photos SET
                    aesthetic_score = ?,
                    junk_score = ?,
                    portfolio_fit = ?,
                    local_score = ?,
                    embedding = ?,
                    stage_status = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                rows,
            )
            conn.commit()

    def update_status_batch(self, rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        with self._write_lock:
            conn = self._connect()
            conn.executemany(
                """
                UPDATE photos SET
                    stage_status = ?,
                    reject_reason = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                rows,
            )
            conn.commit()

    def record_contact_sheet(
        self,
        sheet_id: str,
        category: str,
        round_num: int,
        image_path: str,
        marks_json: str,
        model: str | None = None,
        response_json: str | None = None,
    ) -> None:
        with self._write_lock:
            conn = self._connect()
            conn.execute(
                """
                INSERT INTO contact_sheets (
                    sheet_id, category, round_num, image_path, marks_json, model, response_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(sheet_id) DO UPDATE SET
                    model = COALESCE(excluded.model, contact_sheets.model),
                    response_json = COALESCE(excluded.response_json, contact_sheets.response_json)
                """,
                (sheet_id, category, round_num, image_path, marks_json, model, response_json, time.time()),
            )
            conn.commit()

    def log_api_usage(
        self,
        stage: str,
        model: str,
        num_images: int,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
        latency_ms: int,
        status: str,
        error: str | None = None,
    ) -> None:
        with self._write_lock:
            conn = self._connect()
            conn.execute(
                """
                INSERT INTO api_usage (
                    ts, stage, model, num_images, prompt_tokens, completion_tokens,
                    total_tokens, latency_ms, status, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    time.time(),
                    stage,
                    model,
                    num_images,
                    prompt_tokens,
                    completion_tokens,
                    total_tokens,
                    latency_ms,
                    status,
                    error,
                ),
            )
            conn.commit()

    def record_run_start(
        self,
        run_id: str,
        stages: list[str],
        sources: list[dict[str, Any]],
        api_format: str,
    ) -> None:
        with self._write_lock:
            conn = self._connect()
            conn.execute(
                """
                INSERT OR REPLACE INTO runs (
                    run_id, started_at, status, stages_json, sources_json, api_format
                ) VALUES (?, ?, 'running', ?, ?, ?)
                """,
                (
                    run_id,
                    time.time(),
                    json.dumps(stages, ensure_ascii=False),
                    json.dumps(sources, ensure_ascii=False),
                    api_format,
                ),
            )
            conn.commit()

    def record_run_finish(
        self,
        run_id: str,
        status: str,
        summary: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> None:
        with self._write_lock:
            conn = self._connect()
            conn.execute(
                """
                UPDATE runs SET
                    finished_at = ?,
                    status = ?,
                    summary_json = ?,
                    error_message = ?
                WHERE run_id = ?
                """,
                (
                    time.time(),
                    status,
                    json.dumps(summary, ensure_ascii=False) if summary is not None else None,
                    error_message,
                    run_id,
                ),
            )
            conn.commit()

    def get_funnel_stats(self) -> dict[str, Any]:
        conn = self._connect()
        by_cat_status: dict[str, dict[str, int]] = {}
        rows = conn.execute(
            "SELECT category, stage_status, COUNT(*) AS cnt FROM photos GROUP BY category, stage_status"
        ).fetchall()
        for r in rows:
            cat = r["category"]
            by_cat_status.setdefault(cat, {})[r["stage_status"]] = int(r["cnt"])

        totals_rows = conn.execute(
            "SELECT category, COUNT(*) AS cnt FROM photos GROUP BY category ORDER BY category ASC"
        ).fetchall()
        totals = {r["category"]: int(r["cnt"]) for r in totals_rows}

        decisions_rows = conn.execute(
            """
            SELECT category, human_decision, COUNT(*) AS cnt
            FROM photos
            GROUP BY category, human_decision
            """
        ).fetchall()
        decisions: dict[str, dict[str, int]] = {}
        for r in decisions_rows:
            decisions.setdefault(r["category"], {})[r["human_decision"]] = int(r["cnt"])

        overall_decisions: dict[str, int] = {"approved": 0, "rejected": 0, "pending": 0}
        for cat_dec in decisions.values():
            for key in ("approved", "rejected", "pending"):
                overall_decisions[key] += int(cat_dec.get(key, 0))

        usage_rows = conn.execute(
            """
            SELECT stage, model,
                   COUNT(*) AS calls,
                   SUM(CASE WHEN status = 'ok' THEN 1 ELSE 0 END) AS ok_calls,
                   SUM(num_images) AS images_sent,
                   SUM(prompt_tokens) AS prompt_tokens,
                   SUM(completion_tokens) AS completion_tokens,
                   SUM(total_tokens) AS total_tokens,
                   AVG(latency_ms) AS avg_latency_ms
            FROM api_usage
            GROUP BY stage, model
            ORDER BY stage, model
            """
        ).fetchall()
        usage = [dict(r) for r in usage_rows]

        total_tokens = sum(int(u["total_tokens"] or 0) for u in usage)
        total_calls = sum(int(u["calls"] or 0) for u in usage)

        return {
            "categories": sorted(totals.keys()),
            "totals": totals,
            "total_photos": sum(totals.values()),
            "by_category_status": by_cat_status,
            "decisions": decisions,
            "overall_decisions": overall_decisions,
            "api_usage": usage,
            "total_api_calls": total_calls,
            "total_tokens": total_tokens,
        }
