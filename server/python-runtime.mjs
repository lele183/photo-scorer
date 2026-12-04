import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

function isRunnablePython(candidate) {
  try {
    const res = spawnSync(candidate, ["-c", "import sys; print(sys.executable)"], {
      encoding: "utf8",
      timeout: 5000,
      windowsHide: true,
    });
    return res.status === 0;
  } catch {
    return false;
  }
}

export function resolvePython(projectRoot, cfg = null) {
  const candidates = [];
  if (cfg?.pythonPath) candidates.push(cfg.pythonPath);
  if (process.env.PHOTO_SCORER_PYTHON) candidates.push(process.env.PHOTO_SCORER_PYTHON);
  candidates.push(
    path.join(projectRoot, ".venv", "Scripts", "python.exe"),
    path.join(projectRoot, ".venv", "bin", "python"),
    "python3",
    "python",
    "py"
  );

  for (const cand of candidates) {
    if (!cand) continue;
    if (path.isAbsolute(cand) && !fs.existsSync(cand)) continue;
    if (isRunnablePython(cand)) {
      return cand;
    }
  }
  return null;
}

export function engineEnv(projectRoot, extraEnv = {}) {
  const totalCores = os.cpus().length || 4;
  const reserved = totalCores >= 12 ? 4 : totalCores >= 6 ? 2 : 1;
  const ompThreads = String(Math.max(1, Math.min(8, totalCores - reserved)));
  return {
    ...process.env,
    PYTHONPATH: path.join(projectRoot, "engine"),
    PYTHONUTF8: "1",
    PYTHONIOENCODING: "utf-8",
    OMP_NUM_THREADS: ompThreads,
    MKL_NUM_THREADS: ompThreads,
    ...extraEnv,
  };
}

export function applyBelowNormalPriority(child) {
  if (process.platform === "win32" && child?.pid) {
    try {
      os.setPriority(child.pid, os.constants.priority.PRIORITY_BELOW_NORMAL);
    } catch {
      // Ignore if process already exited or OS denies priority change
    }
  }
}

export function spawnPythonEngine(pythonExe, projectRoot, args, options = {}) {
  const child = spawn(pythonExe, ["-u", "-m", "photo_curator", ...args], {
    cwd: projectRoot,
    env: engineEnv(projectRoot, options.env),
    stdio: options.stdio || ["pipe", "pipe", "pipe"],
    windowsHide: true,
  });
  applyBelowNormalPriority(child);
  return child;
}

export function runPythonJson(pythonExe, projectRoot, args, { stdinText = null, timeoutMs = 120000 } = {}) {
  return new Promise((resolve, reject) => {
    const child = spawnPythonEngine(pythonExe, projectRoot, args);
    let stdout = "";
    let stderr = "";
    const timer = timeoutMs
      ? setTimeout(() => {
          try {
            child.kill();
          } catch {}
          reject(new Error(`Python command timed out after ${timeoutMs}ms`));
        }, timeoutMs)
      : null;

    child.stdout.on("data", (d) => {
      stdout += d.toString("utf8");
    });
    child.stderr.on("data", (d) => {
      stderr += d.toString("utf8");
    });
    child.on("error", (err) => {
      if (timer) clearTimeout(timer);
      reject(err);
    });
    child.on("close", (code) => {
      if (timer) clearTimeout(timer);
      const lines = stdout
        .split(/\r?\n/)
        .map((l) => l.trim())
        .filter((l) => l && !l.startsWith("@@EVENT@@ "));
      const lastLine = lines.at(-1) || "";
      try {
        const parsed = JSON.parse(lastLine);
        resolve({ exitCode: code, envelope: parsed, stderr: stderr.trim() });
      } catch {
        resolve({
          exitCode: code ?? 1,
          envelope: {
            contract: 1,
            ok: false,
            error: {
              code: "ENGINE_INVALID_OUTPUT",
              message: stderr.trim() || lastLine || `Python exited with code ${code}`,
            },
          },
          stderr: stderr.trim(),
        });
      }
    });

    if (stdinText !== null) {
      child.stdin.write(stdinText, "utf8");
    }
    child.stdin.end();
  });
}

