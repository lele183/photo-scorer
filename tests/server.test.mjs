import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { startServer } from "../server/app.mjs";
import { ConfigStore, maskConfig } from "../server/config-store.mjs";
import { browseDirectory, listRoots } from "../server/fs-picker.mjs";
import { resolvePython } from "../server/python-runtime.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, "..");

function createSyntheticTestJpeg(pyExe, filePath, variant = 0) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  const script = `
from PIL import Image, ImageDraw
im = Image.new("RGB", (680, 520), (18, 22, 30))
draw = ImageDraw.Draw(im)
variant = ${Number(variant)}
if variant == 0:
    for y in range(0, 520, 4):
        draw.line([(0, y), (680, y)], fill=(min(255, 30 + y // 3), 60, 45), width=3)
    draw.ellipse([190, 110, 490, 410], fill=(230, 145, 65), outline=(250, 240, 220), width=4)
elif variant == 1:
    for x in range(0, 680, 28):
        draw.rectangle([x, 40, x + 16, 480], fill=(70, 130, 195))
    draw.polygon([(80, 460), (340, 90), (600, 460)], fill=(235, 195, 110))
else:
    for y in range(0, 520, 6):
        draw.line([(0, y), (680, y)], fill=(35, min(255, 50 + y // 4), 120), width=4)
    draw.polygon([(0, 520), (220, 210), (430, 520)], fill=(22, 30, 40))
    draw.polygon([(260, 520), (490, 170), (680, 520)], fill=(30, 42, 56))
    draw.ellipse([480, 70, 570, 160], fill=(245, 210, 120))
im.save(r"""${filePath}""", format="JPEG", quality=92)
`;
  const res = spawnSync(pyExe, ["-c", script], { encoding: "utf8", windowsHide: true });
  assert.equal(res.status, 0, res.stderr || res.stdout);
}

