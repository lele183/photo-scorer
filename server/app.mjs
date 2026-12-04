import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { ConfigStore, maskConfig, mergeConfig, validateConfig } from "./config-store.mjs";
import { DbBridge } from "./db-bridge.mjs";
import { browseDirectory, listRoots, pickNativeFolder } from "./fs-picker.mjs";
import { JobManager } from "./job-manager.mjs";
import { resolvePython, runDoctor, runPythonJson } from "./python-runtime.mjs";
import { ThumbWorker } from "./thumb-worker.mjs";

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
};

function sendJson(res, status, data) {
  const body = Buffer.from(JSON.stringify(data), "utf8");
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Content-Length": body.length,
    "Cache-Control": "no-store",
  });
  res.end(body);
}

function sendError(res, status, code, message, hint = "") {
  sendJson(res, status, {
    ok: false,
    error: { code, message, ...(hint ? { hint } : {}) },
  });
}

async function readJsonBody(req) {
  const chunks = [];
  let total = 0;
  for await (const chunk of req) {
    total += chunk.length;
    if (total > 2 * 1024 * 1024) {
      const err = new Error("Request body exceeds 2 MB limit");
      err.code = "PAYLOAD_TOO_LARGE";
      throw err;
    }
    chunks.push(chunk);
  }
  const text = Buffer.concat(chunks).toString("utf8").trim();
  if (!text) return {};
  try {
    return JSON.parse(text);
  } catch {
    const err = new Error("Invalid JSON body");
    err.code = "INVALID_JSON";
    throw err;
  }
}

