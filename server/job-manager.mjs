import { EventEmitter } from "node:events";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { resolvePython, spawnPythonEngine } from "./python-runtime.mjs";
import { validateConfig } from "./config-store.mjs";

const EVENT_PREFIX = "@@EVENT@@ ";
const ALL_STAGES = ["stage0", "stage1a", "stage1b", "stage1c", "stage2", "stage3"];

function initialStagesMap(requestedStages) {
  const hasSelection = Array.isArray(requestedStages) && requestedStages.length > 0;
  const reqSet = new Set((requestedStages || []).map((s) => s.toLowerCase()));
  const include1 = reqSet.has("1") || reqSet.has("stage1");
  const active = {
    stage0: !hasSelection || reqSet.has("0") || reqSet.has("stage0"),
    stage1a: !hasSelection || include1 || reqSet.has("1a"),
    stage1b: !hasSelection || include1 || reqSet.has("1b"),
    stage1c: !hasSelection || include1 || reqSet.has("1c"),
    stage2: !hasSelection || reqSet.has("2") || reqSet.has("stage2"),
    stage3: !hasSelection || reqSet.has("3") || reqSet.has("stage3"),
  };
  const map = {};
  for (const st of ALL_STAGES) {
    map[st] = {
      status: active[st] ? "pending" : "skipped",
      current: 0,
      total: 0,
      percent: 0,
      detail: "",
      summary: null,
    };
  }
  return map;
}

export class JobManager extends EventEmitter {
  constructor(projectRoot, configStore) {
    super();
    this.projectRoot = projectRoot;
    this.configStore = configStore;
    this.child = null;
    this.clients = new Set();
    this.state = {
      runId: null,
      status: "idle",
      startedAt: null,
      finishedAt: null,
      requestedStages: [],
      activeStage: null,
      stages: initialStagesMap([]),
      latestSheet: null,
      summary: null,
      error: null,
      logs: [],
    };
  }

  getSnapshot() {
    return structuredClone(this.state);
  }

  addSseClient(res) {
    this.clients.add(res);
    res.write(`event: snapshot\ndata: ${JSON.stringify(this.state)}\n\n`);
    res.on("close", () => {
      this.clients.delete(res);
    });
  }

  _broadcast(eventName, data) {
    const payload = `event: ${eventName}\ndata: ${JSON.stringify(data)}\n\n`;
    for (const res of this.clients) {
      try {
        res.write(payload);
      } catch {
        this.clients.delete(res);
      }
    }
  }

  _appendLog(message, level = "info", stage = null) {
    const entry = { ts: Date.now() / 1000, level, stage, message };
    this.state.logs.push(entry);
    if (this.state.logs.length > 250) {
      this.state.logs.shift();
    }
    this._broadcast("log", entry);
  }

  start({ stages = ["0", "1", "2", "3"] } = {}) {
    if (this.child && (this.state.status === "running" || this.state.status === "cancelling")) {
      const err = new Error("A curation pipeline run is already in progress.");
      err.code = "RUN_BUSY";
      throw err;
    }

    const cfg = this.configStore.load();
    const valid = validateConfig(cfg, { requireSources: true });
    if (!valid.ok) {
      const err = new Error(valid.message);
      err.code = valid.code;
      err.hint = valid.hint;
      throw err;
    }

    const pythonExe = resolvePython(this.projectRoot, cfg);
    if (!pythonExe) {
      const err = new Error("Python interpreter not found. Run 'npm run setup' first.");
      err.code = "PYTHON_NOT_FOUND";
      throw err;
    }

    const cleanStages = Array.isArray(stages)
      ? stages.map(String)
      : String(stages)
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean);

    const effectiveStages =
      cfg.api.format === "local_only"
        ? cleanStages.filter((s) => !["2", "stage2", "3", "stage3"].includes(s.toLowerCase()))
        : cleanStages;

    const runId = `run_${Date.now()}`;
    const eventsPath = path.join(cfg.dataDir, "runs", `${runId}.jsonl`);
    fs.mkdirSync(path.dirname(eventsPath), { recursive: true });
    if (!fs.existsSync(this.configStore.configPath)) {
      this.configStore.save(cfg);
    }

    this.state = {
      runId,
      status: "running",
      startedAt: Date.now() / 1000,
      finishedAt: null,
      requestedStages: cleanStages,
      activeStage: effectiveStages[0] === "0" ? "stage0" : "stage1a",
      stages: initialStagesMap(cleanStages),
      latestSheet: null,
      summary: null,
      error: null,
      logs: [],
    };
    if (cfg.api.format === "local_only" && cleanStages.some((s) => ["2", "3", "stage2", "stage3"].includes(s))) {
      this.state.stages.stage2.status = "skipped";
      this.state.stages.stage2.detail = "Skipped (local_only)";
      this.state.stages.stage3.detail = "Local MMR Finalists";
    }

    this._broadcast("snapshot", this.state);

