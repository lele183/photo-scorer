from __future__ import annotations

import ctypes
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
EXCLUDED_DIR_RE = re.compile(
    r"^(w|w-\d+|watermark|g|gif|未整理gif|v|v\s*-\s*copy|vedio|video|原视频|.*vlog_assets|\.thumbnails|\.git|node_modules)$",
    re.IGNORECASE,
)

YUNET_MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
LAION_AESTHETIC_URL = (
    "https://github.com/christophschuhmann/improved-aesthetic-predictor/"
    "raw/main/sac+logos+ava1-l14-linearMSE.pth"
)

# Built-in CLIP prompts keyed by common photography categories
CATEGORY_PROMPTS: dict[str, list[str]] = {
    "general": [
        "award winning editorial photograph with compelling light composition and visual storytelling",
        "crisp natural photography with balanced exposure rich color harmony and clean framing",
        "atmospheric scenic or lifestyle photograph with strong subject separation and mood",
        "magazine quality candid or architectural photograph with deliberate depth of field",
    ],
    "food": [
        "appetizing editorial restaurant food photography with warm natural lighting and crisp texture",
        "overhead or 45 degree culinary photography of colorful gourmet dishes on a cozy table",
        "mouth-watering fine dining or comfort food plated beautifully with shallow depth of field",
        "warm atmospheric cafe and restaurant interior dish shot with rich colors and clean framing",
    ],
    "travel": [
        "breathtaking travel landscape photograph during golden hour or blue hour with dramatic sky",
        "cinematic urban street and architecture photography at night with glowing light reflections",
        "wide scenic viewpoint photograph with strong composition and distant silhouettes for scale",
        "award winning editorial travel photography with rich shadows and storytelling atmosphere",
    ],
    "architecture": [
        "architectural photography with crisp leading lines dramatic light and balanced perspective",
        "interior or exterior architectural study with clean geometry warm lighting and texture",
        "editorial museum gallery hall sanctuary or landmark photograph with atmospheric light beams",
        "modern minimalist architecture photograph at dusk or golden hour with dramatic sky",
    ],
    "street": [
        "candid street photography with decisive moment dramatic shadows and urban geometry",
        "moody evening city street scene with neon reflections silhouettes and cinematic atmosphere",
        "editorial documentary street photograph capturing authentic urban mood and color contrast",
        "minimalist geometric shadow and light composition on city streets",
    ],
    "portrait": [
        "natural light editorial portrait photograph with expressive eyes warm skin tones and soft bokeh",
        "environmental portrait capturing genuine emotion relaxed posture and flattering lighting",
        "cinematic candid portrait with shallow depth of field and refined color grading",
        "warm studio or outdoor portrait with sharp focus and clean composition",
    ],
    "nature": [
        "breathtaking nature and mountain landscape photograph at sunrise or sunset light",
        "atmospheric forest mist coastal waves or alpine reflection landscape photography",
        "fine art wildlife or botanical photograph with crisp detail and natural color palette",
        "dramatic weather sky clouds and sweeping horizon landscape shot",
    ],
    "event": [
        "atmospheric event documentary wide photograph capturing lighting mood stage or celebration",
        "authentic candid gathering moment in natural venue lighting with clean composition",
        "wide environmental community celebration or concert atmosphere shot with strong storytelling",
        "warm editorial venue and event detail photography with rich ambiance",
    ],
}

JUNK_PROMPTS: list[str] = [
    "computer screenshot phone screen UI text document chat log or webpage",
    "paper restaurant menu printed receipt invoice barcode or QR code",
    "accidental blurry pocket shot car dashboard floor asphalt or ceiling",
    "graphic design flyer promotional poster meme collage or heavy text banner",
]

VALID_PRIVACY_MODES = ("strict", "warn", "off")
VALID_API_FORMATS = (
    "openai_compatible",
    "openai_responses",
    "anthropic",
    "gemini",
    "ollama",
    "local_only",
)
VALID_EXPORT_MODES = ("jpeg", "copy", "manifest")
VALID_EXPORT_LAYOUTS = ("by_category", "flat")

