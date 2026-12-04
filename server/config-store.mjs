import fs from "node:fs";
import path from "node:path";

export const VALID_PRIVACY_MODES = ["strict", "warn", "off"];
export const VALID_API_FORMATS = [
  "openai_compatible",
  "openai_responses",
  "anthropic",
  "gemini",
  "ollama",
  "local_only",
];
export const VALID_EXPORT_MODES = ["jpeg", "copy", "manifest"];
export const VALID_EXPORT_LAYOUTS = ["by_category", "flat"];

export function loadDotEnv(projectRoot) {
  const envPath = path.join(projectRoot, ".env");
  if (!fs.existsSync(envPath)) return;
  const lines = fs.readFileSync(envPath, "utf8").split(/\r?\n/);
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const eq = line.indexOf("=");
    if (eq <= 0) continue;
    const key = line.slice(0, eq).trim();
    let val = line.slice(eq + 1).trim();
    if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
      val = val.slice(1, -1);
    }
    if (!(key in process.env)) {
      process.env[key] = val;
    }
  }
}

export function createDefaultConfig(projectRoot) {
  const root = path.resolve(projectRoot);
  return {
    version: 1,
    dataDir: path.join(root, "data"),
    pythonPath: "",
    sources: [],
    api: {
      format: "openai_compatible",
      baseUrl: process.env.PHOTO_SCORER_BASE_URL || process.env.OPENAI_BASE_URL || "https://api.openai.com/v1",
      apiKey:
        process.env.PHOTO_SCORER_API_KEY ||
        process.env.OPENAI_API_KEY ||
        "",
      stage2Model: "gpt-4o-mini",
      stage3Model: "gpt-4o-mini",
      captionModel: "gpt-4o-mini",
      maxImagesPerRequest: 4,
      timeoutSec: 120,
      extraHeaders: {},
    },
    export: {
      outputDir: path.join(root, "data", "exports"),
      mode: "jpeg",
      layout: "by_category",
      maxEdge: 2000,
      quality: 88,
      cleanStale: false,
      useFinalists: false,
    },
    options: {
      minShortEdge: 500,
      minPatchSharpness: 22.0,
      semdedupSim: 0.87,
      mmrLambda: 0.65,
      enableCaptions: true,
      limitPerSource: null,
      gpuBatchSize: 64,
      stage2Workers: 2,
      stage3Workers: 4,
    },
  };
}

