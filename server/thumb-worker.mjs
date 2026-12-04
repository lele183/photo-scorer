import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { applyBelowNormalPriority, engineEnv, resolvePython } from "./python-runtime.mjs";

export class ThumbWorker {
  constructor(projectRoot, configStore) {
    this.projectRoot = projectRoot;
    this.configStore = configStore;
    this.proc = null;
    this.buffer = "";
    this.seq = 0;
    this.pending = new Map();
    this.activeKey = "";
  }

  _ensureProcess() {
    const cfg = this.configStore.load();
    const dbPath = this.configStore.getDbPath(cfg);
    const thumbsDir = this.configStore.getThumbsDir(cfg);
    const key = `${dbPath}|${thumbsDir}`;

    if (this.proc && !this.proc.killed && this.activeKey === key) {
      return this.proc;
    }
    this.close();

    const pythonExe = resolvePython(this.projectRoot, cfg);
    if (!pythonExe) {
      throw new Error("Python interpreter not found to render images.");
    }

    fs.mkdirSync(thumbsDir, { recursive: true });
    const proc = spawn(
      pythonExe,
      [
        "-u",
        "-m",
        "photo_curator.images",
        "--serve-stdio",
        "--db",
        dbPath,
        "--thumbs-dir",
        thumbsDir,
      ],
      {
        cwd: this.projectRoot,
        env: engineEnv(this.projectRoot),
        stdio: ["pipe", "pipe", "pipe"],
        windowsHide: true,
      }
    );
    applyBelowNormalPriority(proc);
    this.proc = proc;
    this.activeKey = key;
    this.buffer = "";

    proc.stdout.on("data", (chunk) => {
      this.buffer += chunk.toString("utf8");
      while (true) {
        const nl = this.buffer.indexOf("\n");
        if (nl === -1) break;
        const line = this.buffer.slice(0, nl).trim();
        this.buffer = this.buffer.slice(nl + 1);
        if (!line) continue;
        try {
          const msg = JSON.parse(line);
          const waiter = this.pending.get(msg.reqId);
          if (waiter) {
            this.pending.delete(msg.reqId);
            if (msg.ok) waiter.resolve(msg.path);
            else waiter.reject(new Error(msg.error || "Failed to render thumbnail"));
          }
        } catch {
          // Ignore malformed stdout line
        }
      }
    });

    proc.on("close", () => {
      for (const [, waiter] of this.pending) {
        waiter.reject(new Error("Thumbnail worker stopped"));
      }
      this.pending.clear();
      if (this.proc === proc) this.proc = null;
    });

    return proc;
  }

  async getImageBytes(photoId, size = "thumb") {
    const cleanSize = size === "full" ? "full" : "thumb";
    const cfg = this.configStore.load();
    const thumbsDir = this.configStore.getThumbsDir(cfg);
    const cachePath = path.join(thumbsDir, `${photoId}_${cleanSize}.jpg`);
    if (fs.existsSync(cachePath)) {
      return fs.readFileSync(cachePath);
    }

    const dbPath = this.configStore.getDbPath(cfg);
    if (!fs.existsSync(dbPath)) {
      throw new Error("Database not initialized yet.");
    }

    const proc = this._ensureProcess();
    const reqId = ++this.seq;
    const outPath = await new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(reqId);
        reject(new Error("Thumbnail render timed out"));
      }, 30000);
      this.pending.set(reqId, {
        resolve: (val) => {
          clearTimeout(timer);
          resolve(val);
        },
        reject: (err) => {
          clearTimeout(timer);
          reject(err);
        },
      });
      proc.stdin.write(JSON.stringify({ reqId, photoId, size: cleanSize }) + "\n");
    });

    return fs.readFileSync(outPath);
  }

  close() {
    if (this.proc && !this.proc.killed) {
      try {
        this.proc.kill();
      } catch {}
    }
    this.proc = null;
    this.activeKey = "";
  }
}