FACE_CONF_MIN = 0.72
FACE_REJECT_H_RATIO = 0.05
FACE_REJECT_AREA_RATIO = 0.0025
FACE_WARN_H_RATIO = 0.038

DHASH_MAX_DIST = 6
PHASH_BURST_DIST = 10
BURST_WINDOW_SEC = 10

GRID_ROWS = 3
GRID_COLS = 3
CELL_SIZE = 384
CANVAS_SIZE = GRID_ROWS * CELL_SIZE  # 1152
SHEET_JPEG_QUALITY = 85


def _pick(d: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def normalize_category(name: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", (name or "").strip().lower()).strip("-")
    return cleaned or "general"


def apply_below_normal_priority() -> None:
    """Lower Windows process CPU priority so UI/mouse stay responsive during heavy batches."""
    if os.name != "nt":
        return
    try:
        BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.kernel32.SetPriorityClass(handle, BELOW_NORMAL_PRIORITY_CLASS)
    except Exception:
        pass


def default_cpu_workers(requested: int | None = None) -> int:
    total = os.cpu_count() or 4
    reserved = 4 if total >= 12 else (2 if total >= 6 else 1)
    safe_cap = max(1, min(12, total - reserved))
    if requested is not None and requested > 0:
        return min(requested, safe_cap)
    return safe_cap


def build_category_prompts(category: str, prompt_hint: str = "") -> list[str]:
    key = normalize_category(category)
    base = list(CATEGORY_PROMPTS.get(key, CATEGORY_PROMPTS["general"]))
    hint = (prompt_hint or "").strip()
    if hint:
        base.insert(0, f"editorial portfolio photograph featuring {hint}")
        base[1] = f"high quality authentic photography of {hint} with great lighting and framing"
    elif key not in CATEGORY_PROMPTS:
        base.insert(0, f"editorial portfolio photograph of {category} with rich light and crisp detail")
    return base


@dataclass
class SourceFolderConfig:
    path: str
    category: str = "general"
    privacy_mode: str = "warn"
    prompt_hint: str = ""
    stage2_cap: int = 400
    stage2_album_cap: int = 30
    finalist_target: int = 25
    album_cap: int = 3

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SourceFolderConfig":
        raw_cat = str(_pick(data, "category", default="general"))
        cat = normalize_category(raw_cat)
        privacy = str(_pick(data, "privacy_mode", "privacyMode", default="warn")).lower()
        if privacy not in VALID_PRIVACY_MODES:
            privacy = "warn"
        return cls(
            path=str(_pick(data, "path", default="")).strip(),
            category=cat,
            privacy_mode=privacy,
            prompt_hint=str(_pick(data, "prompt_hint", "promptHint", default="")).strip(),
            stage2_cap=max(1, int(_pick(data, "stage2_cap", "stage2Cap", default=400))),
            stage2_album_cap=max(1, int(_pick(data, "stage2_album_cap", "stage2AlbumCap", default=30))),
            finalist_target=max(1, int(_pick(data, "finalist_target", "finalistTarget", default=25))),
            album_cap=max(1, int(_pick(data, "album_cap", "albumCap", default=3))),
        )


@dataclass
class ApiConfig:
    format: str = "local_only"
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    stage2_model: str = "gpt-4o-mini"
    stage3_model: str = "gpt-4o-mini"
    caption_model: str = "gpt-4o-mini"
    max_images_per_request: int = 4
    timeout_sec: int = 120
    extra_headers: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ApiConfig":
        fmt = str(_pick(data, "format", default="local_only")).lower()
        if fmt not in VALID_API_FORMATS:
            fmt = "openai_compatible"
        raw_headers = _pick(data, "extra_headers", "extraHeaders", default={})
        headers = (
            {str(k): str(v) for k, v in raw_headers.items()}
            if isinstance(raw_headers, dict)
            else {}
        )
        s2 = str(_pick(data, "stage2_model", "stage2Model", default="gpt-4o-mini")).strip()
        s3 = str(_pick(data, "stage3_model", "stage3Model", default=s2)).strip() or s2
        cap = str(_pick(data, "caption_model", "captionModel", default=s3)).strip() or s3
        return cls(
            format=fmt,
            base_url=str(_pick(data, "base_url", "baseUrl", default="https://api.openai.com/v1")).strip().rstrip("/"),
            api_key=str(_pick(data, "api_key", "apiKey", default="")).strip(),
            stage2_model=s2,
            stage3_model=s3,
            caption_model=cap,
            max_images_per_request=max(1, min(16, int(_pick(data, "max_images_per_request", "maxImagesPerRequest", default=4)))),
            timeout_sec=max(10, int(_pick(data, "timeout_sec", "timeoutSec", default=120))),
            extra_headers=headers,
        )


@dataclass
class ExportConfig:
    output_dir: str = "./data/exports"
    mode: str = "jpeg"
    layout: str = "by_category"
    max_edge: int = 2000
    quality: int = 88
    clean_stale: bool = False
    use_finalists: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExportConfig":
        mode = str(_pick(data, "mode", default="jpeg")).lower()
        if mode not in VALID_EXPORT_MODES:
            mode = "jpeg"
        layout = str(_pick(data, "layout", default="by_category")).lower()
        if layout not in VALID_EXPORT_LAYOUTS:
            layout = "by_category"
        return cls(
            output_dir=str(_pick(data, "output_dir", "outputDir", default="./data/exports")).strip(),
            mode=mode,
            layout=layout,
            max_edge=max(400, min(8000, int(_pick(data, "max_edge", "maxEdge", default=2000)))),
            quality=max(50, min(100, int(_pick(data, "quality", default=88)))),
            clean_stale=bool(_pick(data, "clean_stale", "cleanStale", default=False)),
            use_finalists=bool(_pick(data, "use_finalists", "useFinalists", default=False)),
        )


@dataclass
class PipelineConfig:
    data_dir: Path
    db_path: Path
    models_dir: Path
    sheets_dir: Path
    thumbs_dir: Path
    sources: list[SourceFolderConfig]
    api: ApiConfig
    export: ExportConfig
    min_short_edge: int = 500
    min_patch_sharpness: float = 22.0
    semdedup_sim: float = 0.87
    mmr_lambda: float = 0.65
    enable_captions: bool = True
    limit_per_source: int | None = None
    cpu_workers: int | None = None
    gpu_batch_size: int = 64
    stage2_workers: int = 2
    stage3_workers: int = 4

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.sheets_dir.mkdir(parents=True, exist_ok=True)
        self.thumbs_dir.mkdir(parents=True, exist_ok=True)

    def yunet_model_path(self) -> Path:
        primary = self.models_dir / "face_detection_yunet_2023mar.onnx"
        if primary.exists():
            return primary
        fallback = Path(__file__).resolve().parent.parent.parent / "data" / "models" / "face_detection_yunet_2023mar.onnx"
        return fallback if fallback.exists() else primary

    def laion_model_path(self) -> Path:
        primary = self.models_dir / "sac+logos+ava1-l14-linearMSE.pth"
        if primary.exists():
            return primary
        fallback = Path(__file__).resolve().parent.parent.parent / "data" / "models" / "sac+logos+ava1-l14-linearMSE.pth"
        return fallback if fallback.exists() else primary

    def source_for_category(self, category: str) -> SourceFolderConfig | None:
        for src in self.sources:
            if src.category == category:
                return src
        return None

    def category_settings(self) -> dict[str, dict[str, Any]]:
        """Aggregate per-category caps/hints across possibly multiple folders sharing a category."""
        agg: dict[str, dict[str, Any]] = {}
        for src in self.sources:
            entry = agg.get(src.category)
            if entry is None:
                agg[src.category] = {
                    "category": src.category,
                    "privacy_mode": src.privacy_mode,
                    "prompt_hint": src.prompt_hint,
                    "stage2_cap": src.stage2_cap,
                    "stage2_album_cap": src.stage2_album_cap,
                    "finalist_target": src.finalist_target,
                    "album_cap": src.album_cap,
                }
            else:
                # Strictest privacy wins when merging folders into one category
                order = {"strict": 2, "warn": 1, "off": 0}
                if order.get(src.privacy_mode, 1) > order.get(entry["privacy_mode"], 1):
                    entry["privacy_mode"] = src.privacy_mode
                if src.prompt_hint and src.prompt_hint not in entry["prompt_hint"]:
                    entry["prompt_hint"] = (
                        f"{entry['prompt_hint']}; {src.prompt_hint}".strip("; ")
                    )
                entry["stage2_cap"] = max(entry["stage2_cap"], src.stage2_cap)
                entry["stage2_album_cap"] = max(entry["stage2_album_cap"], src.stage2_album_cap)
                entry["finalist_target"] = max(entry["finalist_target"], src.finalist_target)
                entry["album_cap"] = max(entry["album_cap"], src.album_cap)
        return agg

    @classmethod
    def from_dict(cls, data: dict[str, Any], base_dir: Path | str = ".") -> "PipelineConfig":
        base = Path(base_dir).resolve()
        raw_data_dir = str(_pick(data, "data_dir", "dataDir", default="./data")).strip()
        data_dir = Path(raw_data_dir)
        if not data_dir.is_absolute():
            data_dir = (base / data_dir).resolve()

        raw_db = _pick(data, "db_path", "dbPath")
        if raw_db:
            db_path = Path(str(raw_db))
            if not db_path.is_absolute():
                db_path = (base / db_path).resolve()
        else:
            db_path = data_dir / "curator.db"

        raw_sources = data.get("sources") or []
        sources = [SourceFolderConfig.from_dict(item) for item in raw_sources if isinstance(item, dict)]

        api_cfg = ApiConfig.from_dict(data.get("api") or {})
        exp_raw = dict(data.get("export") or {})
        out_raw = exp_raw.get("output_dir") or exp_raw.get("outputDir") or str(data_dir / "exports")
        out_path = Path(str(out_raw))
        if not out_path.is_absolute():
            out_path = (base / out_path).resolve()
        exp_raw["output_dir"] = str(out_path)
        exp_cfg = ExportConfig.from_dict(exp_raw)

        opts = data.get("options") or {}
        limit_raw = _pick(opts, "limit_per_source", "limitPerSource", default=None)
        limit_val = int(limit_raw) if limit_raw not in (None, "", 0) else None
        cpu_raw = _pick(opts, "cpu_workers", "cpuWorkers", default=None)
        cpu_val = int(cpu_raw) if cpu_raw not in (None, "", 0) else None

        return cls(
            data_dir=data_dir,
            db_path=db_path,
            models_dir=data_dir / "models",
            sheets_dir=data_dir / "contact_sheets",
            thumbs_dir=data_dir / "thumbs",
            sources=sources,
            api=api_cfg,
            export=exp_cfg,
            min_short_edge=max(100, int(_pick(opts, "min_short_edge", "minShortEdge", default=500))),
            min_patch_sharpness=max(0.0, float(_pick(opts, "min_patch_sharpness", "minPatchSharpness", default=22.0))),
            semdedup_sim=max(0.5, min(0.99, float(_pick(opts, "semdedup_sim", "semdedupSim", default=0.87)))),
            mmr_lambda=max(0.1, min(1.0, float(_pick(opts, "mmr_lambda", "mmrLambda", default=0.65)))),
            enable_captions=bool(_pick(opts, "enable_captions", "enableCaptions", default=True)),
            limit_per_source=limit_val,
            cpu_workers=cpu_val,
            gpu_batch_size=max(4, min(256, int(_pick(opts, "gpu_batch_size", "gpuBatchSize", default=64)))),
            stage2_workers=max(1, min(8, int(_pick(opts, "stage2_workers", "stage2Workers", default=2)))),
            stage3_workers=max(1, min(8, int(_pick(opts, "stage3_workers", "stage3Workers", default=4)))),
        )
