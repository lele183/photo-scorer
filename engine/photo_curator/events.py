from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from typing import Any

EVENT_PREFIX = "@@EVENT@@ "


class EventEmitter:
    """Thread-safe structured JSONL event emitter for Node UI & agent automation."""

    def __init__(self, jsonl_path: Path | str | None = None, stdout_events: bool = True) -> None:
        self._lock = threading.Lock()
        self.stdout_events = stdout_events
        self.jsonl_path = Path(jsonl_path) if jsonl_path else None
        if self.jsonl_path:
            self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, event_type: str, **payload: Any) -> dict[str, Any]:
        event = {
            "ts": round(time.time(), 3),
            "type": event_type,
            **payload,
        }
        line = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
        with self._lock:
            if self.stdout_events:
                sys.stdout.write(EVENT_PREFIX + line + "\n")
                sys.stdout.flush()
            if self.jsonl_path is not None:
                with self.jsonl_path.open("a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
        return event

    def run_start(self, stages: list[str], categories: list[str], source_count: int) -> None:
        self.emit("run_start", stages=stages, categories=categories, source_count=source_count)

    def stage_start(self, stage: str, total: int = 0, detail: str = "") -> None:
        self.emit("stage_start", stage=stage, total=int(total), detail=detail)

    def progress(
        self,
        stage: str,
        current: int,
        total: int,
        detail: str = "",
        category: str | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> None:
        pct = round((current / total) * 100.0, 1) if total > 0 else 100.0
        self.emit(
            "progress",
            stage=stage,
            current=int(current),
            total=int(total),
            percent=min(100.0, max(0.0, pct)),
            detail=detail,
            category=category,
            metrics=metrics or {},
        )

    def stage_done(self, stage: str, summary: dict[str, Any] | None = None) -> None:
        self.emit("stage_done", stage=stage, summary=summary or {})

    def sheet_ready(self, sheet_id: str, category: str, round_num: int, model: str) -> None:
        self.emit(
            "sheet_ready",
            sheet_id=sheet_id,
            category=category,
            round_num=int(round_num),
            model=model,
        )

    def log(self, message: str, level: str = "info", stage: str | None = None) -> None:
        self.emit("log", level=level, stage=stage, message=message)

    def run_done(self, summary: dict[str, Any]) -> None:
        self.emit("run_done", summary=summary)

    def error(self, code: str, message: str, stage: str | None = None) -> None:
        self.emit("error", code=code, message=message, stage=stage)
