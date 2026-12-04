#!/usr/bin/env node
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { startServer } from "../server/app.mjs";
import { ConfigStore, maskConfig } from "../server/config-store.mjs";
import { DbBridge } from "../server/db-bridge.mjs";
import { resolvePython, runDoctor, runPythonJson, runSetup, spawnPythonEngine } from "../server/python-runtime.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, "..");

function parseArgs(argv) {
  const positionals = [];
  const flags = {};
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg.startsWith("--")) {
      const eq = arg.indexOf("=");
      if (eq !== -1) {
        flags[arg.slice(2, eq)] = arg.slice(eq + 1);
      } else {
        const key = arg.slice(2);
        const next = argv[i + 1];
        if (next && !next.startsWith("--")) {
          flags[key] = next;
          i++;
        } else {
          flags[key] = true;
        }
      }
    } else if (arg === "-h") {
      flags.help = true;
    } else {
      positionals.push(arg);
    }
  }
  return { positionals, flags };
}

function openBrowser(url) {
  try {
    if (process.platform === "win32") {
      spawn("cmd", ["/c", "start", "", url], { detached: true, stdio: "ignore", windowsHide: true }).unref();
    } else if (process.platform === "darwin") {
      spawn("open", [url], { detached: true, stdio: "ignore" }).unref();
    } else {
      spawn("xdg-open", [url], { detached: true, stdio: "ignore" }).unref();
    }
  } catch {
    // Non-fatal if running headless
  }
}

function printJson(ok, command, payload) {
  const out = { contract: 1, ok, command };
  if (ok) out.data = payload;
  else out.error = payload;
  process.stdout.write(JSON.stringify(out, null, 2) + "\n");
}

function fail(command, jsonMode, code, message, hint = "", exitCode = 1) {
  if (jsonMode) {
    printJson(false, command, { code, message, ...(hint ? { hint } : {}) });
  } else {
    console.error(`[photo-scorer] Error (${code}): ${message}`);
    if (hint) console.error(`Hint: ${hint}`);
  }
  process.exit(exitCode);
}

function printHelp() {
  console.log(`photo-scorer — Standalone AI-Agent-Friendly Photo Scoring & Darkroom Studio

Usage:
  photo-scorer serve [--port 8765] [--host 127.0.0.1] [--open] [--config <path>]
  photo-scorer review [--port 8765] [--host 127.0.0.1] [--open] [--config <path>]
  photo-scorer doctor [--json] [--config <path>]
  photo-scorer setup [--cuda] [--python <path>] [--no-models] [--json]
  photo-scorer config get [--json] [--config <path>]
  photo-scorer config set [--file <path> | --stdin] [--json] [--config <path>]
  photo-scorer test-api [--model <name>] [--json] [--config <path>]
  photo-scorer run [--stages 0,1,2,3] [--events-jsonl <path>] [--json] [--config <path>]
  photo-scorer status [--json] [--config <path>]
  photo-scorer decisions list [--view finalists|audited|approved|rejected|privacy|top_local|all] [--category <cat>] [--limit 100] [--json]
  photo-scorer decisions set (--id <id> --decision approved|rejected|pending | --stdin) [--json]
  photo-scorer export [--output-dir <path>] [--mode jpeg|copy|manifest] [--layout by_category|flat] [--use-finalists] [--clean-stale] [--json]
`);
}

async function readStdinText() {
  const chunks = [];
  for await (const c of process.stdin) chunks.push(c);
  return Buffer.concat(chunks).toString("utf8");
}