export function normalizeCategory(name) {
  const cleaned = String(name || "")
    .trim()
    .toLowerCase()
    .replace(/[^\w\u4e00-\u9fff-]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return cleaned || "general";
}

function isSameOrSubpath(childPath, parentPath) {
  const resolveNorm = (p) => {
    const r = path.resolve(p);
    return process.platform === "win32" ? r.toLowerCase() : r;
  };
  const c = resolveNorm(childPath);
  const p = resolveNorm(parentPath);
  if (c === p) return true;
  const pWithSep = p.endsWith(path.sep) ? p : p + path.sep;
  return c.startsWith(pWithSep);
}

export function mergeConfig(baseCfg, incomingCfg, projectRoot) {
  const base = structuredClone(baseCfg);
  const inc = incomingCfg && typeof incomingCfg === "object" ? incomingCfg : {};

  if (typeof inc.dataDir === "string" && inc.dataDir.trim()) {
    base.dataDir = path.isAbsolute(inc.dataDir)
      ? path.resolve(inc.dataDir)
      : path.resolve(projectRoot, inc.dataDir);
  }
  if (typeof inc.pythonPath === "string") {
    base.pythonPath = inc.pythonPath.trim();
  }

  if (Array.isArray(inc.sources)) {
    base.sources = inc.sources
      .filter((s) => s && typeof s === "object" && String(s.path || "").trim())
      .map((s) => ({
        path: String(s.path).trim(),
        category: normalizeCategory(s.category || path.basename(String(s.path).trim()) || "general"),
        privacyMode: VALID_PRIVACY_MODES.includes(String(s.privacyMode || s.privacy_mode || "warn").toLowerCase())
          ? String(s.privacyMode || s.privacy_mode).toLowerCase()
          : "warn",
        promptHint: String(s.promptHint ?? s.prompt_hint ?? "").trim(),
        stage2Cap: Math.max(1, Number(s.stage2Cap ?? s.stage2_cap ?? 400) || 400),
        stage2AlbumCap: Math.max(1, Number(s.stage2AlbumCap ?? s.stage2_album_cap ?? 30) || 30),
        finalistTarget: Math.max(1, Number(s.finalistTarget ?? s.finalist_target ?? 25) || 25),
        albumCap: Math.max(1, Number(s.albumCap ?? s.album_cap ?? 3) || 3),
      }));
  }

  if (inc.api && typeof inc.api === "object") {
    const a = inc.api;
    if (a.format && VALID_API_FORMATS.includes(String(a.format).toLowerCase())) {
      base.api.format = String(a.format).toLowerCase();
    }
    if (typeof a.baseUrl === "string" || typeof a.base_url === "string") {
      base.api.baseUrl = String(a.baseUrl ?? a.base_url ?? "").trim().replace(/\/+$/, "");
    }
    if (a.clearApiKey === true) {
      base.api.apiKey = "";
    } else if (typeof a.apiKey === "string" || typeof a.api_key === "string") {
      const candidate = String(a.apiKey ?? a.api_key).trim();
      if (candidate && candidate !== "__KEEP__" && !candidate.startsWith("••")) {
        base.api.apiKey = candidate;
      }
    }
    if (typeof a.stage2Model === "string" || typeof a.stage2_model === "string") {
      base.api.stage2Model = String(a.stage2Model ?? a.stage2_model).trim();
    }
    if (typeof a.stage3Model === "string" || typeof a.stage3_model === "string") {
      base.api.stage3Model = String(a.stage3Model ?? a.stage3_model).trim();
    }
    if (typeof a.captionModel === "string" || typeof a.caption_model === "string") {
      base.api.captionModel = String(a.captionModel ?? a.caption_model).trim();
    }
    if (a.maxImagesPerRequest != null || a.max_images_per_request != null) {
      base.api.maxImagesPerRequest = Math.max(
        1,
        Math.min(16, Number(a.maxImagesPerRequest ?? a.max_images_per_request) || 4)
      );
    }
    if (a.timeoutSec != null || a.timeout_sec != null) {
      base.api.timeoutSec = Math.max(10, Number(a.timeoutSec ?? a.timeout_sec) || 120);
    }
    if (a.extraHeaders && typeof a.extraHeaders === "object" && !Array.isArray(a.extraHeaders)) {
      base.api.extraHeaders = { ...a.extraHeaders };
    } else if (a.extra_headers && typeof a.extra_headers === "object" && !Array.isArray(a.extra_headers)) {
      base.api.extraHeaders = { ...a.extra_headers };
    }
  }

  if (inc.export && typeof inc.export === "object") {
    const e = inc.export;
    if (typeof e.outputDir === "string" || typeof e.output_dir === "string") {
      const rawOut = String(e.outputDir ?? e.output_dir).trim();
      if (rawOut) {
        base.export.outputDir = path.isAbsolute(rawOut)
          ? path.resolve(rawOut)
          : path.resolve(projectRoot, rawOut);
      }
    }
    if (e.mode && VALID_EXPORT_MODES.includes(String(e.mode).toLowerCase())) {
      base.export.mode = String(e.mode).toLowerCase();
    }
    if (e.layout && VALID_EXPORT_LAYOUTS.includes(String(e.layout).toLowerCase())) {
      base.export.layout = String(e.layout).toLowerCase();
    }
    if (e.maxEdge != null || e.max_edge != null) {
      base.export.maxEdge = Math.max(400, Math.min(8000, Number(e.maxEdge ?? e.max_edge) || 2000));
    }
    if (e.quality != null) {
      base.export.quality = Math.max(50, Math.min(100, Number(e.quality) || 88));
    }
    if (typeof (e.cleanStale ?? e.clean_stale) === "boolean") {
      base.export.cleanStale = Boolean(e.cleanStale ?? e.clean_stale);
    }
    if (typeof (e.useFinalists ?? e.use_finalists) === "boolean") {
      base.export.useFinalists = Boolean(e.useFinalists ?? e.use_finalists);
    }
  }

  if (inc.options && typeof inc.options === "object") {
    const o = inc.options;
    if (o.minShortEdge != null || o.min_short_edge != null) {
      base.options.minShortEdge = Math.max(100, Number(o.minShortEdge ?? o.min_short_edge) || 500);
    }
    if (o.minPatchSharpness != null || o.min_patch_sharpness != null) {
      base.options.minPatchSharpness = Math.max(0, Number(o.minPatchSharpness ?? o.min_patch_sharpness) ?? 22.0);
    }
    if (o.semdedupSim != null || o.semdedup_sim != null) {
      base.options.semdedupSim = Math.max(0.5, Math.min(0.99, Number(o.semdedupSim ?? o.semdedup_sim) || 0.87));
    }
    if (o.mmrLambda != null || o.mmr_lambda != null) {
      base.options.mmrLambda = Math.max(0.1, Math.min(1.0, Number(o.mmrLambda ?? o.mmr_lambda) || 0.65));
    }
    if (typeof (o.enableCaptions ?? o.enable_captions) === "boolean") {
      base.options.enableCaptions = Boolean(o.enableCaptions ?? o.enable_captions);
    }
    if ("limitPerSource" in o || "limit_per_source" in o) {
      const lim = o.limitPerSource ?? o.limit_per_source;
      base.options.limitPerSource = lim === null || lim === "" || Number(lim) <= 0 ? null : Number(lim);
    }
    if (o.gpuBatchSize != null || o.gpu_batch_size != null) {
      base.options.gpuBatchSize = Math.max(4, Math.min(256, Number(o.gpuBatchSize ?? o.gpu_batch_size) || 64));
    }
    if (o.stage2Workers != null || o.stage2_workers != null) {
      base.options.stage2Workers = Math.max(1, Math.min(8, Number(o.stage2Workers ?? o.stage2_workers) || 2));
    }
    if (o.stage3Workers != null || o.stage3_workers != null) {
      base.options.stage3Workers = Math.max(1, Math.min(8, Number(o.stage3Workers ?? o.stage3_workers) || 4));
    }
  }

  return base;
}

export function validateConfig(cfg, { requireSources = false } = {}) {
  if (requireSources && (!cfg.sources || cfg.sources.length === 0)) {
    return {
      ok: false,
      code: "NO_SOURCES_CONFIGURED",
      message: "At least one source photo folder is required.",
      hint: "Add one or more directories under sources[].",
    };
  }
  const outDir = cfg.export?.outputDir;
  if (outDir && Array.isArray(cfg.sources)) {
    for (const src of cfg.sources) {
      if (!src.path) continue;
      if (isSameOrSubpath(outDir, src.path)) {
        return {
          ok: false,
          code: "OUTPUT_INSIDE_INPUT",
          message: `Output folder '${outDir}' cannot be inside or equal to input source '${src.path}'.`,
          hint: "Pick an output directory outside all input folders.",
        };
      }
    }
  }
  return { ok: true };
}

export function maskSecret(secret) {
  if (!secret) return "";
  if (secret.length <= 6) return "••••••";
  return `••••••${secret.slice(-4)}`;
}

export function maskConfig(cfg) {
  const clone = structuredClone(cfg);
  const rawKey = clone.api?.apiKey || "";
  clone.api.hasApiKey = Boolean(rawKey);
  clone.api.apiKeyMasked = maskSecret(rawKey);
  delete clone.api.apiKey;
  return clone;
}

export class ConfigStore {
  constructor(projectRoot, customConfigPath = null) {
    this.projectRoot = path.resolve(projectRoot);
    loadDotEnv(this.projectRoot);
    this.configPath = customConfigPath
      ? path.resolve(customConfigPath)
      : path.join(this.projectRoot, "config.local.json");
  }

  load() {
    const defaults = createDefaultConfig(this.projectRoot);
    if (!fs.existsSync(this.configPath)) {
      return defaults;
    }
    const raw = JSON.parse(fs.readFileSync(this.configPath, "utf8"));
    return mergeConfig(defaults, raw, this.projectRoot);
  }

  save(incomingCfg, { validateSources = false } = {}) {
    const current = this.load();
    const merged = mergeConfig(current, incomingCfg, this.projectRoot);
    const check = validateConfig(merged, { requireSources: validateSources });
    if (!check.ok) {
      const err = new Error(check.message);
      err.code = check.code;
      err.hint = check.hint;
      throw err;
    }
    fs.mkdirSync(path.dirname(this.configPath), { recursive: true });
    const tmpPath = `${this.configPath}.${process.pid}.tmp`;
    fs.writeFileSync(tmpPath, JSON.stringify(merged, null, 2), "utf8");
    fs.renameSync(tmpPath, this.configPath);
    return merged;
  }

  getDbPath(cfg = null) {
    const resolvedCfg = cfg || this.load();
    return path.join(resolvedCfg.dataDir || path.join(this.projectRoot, "data"), "curator.db");
  }

  getThumbsDir(cfg = null) {
    const resolvedCfg = cfg || this.load();
    return path.join(resolvedCfg.dataDir || path.join(this.projectRoot, "data"), "thumbs");
  }

  getSheetsDir(cfg = null) {
    const resolvedCfg = cfg || this.load();
    return path.join(resolvedCfg.dataDir || path.join(this.projectRoot, "data"), "contact_sheets");
  }
}
