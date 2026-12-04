---
name: photo-scorer
description: Deploy, configure, run, review, and export curated photo collections locally using the standalone photo-scorer CLI and Darkroom Studio web app. Use when an agent needs to help a user score, deduplicate, privacy-filter, and select top photos from multiple local folders, with optional Vision LLM ranking across OpenAI/Anthropic/Gemini/Ollama/OpenAI-compatible APIs or offline local scoring.
license: MIT
---

# Photo Scorer Agent Skill

Follow this workflow whenever a user asks you to set up, run, or manage photo scoring/curation in `photo-scorer`.

## 1. Verify & Provision Environment

```sh
node bin/photo-scorer.mjs doctor --json
```

- Check `data.python.ok`, `data.python.packages`, `data.gpu`, and `data.models`.
- If `.venv` or required Python packages/models are missing, provision them:
  ```sh
  node bin/photo-scorer.mjs setup --json
  # Add --cuda if NVIDIA GPU is available and user wants CLIP/LAION scoring
  ```

## 2. Configure Sources, API Format, and Output Folder

Read current configuration safely (API keys are masked):

```sh
node bin/photo-scorer.mjs config get --json
```

Update configuration atomically via stdin JSON:

```sh
node bin/photo-scorer.mjs config set --stdin --json << 'EOF'
{
  "sources": [
    { "path": "/path/to/food", "category": "food", "privacyMode": "warn", "finalistTarget": 25 },
    { "path": "/path/to/travel", "category": "travel", "privacyMode": "strict", "finalistTarget": 25 }
  ],
  "api": {
    "format": "local_only",
    "baseUrl": "https://api.openai.com/v1",
    "stage2Model": "gpt-4o-mini",
    "stage3Model": "gpt-4o"
  },
  "export": {
    "outputDir": "/path/to/selected-output",
    "mode": "jpeg",
    "layout": "by_category"
  }
}
EOF
```

Never place `export.outputDir` inside any input `sources[].path`.
If using a remote VLM API (`openai_compatible`, `openai_responses`, `anthropic`, `gemini`, or `ollama`), verify connectivity before spending tokens:

```sh
node bin/photo-scorer.mjs test-api --json
```

## 3. Run the Curation Pipeline

- **Full 4-stage pipeline** (Ingest -> Local Technical/Privacy/CLIP -> Contact Sheet Ranking -> Final Audit & Captions):
  ```sh
  node bin/photo-scorer.mjs run --stages 0,1,2,3 --events-jsonl data/last-run.jsonl --json
  ```
- **Zero-token local pipeline** (Stage 0 + Stage 1 + MMR finalists):
  ```sh
  node bin/photo-scorer.mjs run --stages 0,1 --json
  ```
- Check funnel & token stats at any time:
  ```sh
  node bin/photo-scorer.mjs status --json
  ```

## 4. Handoff to Human Accept/Decline Review — or Curate Programmatically

- **Option A — Launch the Accept/Decline Darkroom Web UI for the human user**:
  ```sh
  node bin/photo-scorer.mjs review --port 8765 --open
  ```
  Tell the user they can press `A` (Accept), `X` (Decline), `←`/`→` to navigate, and click **Export Accepted** directly in the top bar.

- **Option B — Agent programmatically inspects / marks decisions & exports**:
  ```sh
  node bin/photo-scorer.mjs decisions list --view finalists --json
  node bin/photo-scorer.mjs decisions set --id 42 --decision approved --json
  node bin/photo-scorer.mjs export --output-dir "/path/to/output" --mode jpeg --json
  ```