export async function runCli(argv = process.argv.slice(2)) {
  const { positionals, flags } = parseArgs(argv);
  const cmd = positionals[0] || "serve";
  const sub = positionals[1] || null;
  const jsonMode = Boolean(flags.json);
  const configPath = typeof flags.config === "string" ? flags.config : null;
  const configStore = new ConfigStore(PROJECT_ROOT, configPath);

  if (flags.help || cmd === "help") {
    printHelp();
    return 0;
  }

  if (cmd === "serve" || cmd === "review") {
    const host = typeof flags.host === "string" ? flags.host : "127.0.0.1";
    const port = flags.port ? Number(flags.port) : 8765;
    if (!Number.isInteger(port) || port < 0 || port > 65535) {
      fail(cmd, jsonMode, "INVALID_PORT", `Invalid port: ${flags.port}`, "", 2);
    }
    const srv = await startServer({ projectRoot: PROJECT_ROOT, configPath, host, port });
    const launchUrl = cmd === "review" ? `${srv.url}/#review` : srv.url;
    console.log(`[Darkroom Studio] Running at ${launchUrl}`);
    console.log(`[Darkroom Studio] Config file: ${configStore.configPath}`);
    if (flags.open) {
      openBrowser(launchUrl);
    }
    const shutdown = async () => {
      await srv.stop();
      process.exit(0);
    };
    process.on("SIGINT", shutdown);
    process.on("SIGTERM", shutdown);
    return null; // keeps server open
  }

  if (cmd === "doctor") {
    const report = await runDoctor(PROJECT_ROOT, configStore);
    if (jsonMode) printJson(true, "doctor", report);
    else {
      console.log(`Node: ${report.node.version} (node:sqlite=${report.node.sqliteBuiltin})`);
      console.log(`Python: ${report.python.executable || "NOT FOUND"} (core_ok=${report.python.ok}, clip_ok=${report.python.clipOk})`);
      console.log(`GPU CUDA: ${report.gpu?.cuda ? report.gpu.device_name : "No"}`);
      console.log(`Models: yunet=${report.models?.yunet?.exists}, laion=${report.models?.laion?.exists}`);
    }
    return 0;
  }

  if (cmd === "setup") {
    try {
      const res = await runSetup(PROJECT_ROOT, configStore, {
        pythonCmd: typeof flags.python === "string" ? flags.python : null,
        cuda: Boolean(flags.cuda),
        downloadModels: !Boolean(flags["no-models"]),
      });
      if (jsonMode) printJson(true, "setup", res);
      else console.log(`[Setup] Ready: ${res.venvPython} (gpu=${res.gpu})`);
      return 0;
    } catch (err) {
      fail("setup", jsonMode, err.code || "SETUP_FAILED", err.message, err.hint || "");
    }
  }

  if (cmd === "config") {
    if (sub === "get" || !sub) {
      const masked = maskConfig(configStore.load());
      if (jsonMode) printJson(true, "config get", masked);
      else console.log(JSON.stringify(masked, null, 2));
      return 0;
    }
    if (sub === "set") {
      try {
        let rawText = "";
        if (typeof flags.file === "string") {
          rawText = fs.readFileSync(path.resolve(flags.file), "utf8");
        } else if (flags.stdin) {
          rawText = await readStdinText();
        } else {
          fail("config set", jsonMode, "MISSING_INPUT", "Pass --file <path> or --stdin to update config.", "", 2);
        }
        const parsed = JSON.parse(rawText);
        const saved = configStore.save(parsed);
        const masked = maskConfig(saved);
        if (jsonMode) printJson(true, "config set", masked);
        else console.log(JSON.stringify(masked, null, 2));
        return 0;
      } catch (err) {
        fail("config set", jsonMode, err.code || "INVALID_CONFIG", err.message, err.hint || "", 2);
      }
    }
    fail("config", jsonMode, "UNKNOWN_SUBCOMMAND", `Unknown config subcommand '${sub}'`, "Use 'config get' or 'config set'.", 2);
  }

  if (cmd === "test-api") {
    const cfg = configStore.load();
    const py = resolvePython(PROJECT_ROOT, cfg);
    if (!py) fail("test-api", jsonMode, "PYTHON_NOT_FOUND", "Python runtime not found. Run 'npm run setup'.");
    if (!fs.existsSync(configStore.configPath)) {
      configStore.save(cfg);
    }
    const args = ["test-api", "--config", configStore.configPath, "--base-dir", PROJECT_ROOT];
    if (typeof flags.model === "string") args.push("--model", flags.model);
    const { envelope } = await runPythonJson(py, PROJECT_ROOT, args, { timeoutMs: 45000 });
    if (envelope?.ok) {
      if (jsonMode) printJson(true, "test-api", envelope.data);
      else console.log(`[test-api] OK (${envelope.data.format} · ${envelope.data.model} · ${envelope.data.latency_ms}ms)`);
      return 0;
    }
    fail("test-api", jsonMode, envelope?.error?.code || "API_TEST_FAILED", envelope?.error?.message || "API test failed", envelope?.error?.hint || "");
  }

  if (cmd === "run") {
    const cfg = configStore.load();
    if (!cfg.sources || cfg.sources.length === 0) {
      fail("run", jsonMode, "NO_SOURCES_CONFIGURED", "No photo sources configured.", "Run 'photo-scorer config set' or configure in the web UI first.", 2);
    }
    if (!fs.existsSync(configStore.configPath)) {
      configStore.save(cfg);
    }
    const py = resolvePython(PROJECT_ROOT, cfg);
    if (!py) fail("run", jsonMode, "PYTHON_NOT_FOUND", "Python runtime not found. Run 'npm run setup'.");

    const stages = typeof flags.stages === "string" ? flags.stages : "0,1,2,3";
    const pyArgs = ["run", "--config", configStore.configPath, "--base-dir", PROJECT_ROOT, "--stages", stages];
    if (typeof flags["events-jsonl"] === "string") {
      pyArgs.push("--events-jsonl", path.resolve(flags["events-jsonl"]));
    }
    if (jsonMode) {
      pyArgs.push("--no-stdout-events");
      const { envelope } = await runPythonJson(py, PROJECT_ROOT, pyArgs, { timeoutMs: 0 });
      if (envelope?.ok) {
        printJson(true, "run", envelope.data);
        return 0;
      }
      fail("run", true, envelope?.error?.code || "RUN_FAILED", envelope?.error?.message || "Run failed");
    } else {
      const child = spawnPythonEngine(py, PROJECT_ROOT, pyArgs, { stdio: ["ignore", "inherit", "inherit"] });
      const code = await new Promise((resolve) => child.on("close", resolve));
      return code || 0;
    }
  }

  if (cmd === "status") {
    const bridge = new DbBridge(PROJECT_ROOT, configStore);
    const stats = await bridge.getStats();
    if (jsonMode) printJson(true, "status", stats);
    else console.log(JSON.stringify(stats, null, 2));
    return 0;
  }

  if (cmd === "decisions") {
    const bridge = new DbBridge(PROJECT_ROOT, configStore);
    if (sub === "list" || !sub) {
      const view = typeof flags.view === "string" ? flags.view : "finalists";
      const category = typeof flags.category === "string" ? flags.category : "all";
      const limit = flags.limit ? Number(flags.limit) : 100;
      const items = await bridge.listPhotos({ view, category, limit });
      if (jsonMode) printJson(true, "decisions list", items);
      else console.log(JSON.stringify(items, null, 2));
      return 0;
    }
    if (sub === "set") {
      let payload;
      if (flags.stdin) {
        payload = JSON.parse(await readStdinText());
      } else {
        if (!flags.id) fail("decisions set", jsonMode, "MISSING_ID", "Provide --id <photoId> or --stdin.", "", 2);
        const item = { id: Number(flags.id) };
        if (typeof flags.decision === "string") item.human_decision = flags.decision;
        if (typeof flags["title-en"] === "string") item.title_en = flags["title-en"];
        if (typeof flags["title-zh"] === "string") item.title_zh = flags["title-zh"];
        if (typeof flags["location-en"] === "string") item.location_en = flags["location-en"];
        if (typeof flags["location-zh"] === "string") item.location_zh = flags["location-zh"];
        if (typeof flags["caption-en"] === "string") item.caption_en = flags["caption-en"];
        if (typeof flags["caption-zh"] === "string") item.caption_zh = flags["caption-zh"];
        payload = [item];
      }
      try {
        const res = await bridge.updateDecisions(payload);
        if (jsonMode) printJson(true, "decisions set", res);
        else console.log(`Updated ${res.updated} record(s).`);
        return 0;
      } catch (err) {
        fail("decisions set", jsonMode, err.code || "DECISION_FAILED", err.message, "", 2);
      }
    }
    fail("decisions", jsonMode, "UNKNOWN_SUBCOMMAND", `Unknown decisions subcommand '${sub}'`, "", 2);
  }

  if (cmd === "export") {
    const cfg = configStore.load();
    const py = resolvePython(PROJECT_ROOT, cfg);
    if (!py) fail("export", jsonMode, "PYTHON_NOT_FOUND", "Python runtime not found.");
    if (!fs.existsSync(configStore.configPath)) {
      configStore.save(cfg);
    }
    const args = ["export", "--config", configStore.configPath, "--base-dir", PROJECT_ROOT];
    if (typeof flags["output-dir"] === "string") args.push("--output-dir", path.resolve(flags["output-dir"]));
    if (typeof flags.mode === "string") args.push("--mode", flags.mode);
    if (typeof flags.layout === "string") args.push("--layout", flags.layout);
    if (flags["use-finalists"]) args.push("--use-finalists");
    if (flags["clean-stale"]) args.push("--clean-stale");
    const { envelope } = await runPythonJson(py, PROJECT_ROOT, args, { timeoutMs: 300000 });
    if (envelope?.ok) {
      if (jsonMode) printJson(true, "export", envelope.data);
      else console.log(`[Export] Wrote ${envelope.data.total} item(s) to ${envelope.data.target_dir}`);
      return 0;
    }
    fail("export", jsonMode, envelope?.error?.code || "EXPORT_FAILED", envelope?.error?.message || "Export failed", envelope?.error?.hint || "");
  }

  fail(cmd, jsonMode, "UNKNOWN_COMMAND", `Unknown command '${cmd}'`, "Run 'photo-scorer --help' for usage.", 2);
}

const isEntrypoint = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isEntrypoint) {
  runCli()
    .then((code) => {
      if (typeof code === "number") process.exit(code);
    })
    .catch((err) => {
      console.error(err);
      process.exit(1);
    });
}
