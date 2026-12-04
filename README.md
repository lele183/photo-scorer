# Photo Scorer · Darkroom Studio

A standalone, local-first, **AI-Agent-friendly** web application and CLI for curating large photo libraries into gallery-ready selections — with multi-folder selection, live stage progress, universal Vision LLM API support (plus offline local mode), a fast **Accept / Decline Darkroom UI**, and flexible output export.

---

## Quick Start (Human User)

1. Ensure **Node.js `>=20`** and **Python `3.10+`** are installed.
2. First-time setup (creates `.venv`, installs dependencies, downloads YuNet + LAION Aesthetic weights):
   ```sh
   npm run setup
   # Optional: with NVIDIA CUDA PyTorch for RTX GPUs
   npm run setup -- --cuda
   ```
3. Launch the standalone Darkroom Studio Web App:
   ```sh
   npm start
   ```
   Your browser opens to the local Darkroom Studio where you can:
   - **Tab 1 · Setup**: Pick multiple photo folders (via in-app folder browser, OS native folder dialog, or pasting paths), set category/privacy rules per folder, choose & test your Vision API format (`OpenAI-Compatible`, `OpenAI Responses`, `Anthropic Claude`, `Google Gemini`, `Ollama`, or `Local-Only`), and choose your output destination folder.
   - **Tab 2 · Pipeline**: Click **Start Curation** and watch live per-stage progress (`Stage 0` -> `Stage 1A/1B/1C` -> `Stage 2 Contact Sheets` -> `Stage 3 Audit & Captions`), funnel stats, token usage, and rendered 3×3 contact sheets in real time.
   - **Tab 3 · Review & Export**: Review finalists in a responsive darkroom grid & lightbox (`A` = Accept, `X` = Decline, `U` = Reset, `←`/`→` = Step, `Space` = Lightbox, `E` = Edit bilingual title/caption), pick/adjust output folder & export mode (`Web JPEG`, `Copy Originals`, or `JSON Manifest`), and click **Export Accepted**.

Need only the Accept/Decline Review UI on an existing database?
```sh
npm run review
```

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

## AI Agent Quick Deployment

AI Agents can check [`AGENTS.md`](AGENTS.md), [`docs/agent-contract.md`](docs/agent-contract.md), and [`skills/photo-scorer/SKILL.md`](skills/photo-scorer/SKILL.md):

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