export function createApp({ projectRoot, configPath = null } = {}) {
  const root = path.resolve(projectRoot || process.cwd());
  const webDir = path.join(root, "web");
  const configStore = new ConfigStore(root, configPath);
  const dbBridge = new DbBridge(root, configStore);
  const thumbWorker = new ThumbWorker(root, configStore);
  const jobManager = new JobManager(root, configStore);

  const server = http.createServer(async (req, res) => {
    try {
      const urlObj = new URL(req.url || "/", `http://${req.headers.host || "127.0.0.1"}`);
      const pathname = decodeURIComponent(urlObj.pathname);
      const method = (req.method || "GET").toUpperCase();

      // Static web assets
      if (method === "GET" && !pathname.startsWith("/api/") && !pathname.startsWith("/img/") && !pathname.startsWith("/sheet/")) {
        const rel = pathname === "/" ? "index.html" : pathname.replace(/^\/+/, "");
        const candidate = path.resolve(webDir, rel);
        if (!candidate.startsWith(webDir + path.sep) && candidate !== path.join(webDir, "index.html")) {
          sendError(res, 403, "FORBIDDEN", "Access denied");
          return;
        }
        if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
          const ext = path.extname(candidate).toLowerCase();
          const data = fs.readFileSync(candidate);
          res.writeHead(200, {
            "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
            "Content-Length": data.length,
            "Cache-Control": "no-store",
          });
          res.end(data);
          return;
        }
        // Fallback to index.html for unknown page routes
        const idx = path.join(webDir, "index.html");
        if (fs.existsSync(idx)) {
          const data = fs.readFileSync(idx);
          res.writeHead(200, { "Content-Type": "text/html; charset=utf-8", "Content-Length": data.length });
          res.end(data);
          return;
        }
        sendError(res, 404, "NOT_FOUND", "Web UI files not found");
        return;
      }

      if (method === "GET" && pathname === "/api/schema") {
        sendJson(res, 200, {
          contract: 1,
          name: "photo-scorer",
          endpoints: [
            "GET /api/doctor",
            "GET /api/config",
            "PUT /api/config",
            "POST /api/config/test-api",
            "GET /api/fs/roots",
            "GET /api/fs/browse?path=...",
            "POST /api/fs/pick-folder",
            "GET /api/runs/current",
            "GET /api/runs/stream",
            "POST /api/runs/start",
            "POST /api/runs/cancel",
            "GET /api/stats",
            "GET /api/photos?view=...&category=...&limit=...",
            "GET /api/sheets?category=...",
            "POST /api/decision",
            "POST /api/decisions/batch",
            "GET /img/:id?size=thumb|full",
            "GET /sheet/:id",
            "POST /api/export",
          ],
        });
        return;
      }

      if (method === "GET" && pathname === "/api/doctor") {
        const report = await runDoctor(root, configStore);
        sendJson(res, 200, { ok: true, ...report });
        return;
      }

      if (method === "GET" && pathname === "/api/config") {
        const cfg = configStore.load();
        sendJson(res, 200, { ok: true, config: maskConfig(cfg) });
        return;
      }

      if (method === "PUT" && pathname === "/api/config") {
        const body = await readJsonBody(req);
        try {
          const saved = configStore.save(body);
          sendJson(res, 200, { ok: true, config: maskConfig(saved) });
        } catch (err) {
          sendError(res, 400, err.code || "INVALID_CONFIG", err.message, err.hint || "");
        }
        return;
      }

      if (method === "POST" && pathname === "/api/config/test-api") {
        const body = await readJsonBody(req);
        const current = configStore.load();
        const merged = body?.api ? mergeConfig(current, { api: body.api }, root) : current;
        const py = resolvePython(root, merged);
        if (!py) {
          sendError(res, 500, "PYTHON_NOT_FOUND", "Python interpreter not found.");
          return;
        }
        const tmpCfg = path.join(os.tmpdir(), `photo_scorer_probe_${process.pid}_${Date.now()}.json`);
        fs.writeFileSync(tmpCfg, JSON.stringify(merged), "utf8");
        try {
          const args = ["test-api", "--config", tmpCfg, "--base-dir", root];
          if (body?.model) args.push("--model", String(body.model));
          const { envelope } = await runPythonJson(py, root, args, { timeoutMs: 45000 });
          if (envelope?.ok) {
            sendJson(res, 200, { ok: true, result: envelope.data });
          } else {
            sendJson(res, 400, {
              ok: false,
              error: envelope?.error || { code: "API_TEST_FAILED", message: "API test failed" },
            });
          }
        } finally {
          try {
            fs.unlinkSync(tmpCfg);
          } catch {}
        }
        return;
      }

      if (method === "GET" && pathname === "/api/fs/roots") {
        sendJson(res, 200, { ok: true, roots: listRoots() });
        return;
      }

      if (method === "GET" && pathname === "/api/fs/browse") {
        const qPath = urlObj.searchParams.get("path") || "";
        try {
          sendJson(res, 200, { ok: true, ...browseDirectory(qPath) });
        } catch (err) {
          sendError(res, 400, err.code || "BROWSE_FAILED", err.message);
        }
        return;
      }

      if (method === "POST" && pathname === "/api/fs/pick-folder") {
        const body = await readJsonBody(req);
        const picked = await pickNativeFolder({
          title: body?.title || "Select Folder",
          initialDir: body?.initialDir || "",
        });
        sendJson(res, picked.ok ? 200 : 400, picked);
        return;
      }

      if (method === "GET" && pathname === "/api/runs/current") {
        sendJson(res, 200, { ok: true, run: jobManager.getSnapshot() });
        return;
      }

      if (method === "GET" && pathname === "/api/runs/stream") {
        res.writeHead(200, {
          "Content-Type": "text/event-stream; charset=utf-8",
          "Cache-Control": "no-cache, no-transform",
          Connection: "keep-alive",
        });
        jobManager.addSseClient(res);
        return;
      }

      if (method === "POST" && pathname === "/api/runs/start") {
        const body = await readJsonBody(req);
        try {
          if (body?.config && typeof body.config === "object") {
            configStore.save(body.config);
          }
          const snapshot = jobManager.start({ stages: body?.stages || ["0", "1", "2", "3"] });
          sendJson(res, 202, { ok: true, run: snapshot });
        } catch (err) {
          const status = err.code === "RUN_BUSY" ? 409 : 400;
          sendError(res, status, err.code || "RUN_START_FAILED", err.message, err.hint || "");
        }
        return;
      }

      if (method === "POST" && pathname === "/api/runs/cancel") {
        const cancelRes = jobManager.cancel();
        sendJson(res, cancelRes.ok ? 200 : 400, cancelRes);
        return;
      }

      if (method === "GET" && pathname === "/api/stats") {
        const stats = await dbBridge.getStats();
        sendJson(res, 200, stats);
        return;
      }

      if (method === "GET" && pathname === "/api/photos") {
        const view = urlObj.searchParams.get("view") || "finalists";
        const category = urlObj.searchParams.get("category") || "all";
        const limit = Number(urlObj.searchParams.get("limit") || "300");
        const items = await dbBridge.listPhotos({ view, category, limit });
        sendJson(res, 200, items);
        return;
      }

      if (method === "GET" && pathname === "/api/sheets") {
        const category = urlObj.searchParams.get("category") || "all";
        const sheets = await dbBridge.listSheets(category);
        sendJson(res, 200, sheets);
        return;
      }

      if (method === "POST" && pathname === "/api/decision") {
        const body = await readJsonBody(req);
        if (!body?.id) {
          sendError(res, 400, "MISSING_ID", "Missing photo id");
          return;
        }
        const out = await dbBridge.updateDecisions([body]);
        sendJson(res, 200, { ok: true, ...out });
        return;
      }

      if (method === "POST" && pathname === "/api/decisions/batch") {
        const body = await readJsonBody(req);
        const items = Array.isArray(body?.items) ? body.items : [];
        const out = await dbBridge.updateDecisions(items);
        sendJson(res, 200, { ok: true, ...out });
        return;
      }

      if (method === "GET" && pathname.startsWith("/img/")) {
        const idStr = pathname.slice("/img/".length);
        const pid = Number(idStr);
        if (!Number.isInteger(pid) || pid <= 0) {
          sendError(res, 400, "INVALID_PHOTO_ID", "Invalid photo id");
          return;
        }
        const sizeMode = urlObj.searchParams.get("size") === "full" ? "full" : "thumb";
        try {
          const bytes = await thumbWorker.getImageBytes(pid, sizeMode);
          res.writeHead(200, {
            "Content-Type": "image/jpeg",
            "Content-Length": bytes.length,
            "Cache-Control": "public, max-age=3600",
          });
          res.end(bytes);
        } catch (err) {
          sendError(res, 404, "IMAGE_ERROR", err.message);
        }
        return;
      }

      if (method === "GET" && pathname.startsWith("/sheet/")) {
        const rawName = pathname.slice("/sheet/".length);
        const sheetId = path.basename(rawName, path.extname(rawName));
        const imgPath = await dbBridge.getSheetImagePath(sheetId);
        if (!imgPath || !fs.existsSync(imgPath)) {
          sendError(res, 404, "SHEET_NOT_FOUND", `Contact sheet '${sheetId}' not found`);
          return;
        }
        const bytes = fs.readFileSync(imgPath);
        res.writeHead(200, {
          "Content-Type": "image/jpeg",
          "Content-Length": bytes.length,
          "Cache-Control": "no-store",
        });
        res.end(bytes);
        return;
      }

      if (method === "POST" && pathname === "/api/export") {
        const body = await readJsonBody(req);
        const current = configStore.load();
        const merged = mergeConfig(current, { export: body || {} }, root);
        const check = validateConfig(merged, { requireSources: false });
        if (!check.ok) {
          sendError(res, 400, check.code, check.message, check.hint);
          return;
        }
        const py = resolvePython(root, merged);
        if (!py) {
          sendError(res, 500, "PYTHON_NOT_FOUND", "Python interpreter not found.");
          return;
        }
        const tmpCfg = path.join(os.tmpdir(), `photo_scorer_export_${process.pid}_${Date.now()}.json`);
        fs.writeFileSync(tmpCfg, JSON.stringify(merged), "utf8");
        try {
          const args = ["export", "--config", tmpCfg, "--base-dir", root];
          if (merged.export.outputDir) args.push("--output-dir", merged.export.outputDir);
          if (merged.export.mode) args.push("--mode", merged.export.mode);
          if (merged.export.layout) args.push("--layout", merged.export.layout);
          if (merged.export.useFinalists) args.push("--use-finalists");
          if (merged.export.cleanStale) args.push("--clean-stale");

          const { envelope } = await runPythonJson(py, root, args, { timeoutMs: 300000 });
          if (envelope?.ok) {
            if (body?.saveAsDefault) {
              configStore.save({ export: merged.export });
            }
            sendJson(res, 200, { ok: true, ...envelope.data });
          } else {
            sendJson(res, 400, {
              ok: false,
              error: envelope?.error || { code: "EXPORT_FAILED", message: "Export failed" },
            });
          }
        } finally {
          try {
            fs.unlinkSync(tmpCfg);
          } catch {}
        }
        return;
      }

      sendError(res, 404, "NOT_FOUND", `Route not found: ${method} ${pathname}`);
    } catch (err) {
      sendError(res, 500, err.code || "INTERNAL_ERROR", err.message || "Internal server error");
    }
  });

  return {
    server,
    configStore,
    dbBridge,
    jobManager,
    thumbWorker,
    close() {
      thumbWorker.close();
      jobManager.cancel();
    },
  };
}

export function startServer({
  projectRoot = process.cwd(),
  configPath = null,
  host = "127.0.0.1",
  port = 8765,
} = {}) {
  const ctx = createApp({ projectRoot, configPath });
  return new Promise((resolve, reject) => {
    ctx.server.on("error", reject);
    ctx.server.listen(port, host, () => {
      const addr = ctx.server.address();
      const boundPort = typeof addr === "object" && addr ? addr.port : port;
      const url = `http://${host}:${boundPort}`;
      resolve({
        ...ctx,
        host,
        port: boundPort,
        url,
        async stop() {
          ctx.close();
          await new Promise((r) => ctx.server.close(() => r()));
        },
      });
    });
  });
}