    const child = spawnPythonEngine(pythonExe, this.projectRoot, [
      "run",
      "--config",
      this.configStore.configPath,
      "--base-dir",
      this.projectRoot,
      "--stages",
      (effectiveStages.length ? effectiveStages : ["0", "1"]).join(","),
      "--events-jsonl",
      eventsPath,
    ]);
    this.child = child;

    let stdoutBuf = "";
    let stderrTail = "";

    child.stdout.on("data", (chunk) => {
      stdoutBuf += chunk.toString("utf8");
      while (true) {
        const nl = stdoutBuf.indexOf("\n");
        if (nl === -1) break;
        const line = stdoutBuf.slice(0, nl).trim();
        stdoutBuf = stdoutBuf.slice(nl + 1);
        if (!line) continue;
        if (line.startsWith(EVENT_PREFIX)) {
          try {
            const ev = JSON.parse(line.slice(EVENT_PREFIX.length));
            this._handleEvent(ev);
          } catch {
            // Ignore malformed event line
          }
        }
      }
    });

    child.stderr.on("data", (chunk) => {
      const text = chunk.toString("utf8");
      stderrTail = (stderrTail + text).slice(-2000);
      for (const ln of text.split(/\r?\n/)) {
        const clean = ln.trim();
        if (clean) this._appendLog(clean, "stderr");
      }
    });

    child.on("close", (code) => {
      this.child = null;
      this.state.finishedAt = Date.now() / 1000;
      if (this.state.status === "cancelling") {
        this.state.status = "cancelled";
        this._appendLog("Pipeline run cancelled by user.", "warn");
      } else if (code === 0 && this.state.status !== "failed") {
        this.state.status = "completed";
        for (const key of ALL_STAGES) {
          if (this.state.stages[key].status === "running") {
            this.state.stages[key].status = "done";
            this.state.stages[key].percent = 100;
          }
        }
      } else if (this.state.status !== "failed") {
        this.state.status = "failed";
        this.state.error = {
          code: "PIPELINE_FAILED",
          message: stderrTail.trim() || `Pipeline exited with code ${code}`,
        };
      }
      this.state.activeStage = null;
      this._broadcast("done", this.state);
      this._broadcast("snapshot", this.state);
    });

    return this.getSnapshot();
  }

  _handleEvent(ev) {
    const type = ev.type;
    if (type === "stage_start") {
      const st = ev.stage;
      this.state.activeStage = st;
      if (this.state.stages[st]) {
        this.state.stages[st].status = "running";
        this.state.stages[st].total = Number(ev.total || 0);
        this.state.stages[st].detail = ev.detail || "";
      }
      this._broadcast("stage", { stage: st, ...this.state.stages[st] });
      if (ev.detail) this._appendLog(ev.detail, "info", st);
    } else if (type === "progress") {
      const st = ev.stage;
      this.state.activeStage = st;
      if (this.state.stages[st]) {
        this.state.stages[st].status = "running";
        this.state.stages[st].current = Number(ev.current || 0);
        this.state.stages[st].total = Number(ev.total || 0);
        this.state.stages[st].percent = Number(ev.percent || 0);
        this.state.stages[st].detail = ev.detail || "";
      }
      this._broadcast("progress", ev);
    } else if (type === "stage_done") {
      const st = ev.stage;
      if (this.state.stages[st]) {
        const skipped = Boolean(ev.summary?.skipped);
        this.state.stages[st].status = skipped ? "skipped" : "done";
        this.state.stages[st].percent = 100;
        this.state.stages[st].summary = ev.summary || null;
      }
      this._broadcast("stage", { stage: st, ...this.state.stages[st] });
    } else if (type === "sheet_ready") {
      this.state.latestSheet = {
        sheet_id: ev.sheet_id,
        category: ev.category,
        round_num: ev.round_num,
        model: ev.model,
      };
      this._broadcast("sheet", this.state.latestSheet);
    } else if (type === "log") {
      this._appendLog(ev.message || "", ev.level || "info", ev.stage || null);
    } else if (type === "run_done") {
      this.state.summary = ev.summary || null;
    } else if (type === "error") {
      this.state.status = "failed";
      this.state.error = { code: ev.code || "RUN_FAILED", message: ev.message || "Run failed" };
      if (ev.stage && this.state.stages[ev.stage]) {
        this.state.stages[ev.stage].status = "failed";
      }
      this._broadcast("error", this.state.error);
      this._appendLog(this.state.error.message, "error", ev.stage || null);
    }
  }

  cancel() {
    if (!this.child || this.state.status !== "running") {
      return { ok: false, message: "No active run to cancel." };
    }
    this.state.status = "cancelling";
    const pid = this.child.pid;
    try {
      if (process.platform === "win32" && pid) {
        spawnSync("taskkill", ["/PID", String(pid), "/T", "/F"], { windowsHide: true });
      } else {
        this.child.kill("SIGTERM");
      }
    } catch {
      // Ignore kill errors
    }
    this._broadcast("snapshot", this.state);
    return { ok: true, status: this.state.status };
  }
}
