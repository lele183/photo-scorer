# Agent Contract Specification (Contract v1)

Every programmatic interface in `photo-scorer` exposes deterministic JSON outputs and structured error envelopes so AI Agents can deploy, configure, execute, inspect, accept/decline, and export without parsing prose.

## 1. JSON Envelope (`--json`)

Every CLI command invoked with `--json` prints **one compact JSON object** to stdout:

```json
{
  "contract": 1,
  "ok": true,
  "command": "doctor",
  "data": { ... }
}
```

On failure:

```json
{
  "contract": 1,
  "ok": false,
  "command": "export",
  "error": {
    "code": "OUTPUT_INSIDE_INPUT",
    "message": "Export directory cannot be inside an input source directory.",
    "hint": "Choose an output folder outside all configured source folders."
  }
}
```

Exit codes:
- `0`: success
- `1`: operational / runtime / API failure
- `2`: invalid CLI usage or configuration validation failure
- `130`: interrupted (`SIGINT` / `SIGTERM`)

## 2. CLI Commands (`bin/photo-scorer.mjs` or `photo-scorer`)

- `photo-scorer doctor --json` — Checks Node (`>=20`, `node:sqlite`), resolved Python interpreter, `requirements.txt` & optional GPU (`torch` + `open_clip` + CUDA device name) availability, and local YuNet / LAION model weights.
- `photo-scorer setup [--cuda] [--python <path>] [--no-models] --json` — Creates `.venv`, installs dependencies, and downloads YuNet + LAION weights into `data/models/`.
- `photo-scorer config get --json` — Reads merged config (`config.local.json`) with masked API key.
- `photo-scorer config set [--file <config.json> | --stdin] --json` — Validates and persists config atomically.
- `photo-scorer test-api [--config <path>] [--model <name>] --json` — Sends a real synthetic 64×64 test JPEG to verify the configured Vision API format (`openai_compatible`, `openai_responses`, `anthropic`, `gemini`, `ollama`).
- `photo-scorer run [--stages 0,1,2,3 | 0,1] [--config <path>] [--events-jsonl <path>] [--json]` — Runs the curation pipeline headlessly. Without `--json`, streams human-readable logs + `@@EVENT@@` progress; with `--json`, emits the final run summary envelope (progress continues writing cleanly to `--events-jsonl` if specified).
- `photo-scorer status [--json]` — Returns funnel counts per dynamic category, API token usage, and current job status.
- `photo-scorer decisions list [--view finalists|audited|approved|rejected|privacy|all] [--category <name>] [--limit 100] --json` — Lists curated candidates.
- `photo-scorer decisions set --id <photoId> --decision approved|rejected|pending [--title-en ...] [--caption-zh ...] --json` — Records Accept/Decline or metadata edits from an agent or script (supports `--stdin` batch JSON array).
- `photo-scorer export [--output-dir <path>] [--mode jpeg|copy|manifest] [--layout by_category|flat] [--use-finalists] [--clean-stale] --json` — Exports accepted (or finalist) photos cleanly and writes `manifest.json`.
- `photo-scorer serve [--host 127.0.0.1] [--port 8765] [--open]` — Starts the local Darkroom Studio web app (Setup + Live Pipeline + Accept/Decline + Export).
- `photo-scorer review [--host 127.0.0.1] [--port 8765] [--open]` — Starts the web app directly focused on `#review` for human Accept/Decline sign-off.

## 3. Configuration Schema (`config.local.json`)

```json
{
  "version": 1,
  "dataDir": "./data",
  "pythonPath": "",
  "sources": [
    {
      "path": "/abs/or/relative/folder",
      "category": "travel",
      "privacyMode": "strict",
      "promptHint": "golden hour landscapes and street architecture",
      "stage2Cap": 400,
      "stage2AlbumCap": 30,
      "finalistTarget": 25,
      "albumCap": 3
    }
  ],
  "api": {
    "format": "openai_compatible",
    "baseUrl": "https://api.openai.com/v1",
    "apiKey": "sk-...",
    "stage2Model": "gpt-4o-mini",
    "stage3Model": "gpt-4o",
    "captionModel": "gpt-4o-mini",
    "maxImagesPerRequest": 4,
    "timeoutSec": 120,
    "extraHeaders": {}
  },
  "export": {
    "outputDir": "./data/exports",
    "mode": "jpeg",
    "layout": "by_category",
    "maxEdge": 2000,
    "quality": 88,
    "cleanStale": false,
    "useFinalists": false
  },
  "options": {
    "minShortEdge": 500,
    "minPatchSharpness": 22.0,
    "mmrLambda": 0.65,
    "enableCaptions": true,
    "limitPerSource": null,
    "gpuBatchSize": 64,
    "stage2Workers": 2,
    "stage3Workers": 4
  }
}
```

Supported `api.format` values:
- `"openai_compatible"` (`/chat/completions` — OpenAI, DeepSeek, OpenRouter, vLLM, Groq, SiliconFlow, Qwen DashScope compatible, etc.)
- `"openai_responses"` (`/responses` — OpenAI Responses API)
- `"anthropic"` (`/messages` — Anthropic Claude Messages API)
- `"gemini"` (`/v1beta/models/{model}:generateContent` — Google Gemini API)
- `"ollama"` (`/api/chat` — Local Ollama vision models, no key needed)
- `"local_only"` (No remote VLM calls — runs Stage 0 + Stage 1 CPU/CLIP + MMR diversity locally and promotes finalists directly to Review)

## 4. HTTP REST + SSE API (`127.0.0.1:<port>`)

- `GET /api/schema` — Full machine-readable API endpoint list and version.
- `GET /api/doctor` — Environment health check.
- `GET /api/config` / `PUT /api/config` — Read/update config (masked keys).
- `POST /api/config/test-api` — Live vision API probe.
- `GET /api/fs/roots` / `GET /api/fs/browse?path=...` / `POST /api/fs/pick-folder` — Server directory browsing and native OS folder picker.
- `GET /api/runs/current` / `GET /api/runs/stream` — Current run snapshot and Server-Sent Events (`event: progress|stage|sheet|log|done|error`).
- `POST /api/runs/start` / `POST /api/runs/cancel` — Start or cancel curation pipeline.
- `GET /api/stats` / `GET /api/photos` / `GET /api/sheets` — Query funnel metrics, photos, and contact sheets.
- `POST /api/decision` / `POST /api/decisions/batch` — Mark `approved` (Accept), `rejected` (Decline), `pending`, or edit titles/captions.
- `GET /img/:id?size=thumb|full` / `GET /sheet/:id` — Serve JPEG previews cleanly.
- `POST /api/export` — Export accepted/finalist photos to target folder with `manifest.json`.
