# AGENTS.md — Photo Scorer & Darkroom Studio

This repository (`photo-scorer`) is designed to be operated effortlessly by **both humans via `npm start`** and **AI Agents via headless CLI / HTTP JSON APIs**.

## Quick Orientation for AI Agents

1. **Check environment readiness first**:
   ```sh
   node bin/photo-scorer.mjs doctor --json
   ```
   Or via `npm run doctor -- --json`.
   If Python dependencies or model files are missing, run:
   ```sh
   node bin/photo-scorer.mjs setup --json
   ```
2. **Never commit secrets or machine-specific paths**:
   - Runtime configuration lives in `config.local.json` and `.env` (both gitignored).
   - Never log or print raw API keys. `config get --json` and `GET /api/config` always return masked keys (`hasApiKey`, `apiKeyMasked`).
3. **Contract boundary**:
   - Read [`docs/agent-contract.md`](docs/agent-contract.md) and [`skills/photo-scorer/SKILL.md`](skills/photo-scorer/SKILL.md) before driving pipelines programmatically.
   - Always pass `--json` on CLI commands so stdout emits one parseable JSON object (`{"contract": 1, "ok": ...}`).
4. **Safety boundaries**:
   - Never configure `export.outputDir` inside or equal to any input source directory (`OUTPUT_INSIDE_INPUT`).
   - Do not overwrite raw originals in input folders — exports always copy or re-encode cleanly into `export.outputDir`.
   - On Windows, child Python processes automatically run at `BelowNormal` priority and reserve desktop CPU cores.
5. **Human-in-the-loop Darkroom handoff**:
   - After running the curation pipeline, run `node bin/photo-scorer.mjs review --port 8765` (or `npm run review`) and share the URL (`http://127.0.0.1:8765/#review`) so the human user can perform final Accept (`A`) / Decline (`X`) review and export.