test("ConfigStore masks and preserves API key safely", () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ps-cfg-"));
  try {
    const store = new ConfigStore(PROJECT_ROOT, path.join(tmp, "config.local.json"));
    const saved = store.save({
      sources: [{ path: path.join(tmp, "photos"), category: "travel", privacyMode: "strict" }],
      api: { format: "openai_compatible", baseUrl: "https://api.example.com/v1", apiKey: "sk-secret-987654" },
      export: { outputDir: path.join(tmp, "exports") },
    });
    assert.equal(saved.api.apiKey, "sk-secret-987654");

    const masked = maskConfig(saved);
    assert.equal(masked.api.apiKey, undefined);
    assert.equal(masked.api.hasApiKey, true);
    assert.match(masked.api.apiKeyMasked, /7654$/);

    // Updating unrelated field without resending key preserves saved secret
    const updated = store.save({ api: { stage2Model: "gpt-4o" } });
    assert.equal(updated.api.apiKey, "sk-secret-987654");
    assert.equal(updated.api.stage2Model, "gpt-4o");

    // Reject export inside source folder
    assert.throws(
      () => store.save({ export: { outputDir: path.join(tmp, "photos", "sub") } }),
      (err) => err.code === "OUTPUT_INSIDE_INPUT"
    );
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test("Filesystem browser lists roots, directories, and image counts", () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ps-fs-"));
  try {
    const sub = path.join(tmp, "AlbumA");
    fs.mkdirSync(sub, { recursive: true });
    fs.writeFileSync(path.join(tmp, "sample.jpg"), "fake");
    const roots = listRoots();
    assert.ok(roots.length >= 1);
    const browse = browseDirectory(tmp);
    assert.equal(browse.imageCount, 1);
    assert.equal(browse.directories.length, 1);
    assert.equal(browse.directories[0].name, "AlbumA");
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test("Full HTTP server + SSE run + Accept/Decline + Thumbnail + Export flow", async () => {
  const cfgStore = new ConfigStore(PROJECT_ROOT);
  const pyExe = resolvePython(PROJECT_ROOT, cfgStore.load());
  assert.ok(pyExe, "Python runtime must be available for integration test");

  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ps-e2e-"));
  const srcA = path.join(tmp, "sources", "food");
  const srcB = path.join(tmp, "sources", "architecture");
  const dataDir = path.join(tmp, "data");
  const outDir = path.join(tmp, "exports");
  const customCfgPath = path.join(tmp, "config.local.json");

  createSyntheticTestJpeg(pyExe, path.join(srcA, "Studio", "sunset_orb_20260501.jpg"), 0);
  createSyntheticTestJpeg(pyExe, path.join(srcA, "Gallery", "golden_arch_20260502.jpg"), 1);
  createSyntheticTestJpeg(pyExe, path.join(srcB, "Alpine", "mountain_moon_20260503.jpg"), 2);

  const srv = await startServer({ projectRoot: PROJECT_ROOT, configPath: customCfgPath, port: 0 });
  try {
    // 1. Check doctor & schema
    const schema = await (await fetch(`${srv.url}/api/schema`)).json();
    assert.equal(schema.contract, 1);

    const doc = await (await fetch(`${srv.url}/api/doctor`)).json();
    assert.equal(doc.ok, true);
    assert.equal(doc.python.ok, true);

    // 2. Save multi-folder config with local_only mode + custom dataDir
    const putRes = await fetch(`${srv.url}/api/config`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        dataDir,
        sources: [
          {
            path: srcA,
            category: "artwork",
            privacyMode: "off",
            promptHint: "minimalist warm orange circle and striped architectural light illustration",
            finalistTarget: 2,
          },
          {
            path: srcB,
            category: "nature",
            privacyMode: "off",
            promptHint: "minimalist night mountain peaks with glowing full moon gradient",
            finalistTarget: 1,
          },
        ],
        api: { format: "local_only" },
        export: { outputDir: outDir, mode: "jpeg", layout: "by_category" },
      }),
    });
    assert.equal(putRes.status, 200);

    // Reject invalid inline config passed to /api/runs/start with 400
    const badRunStart = await fetch(`${srv.url}/api/runs/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ config: { export: { outputDir: path.join(srcA, "nested") } } }),
    });
    const badRunBody = await badRunStart.json();
    assert.equal(badRunStart.status, 400);
    assert.equal(badRunBody.error?.code, "OUTPUT_INSIDE_INPUT");

    // 3. Start Stages 0,1 run and wait for completion
    const runStart = await fetch(`${srv.url}/api/runs/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ stages: ["0", "1"] }),
    });
    assert.equal(runStart.status, 202);

    let snapshot = null;
    for (let i = 0; i < 60; i++) {
      await new Promise((r) => setTimeout(r, 400));
      const cur = await (await fetch(`${srv.url}/api/runs/current`)).json();
      snapshot = cur.run;
      if (snapshot.status === "completed" || snapshot.status === "failed") break;
    }
    assert.equal(snapshot.status, "completed", JSON.stringify(snapshot.error || snapshot));

    // 4. Verify dynamic categories, finalists, thumbnail rendering & Accept/Decline
    const stats = await (await fetch(`${srv.url}/api/stats`)).json();
    assert.equal(stats.total_photos, 3);
    assert.deepEqual(stats.categories.sort(), ["artwork", "nature"]);

    const finalists = await (await fetch(`${srv.url}/api/photos?view=finalists`)).json();
    assert.equal(finalists.length, 3);

    const first = finalists[0];
    const thumbRes = await fetch(`${srv.url}/img/${first.id}?size=thumb`);
    assert.equal(thumbRes.status, 200);
    assert.equal(thumbRes.headers.get("content-type"), "image/jpeg");
    const thumbBytes = new Uint8Array(await thumbRes.arrayBuffer());
    assert.ok(thumbBytes.length > 500);

    // Mark Accept + Decline
    const accRes = await fetch(`${srv.url}/api/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: finalists[0].id, human_decision: "approved", title_en: "Bistro Plate" }),
    });
    assert.equal(accRes.status, 200);

    const decRes = await fetch(`${srv.url}/api/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: finalists[1].id, human_decision: "rejected" }),
    });
    assert.equal(decRes.status, 200);

    // 5. Export accepted photo to custom folder
    const expRes = await fetch(`${srv.url}/api/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ outputDir: outDir, mode: "jpeg", layout: "by_category" }),
    });
    const expBody = await expRes.json();
    assert.equal(expRes.status, 200);
    assert.equal(expBody.ok, true);
    assert.equal(expBody.total, 1);
    assert.ok(fs.existsSync(path.join(outDir, "manifest.json")));

    // 6. Test agent CLI doctor & status JSON contract against custom config
    const cliStatus = spawnSync(
      process.execPath,
      [path.join(PROJECT_ROOT, "bin", "photo-scorer.mjs"), "status", "--config", customCfgPath, "--json"],
      { encoding: "utf8", windowsHide: true }
    );
    assert.equal(cliStatus.status, 0, cliStatus.stderr);
    const parsedCli = JSON.parse(cliStatus.stdout);
    assert.equal(parsedCli.contract, 1);
    assert.equal(parsedCli.ok, true);
    assert.equal(parsedCli.data.total_photos, 3);
    assert.equal(parsedCli.data.overall_decisions.approved, 1);
    assert.equal(parsedCli.data.overall_decisions.rejected, 1);
  } finally {
    await srv.stop();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