export async function runDoctor(projectRoot, configStore) {
  const cfg = configStore.load();
  const pythonExe = resolvePython(projectRoot, cfg);

  let nodeSqliteOk = false;
  try {
    await import("node:sqlite");
    nodeSqliteOk = true;
  } catch {
    nodeSqliteOk = false;
  }

  let pyInfo = {
    ok: false,
    executable: pythonExe,
    error: pythonExe ? null : "Python 3.10+ interpreter not found.",
  };

  if (pythonExe) {
    try {
      const { envelope } = await runPythonJson(
        pythonExe,
        projectRoot,
        ["doctor", "--config", configStore.configPath, "--base-dir", projectRoot],
        { timeoutMs: 25000 }
      );
      if (envelope?.ok) {
        pyInfo = {
          ok: Boolean(envelope.data?.core_ok),
          executable: envelope.data?.python_executable || pythonExe,
          version: envelope.data?.python_version,
          clipOk: Boolean(envelope.data?.clip_ok),
          packages: envelope.data?.packages || {},
          gpu: envelope.data?.gpu || { cuda: false, device_name: null },
          models: envelope.data?.models || {},
          cpuWorkers: envelope.data?.cpu_workers,
        };
      } else {
        pyInfo.error = envelope?.error?.message || "Python doctor check failed";
      }
    } catch (err) {
      pyInfo.error = err.message;
    }
  }

  return {
    projectRoot,
    configPath: configStore.configPath,
    node: {
      version: process.version,
      sqliteBuiltin: nodeSqliteOk,
    },
    python: pyInfo,
    gpu: pyInfo.gpu || { cuda: false, device_name: null },
    models: pyInfo.models || {},
    ready: Boolean(pyInfo.ok),
  };
}

function runCommandAsync(cmd, args, cwd, extraEnv = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args, { cwd, env: { ...process.env, ...extraEnv }, windowsHide: true });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (d) => {
      stdout += d.toString("utf8");
    });
    child.stderr.on("data", (d) => {
      stderr += d.toString("utf8");
    });
    child.on("error", reject);
    child.on("close", (code) => resolve({ code, stdout, stderr }));
  });
}

export async function runSetup(
  projectRoot,
  configStore,
  { pythonCmd = null, cuda = false, downloadModels = true } = {}
) {
  const cfg = configStore.load();
  const basePython = pythonCmd || resolvePython(projectRoot, cfg);
  if (!basePython) {
    const err = new Error("No Python 3.10+ interpreter found on system PATH.");
    err.code = "PYTHON_NOT_FOUND";
    err.hint = "Install Python 3.10+ or pass --python <path>.";
    throw err;
  }

  const venvDir = path.join(projectRoot, ".venv");
  const venvPython =
    process.platform === "win32"
      ? path.join(venvDir, "Scripts", "python.exe")
      : path.join(venvDir, "bin", "python");

  if (!fs.existsSync(venvPython)) {
    const mk = await runCommandAsync(basePython, ["-m", "venv", venvDir], projectRoot);
    if (mk.code !== 0) {
      throw new Error(`Failed to create .venv: ${mk.stderr || mk.stdout}`);
    }
  }

  const pipUpgrade = await runCommandAsync(venvPython, ["-m", "pip", "install", "--upgrade", "pip"], projectRoot);
  if (pipUpgrade.code !== 0) {
    throw new Error(`pip upgrade failed: ${pipUpgrade.stderr || pipUpgrade.stdout}`);
  }

  const reqFile = path.join(projectRoot, "requirements.txt");
  const coreInstall = await runCommandAsync(venvPython, ["-m", "pip", "install", "-r", reqFile], projectRoot);
  if (coreInstall.code !== 0) {
    throw new Error(`Failed to install core Python requirements: ${coreInstall.stderr || coreInstall.stdout}`);
  }

  let gpuStatus = "skipped";
  if (cuda) {
    const gpuArgs = [
      "-m",
      "pip",
      "install",
      "torch",
      "open-clip-torch",
      "--index-url",
      "https://download.pytorch.org/whl/cu124",
    ];
    const gRes = await runCommandAsync(venvPython, gpuArgs, projectRoot);
    if (gRes.code !== 0) {
      throw new Error(`CUDA torch install failed: ${gRes.stderr || gRes.stdout}`);
    }
    gpuStatus = "installed_cu124";
  }

  let modelsResult = null;
  if (downloadModels) {
    const dl = await runPythonJson(
      venvPython,
      projectRoot,
      ["download-models", "--config", configStore.configPath, "--base-dir", projectRoot],
      { timeoutMs: 300000 }
    );
    if (!dl.envelope?.ok) {
      throw new Error(dl.envelope?.error?.message || "Model download failed");
    }
    modelsResult = dl.envelope.data;
  }

  return {
    venvPython,
    gpu: gpuStatus,
    models: modelsResult,
  };
}
