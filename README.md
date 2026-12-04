# Photo Scorer · Darkroom Studio

**English** | [简体中文](README.zh-CN.md)

![Node >=20](https://img.shields.io/badge/node-%3E%3D20-339933?logo=node.js&logoColor=white)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Agent Contract v1](https://img.shields.io/badge/agent_contract-v1-D99B43)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)

A standalone, local-first, **AI-Agent-friendly** web application and CLI for curating large photo libraries into gallery-ready selections — with multi-folder selection, live stage progress, universal Vision LLM API support (plus zero-token offline mode), a fast **Accept / Decline Darkroom UI**, and safe non-destructive export.

<p align="center">
  <img src="docs/images/pipeline-funnel.svg" alt="4-Stage Photo Curation Funnel" width="100%">
</p>

---

## Highlights

- **Local-First 4-Stage Funnel**: Scans JPG, PNG, WebP, and HEIC across multiple folders (`Stage 0`), filters blurry/overexposed shots, privacy-sensitive front faces via YuNet, and burst duplicates (`Stage 1A`), scores aesthetics and prompt fit with CLIP ViT-L-14 + LAION Aesthetic v2 (`Stage 1B` with automatic CPU fallback), and removes semantic near-duplicates before enforcing per-album caps (`Stage 1C`).
- **~90% Lower Vision Token Cost**: Packs 9 candidates into numbered `1152×1152` 3×3 Set-of-Mark contact sheets (`A1`–`A9`) for fast Stage 2 Vision LLM screening before full-resolution Stage 3 audit and bilingual captioning.
- **Zero-Token Offline Mode (`local_only`)**: Runs Stages `0` + `1` + MMR diversity ranking completely offline with zero external API calls.
- **Universal Vision API Support**: Supports `openai_compatible`, `openai_responses`, `anthropic`, `gemini`, `ollama`, and `local_only`.
- **Responsive Darkroom Studio**: Review finalists in a keyboard-driven grid & lightbox (`A` Accept, `X` Decline, `Space` Lightbox, `E` Edit EN/ZH metadata) with real-time SSE pipeline progress.
- **AI-Agent Native & Safe by Default**: Structured `--json` contract (`{"contract": 1, "ok": ...}`), `--events-jsonl` streaming, masked API keys, Windows `BelowNormal` CPU priority guard, and strict protection against writing exports inside input source folders.

---

## How Contact Sheets & Darkroom Review Work

<p align="center">
  <img src="docs/images/contact-sheet-darkroom.svg" alt="Stage 2 3x3 Set-of-Mark Contact Sheet and Darkroom Review Studio" width="100%">
</p>

---

## Quick Start (Human User)

1. Ensure **Node.js `>=20`** and **Python `3.10+`** are installed.
2. First-time setup (creates `.venv`, installs Python dependencies, downloads YuNet + LAION Aesthetic weights):
   ```sh
   npm run setup
   # Optional: with NVIDIA CUDA PyTorch for RTX GPUs
   npm run setup -- --cuda
   ```
3. Launch the standalone Darkroom Studio Web App:
   ```sh
   npm start
   ```
   Your browser opens to the local Darkroom Studio (`http://127.0.0.1:8765`):
   - **Tab 1 · Setup & Sources**: Pick multiple photo folders (via in-app folder browser, OS native picker, or pasting paths), set category/privacy rules per folder, choose & test your Vision API format (`OpenAI-Compatible`, `OpenAI Responses`, `Anthropic Claude`, `Google Gemini`, `Ollama`, or `Local-Only`), and configure your output destination folder.
   - **Tab 2 · Pipeline Progress**: Click **Start Curation** and monitor live per-stage progress (`Stage 0` → `Stage 1A/1B/1C` → `Stage 2 Contact Sheets` → `Stage 3 Audit & Captions`), funnel stats, API token usage, and rendered 3×3 contact sheets in real time.
   - **Tab 3 · Review & Export**: Curate finalists in a darkroom grid & lightbox, edit bilingual titles/captions, choose an export mode (`Web JPEG`, `Copy Originals`, or `JSON Manifest`), and click **Export Accepted**.

Need only the Accept/Decline Review UI on an existing database?
```sh
npm run review
```

### Darkroom Keyboard Shortcuts

| Key | Action |
|---|---|
| `A` | Accept current photo |
| `X` | Decline current photo |
| `U` | Reset decision to pending |
| `←` / `K` | Previous photo |
| `→` / `J` | Next photo |
| `Space` | Toggle full-screen Lightbox |
| `E` | Open Lightbox and focus bilingual title/caption editor |
| `Esc` | Close Lightbox (or exit active input field) |

---

## Supported Vision API Formats

| Format | Endpoint Style | Typical Providers |
|---|---|---|
| `openai_compatible` | `POST /v1/chat/completions` | OpenAI, DeepSeek, OpenRouter, vLLM, SiliconFlow, DashScope |
| `openai_responses` | `POST /v1/responses` | OpenAI Responses API & compatible gateways |
| `anthropic` | `POST /v1/messages` | Anthropic Claude |
| `gemini` | `POST /v1beta/models/{model}:generateContent` | Google Gemini API |
| `ollama` | `POST /api/chat` | Local Ollama multimodal models (`qwen2.5vl`, `llama3.2-vision`, `gemma3`, etc.) |
| `local_only` | Offline only (0 API calls) | CPU NR-IQA + YuNet Privacy + CLIP/LAION Aesthetic + MMR diversity |

---

## System Architecture

```mermaid
flowchart LR
  UI["Darkroom Web UI (web/)"] --> API["Node HTTP + SSE Server (server/app.mjs)"]
  CLI["Agent & Human CLI (bin/photo-scorer.mjs)"] --> API
  CLI --> PY["Python Curation Engine (engine/photo_curator/)"]
  API --> CFG["ConfigStore (config.local.json)"]
  API --> JOB["JobManager (SSE + Child Runner)"]
  API --> DBB["DbBridge (node:sqlite)"]
  API --> THM["ThumbWorker (Persistent Stdio)"]
  JOB --> PY
  THM --> PY
  PY --> DB[("SQLite WAL (data/curator.db)")]
  DBB --> DB
  PY --> SRC["Source Photo Folders (Read-Only)"]
  PY --> VLM["UniversalVisionClient (OpenAI / Claude / Gemini / Ollama)"]
  PY --> EXP["Safe Exporter (Web JPEG / Copy / Manifest)"]
```

---

## AI Agent Quick Deployment & Workflow

```mermaid
sequenceDiagram
  actor Human as "Human Reviewer"
  participant Agent as "AI Agent"
  participant CLI as "photo-scorer CLI"
  participant Engine as "Python Engine"
  participant Studio as "Darkroom Web UI"

  Agent->>CLI: "doctor --json (check Python, GPU, models)"
  Agent->>CLI: "setup --json (if runtime missing)"
  Agent->>CLI: "config set --stdin --json"
  Agent->>CLI: "test-api --json (optional VLM probe)"
  Agent->>CLI: "run --stages 0,1,2,3 --events-jsonl data/run.jsonl --json"
  CLI->>Engine: "Execute Stages 0 -> 1 -> 2 -> 3"
  Engine-->>CLI: "Funnel summary + SQLite state"
  Agent->>Studio: "Launch review --port 8765 and share URL"
  Human->>Studio: "Accept (A) / Decline (X) and Export Accepted"
```

AI Agents should review [`AGENTS.md`](AGENTS.md), [`docs/agent-contract.md`](docs/agent-contract.md), and [`skills/photo-scorer/SKILL.md`](skills/photo-scorer/SKILL.md) before driving pipelines programmatically:

```sh
# 1. Inspect environment & GPU readiness
node bin/photo-scorer.mjs doctor --json

# 2. Provision runtime (if needed)
node bin/photo-scorer.mjs setup --json

# 3. Configure folders, API, and export target via stdin JSON
node bin/photo-scorer.mjs config set --stdin --json < my-config.json

# 4. Run pipeline headlessly with structured JSONL events
node bin/photo-scorer.mjs run --stages 0,1,2,3 --events-jsonl data/run.jsonl --json

# 5. Either open Accept/Decline review UI for the user OR approve & export directly
node bin/photo-scorer.mjs review --port 8765
node bin/photo-scorer.mjs export --output-dir /abs/output --mode jpeg --json
```

---

## Export Modes & Safety Guarantees

| Export Mode | Output Behavior | Privacy & Safety |
|---|---|---|
| `jpeg` | Resized web JPEGs (`maxEdge` & `quality`) + `manifest.json` | Re-encodes cleanly with EXIF metadata stripped |
| `copy` | Lossless copy of source files + `manifest.json` | Never modifies or deletes original source files |
| `manifest` | Writes `manifest.json` only | Zero image file duplication |

- **Output Path Guard (`OUTPUT_INSIDE_INPUT`)**: Refuses to configure or export into any directory equal to or nested inside an input source folder.
- **Ownership-Tracked Cleanup (`--clean-stale`)**: Tracks exported filenames in `.photo-scorer-export-manifest.json` and prunes only stale files previously written by `photo-scorer`, never touching user files.
- **Secret Masking**: `config get --json` and `GET /api/config` always return masked credentials (`hasApiKey`, `apiKeyMasked`) and never expose raw API keys.
- **Desktop Responsiveness Guard**: On Windows, spawned Python processes automatically run at `BelowNormal` priority and reserve desktop CPU cores.

---

## Project Structure

```text
photo-scorer/
├── bin/photo-scorer.mjs         # Unified CLI entrypoint (serve, review, doctor, setup, run, export)
├── server/                      # Zero-dependency Node.js HTTP + SSE server, SQLite bridge & thumb worker
├── engine/photo_curator/        # Python 4-stage pipeline, YuNet/CLIP/LAION, UniversalVisionClient & exporter
├── web/                         # Standalone Darkroom Studio web UI (EN / 中文)
├── docs/                        # Agent Contract v1 specification & visual diagrams
├── skills/photo-scorer/         # Ready-to-use AI Agent skill workflow
├── tests/                       # Node integration suite & Python engine unit tests
├── AGENTS.md                    # AI Agent operating guidelines
└── LICENSE                      # MIT License
```

## Running Tests

```sh
# Node.js HTTP server, SSE pipeline, thumbnail & export integration tests
npm test

# Python engine unit tests (use .venv python after setup)
python tests/engine.test.py -v
```

## License

Released under the [MIT License](LICENSE).
