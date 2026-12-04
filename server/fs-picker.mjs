import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const IMAGE_EXTS = new Set([".jpg", ".jpeg", ".png", ".webp", ".heic"]);
const SKIP_DIR_NAMES = new Set([
  "$recycle.bin",
  "system volume information",
  "node_modules",
  ".git",
  ".venv",
  "__pycache__",
]);

export function listRoots() {
  const roots = [];
  const home = os.homedir();
  const quickCandidates = [
    { label: "Pictures", dir: path.join(home, "Pictures") },
    { label: "Desktop", dir: path.join(home, "Desktop") },
    { label: "Downloads", dir: path.join(home, "Downloads") },
    { label: "Home", dir: home },
  ];
  for (const q of quickCandidates) {
    if (fs.existsSync(q.dir)) {
      roots.push({ label: q.label, path: q.dir, kind: "shortcut" });
    }
  }

  if (process.platform === "win32") {
    for (let code = 67; code <= 90; code++) {
      // C:\ through Z:\
      const drive = `${String.fromCharCode(code)}:\\`;
      try {
        if (fs.existsSync(drive)) {
          roots.push({ label: drive, path: drive, kind: "drive" });
        }
      } catch {
        // Ignore unreachable drives
      }
    }
  } else {
    roots.push({ label: "/", path: "/", kind: "drive" });
    if (fs.existsSync("/Volumes")) {
      roots.push({ label: "/Volumes", path: "/Volumes", kind: "drive" });
    }
  }

  return roots;
}

export function browseDirectory(inputPath) {
  const target = inputPath && String(inputPath).trim()
    ? path.resolve(String(inputPath).trim())
    : os.homedir();

  if (!fs.existsSync(target)) {
    const err = new Error(`Directory not found: ${target}`);
    err.code = "PATH_NOT_FOUND";
    throw err;
  }

  const stat = fs.statSync(target);
  if (!stat.isDirectory()) {
    const err = new Error(`Path is not a directory: ${target}`);
    err.code = "NOT_A_DIRECTORY";
    throw err;
  }

  const entries = fs.readdirSync(target, { withFileTypes: true });
  const directories = [];
  let imageCount = 0;
  let scannedFiles = 0;

  for (const entry of entries) {
    if (entry.name.startsWith(".") || SKIP_DIR_NAMES.has(entry.name.toLowerCase())) {
      continue;
    }
    if (entry.isDirectory()) {
      directories.push({
        name: entry.name,
        path: path.join(target, entry.name),
      });
    } else if (entry.isFile() && scannedFiles < 1000) {
      scannedFiles++;
      const ext = path.extname(entry.name).toLowerCase();
      if (IMAGE_EXTS.has(ext)) {
        imageCount++;
      }
    }
  }

  directories.sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" }));
  const parsed = path.parse(target);
  const parent = target !== parsed.root ? path.dirname(target) : null;

  return {
    path: target,
    parent,
    directories,
    imageCount,
    truncatedCount: scannedFiles >= 1000,
  };
}

function runDialogCommand(cmd, args, timeoutMs = 120000) {
  return new Promise((resolve) => {
    const child = spawn(cmd, args, { windowsHide: false });
    let stdout = "";
    let stderr = "";
    const timer = setTimeout(() => {
      try {
        child.kill();
      } catch {}
      resolve({ code: -1, stdout: "", stderr: "Dialog timed out" });
    }, timeoutMs);

    child.stdout.on("data", (d) => {
      stdout += d.toString("utf8");
    });
    child.stderr.on("data", (d) => {
      stderr += d.toString("utf8");
    });
    child.on("error", (err) => {
      clearTimeout(timer);
      resolve({ code: -1, stdout: "", stderr: err.message });
    });
    child.on("close", (code) => {
      clearTimeout(timer);
      resolve({ code, stdout: stdout.trim(), stderr: stderr.trim() });
    });
  });
}

export async function pickNativeFolder({ title = "Select Photo Folder", initialDir = "" } = {}) {
  if (process.platform === "win32") {
    const startDir =
      initialDir && fs.existsSync(initialDir) ? path.resolve(initialDir) : os.homedir();
    const safeTitle = String(title).replace(/'/g, "''");
    const safeStart = startDir.replace(/'/g, "''");
    const script = [
      "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)",
      "Add-Type -AssemblyName System.Windows.Forms",
      "$dlg = New-Object System.Windows.Forms.FolderBrowserDialog",
      `$dlg.Description = '${safeTitle}'`,
      `$dlg.SelectedPath = '${safeStart}'`,
      "$dlg.ShowNewFolderButton = $true",
      "$owner = New-Object System.Windows.Forms.Form",
      "$owner.TopMost = $true",
      "$res = $dlg.ShowDialog($owner)",
      "$owner.Dispose()",
      "if ($res -eq [System.Windows.Forms.DialogResult]::OK -and $dlg.SelectedPath) { Write-Output $dlg.SelectedPath } else { exit 3 }",
    ].join("; ");

    const res = await runDialogCommand("powershell", [
      "-NoProfile",
      "-STA",
      "-Command",
      script,
    ]);
    if (res.code === 0 && res.stdout) {
      return { ok: true, path: res.stdout };
    }
    if (res.code === 3) {
      return { ok: true, cancelled: true };
    }
    return {
      ok: false,
      code: "NATIVE_PICKER_UNAVAILABLE",
      message: res.stderr || "OS folder dialog unavailable in this session.",
      hint: "Use the built-in folder browser in the web UI.",
    };
  }

  if (process.platform === "darwin") {
    const res = await runDialogCommand("osascript", [
      "-e",
      `POSIX path of (choose folder with prompt "${String(title).replace(/"/g, '\\"')}")`,
    ]);
    if (res.code === 0 && res.stdout) {
      return { ok: true, path: res.stdout.replace(/\/$/, "") };
    }
    return { ok: true, cancelled: true };
  }

  const res = await runDialogCommand("zenity", [
    "--file-selection",
    "--directory",
    `--title=${title}`,
  ]);
  if (res.code === 0 && res.stdout) {
    return { ok: true, path: res.stdout };
  }
  return {
    ok: false,
    code: "NATIVE_PICKER_UNAVAILABLE",
    message: res.stderr || "Native folder picker unavailable.",
    hint: "Use the built-in folder browser.",
  };
}
