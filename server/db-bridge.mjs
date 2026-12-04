import fs from "node:fs";
import { resolvePython, runPythonJson } from "./python-runtime.mjs";

let cachedSqliteMod = undefined;

async function getSqliteModule() {
  if (cachedSqliteMod !== undefined) return cachedSqliteMod;
  try {
    const mod = await import("node:sqlite");
    cachedSqliteMod = mod.DatabaseSync ? mod : null;
  } catch {
    cachedSqliteMod = null;
  }
  return cachedSqliteMod;
}

function emptyStats() {
  return {
    categories: [],
    totals: {},
    total_photos: 0,
    by_category_status: {},
    decisions: {},
    overall_decisions: { approved: 0, rejected: 0, pending: 0 },
    api_usage: [],
    total_api_calls: 0,
    total_tokens: 0,
  };
}

function mapRow(r) {
  let tags = [];
  if (r.tags_json) {
    try {
      tags = JSON.parse(r.tags_json);
    } catch {
      tags = [];
    }
  }
  return {
    id: Number(r.id),
    filepath: r.filepath,
    filename: r.filename,
    source_root: r.source_root,
    category: r.category,
    privacy_mode: r.privacy_mode,
    album: r.album,
    date_str: r.date_str,
    width: r.width,
    height: r.height,
    tech_score: r.tech_score,
    local_score: r.local_score,
    aesthetic_score: r.aesthetic_score,
    stage_status: r.stage_status,
    reject_reason: r.reject_reason,
    stage2_sheet_id: r.stage2_sheet_id,
    stage2_tier: r.stage2_tier,
    stage2_reason: r.stage2_reason,
    stage3_score: r.stage3_score,
    stage3_sharpness: r.stage3_sharpness,
    stage3_subject: r.stage3_subject,
    stage3_reason: r.stage3_reason,
    mmr_rank: r.mmr_rank,
    title_en: r.title_en,
    title_zh: r.title_zh,
    location_en: r.location_en,
    location_zh: r.location_zh,
    caption_en: r.caption_en,
    caption_zh: r.caption_zh,
    tags,
    human_decision: r.human_decision,
  };
}

export class DbBridge {
  constructor(projectRoot, configStore) {
    this.projectRoot = projectRoot;
    this.configStore = configStore;
  }

  _dbPath() {
    return this.configStore.getDbPath();
  }

  async _withSqlite(fn) {
    const dbPath = this._dbPath();
    if (!fs.existsSync(dbPath)) {
      return { missing: true };
    }
    const mod = await getSqliteModule();
    if (!mod) return { unavailable: true };
    const db = new mod.DatabaseSync(dbPath);
    try {
      db.exec("PRAGMA busy_timeout = 5000;");
      const hasTable = db
        .prepare("SELECT name FROM sqlite_master WHERE type='table' AND name='photos'")
        .get();
      if (!hasTable) return { missing: true };
      return { value: fn(db) };
    } finally {
      db.close();
    }
  }

  async getStats() {
    const res = await this._withSqlite((db) => {
      const by_category_status = {};
      for (const r of db
        .prepare("SELECT category, stage_status, COUNT(*) AS cnt FROM photos GROUP BY category, stage_status")
        .all()) {
        by_category_status[r.category] ??= {};
        by_category_status[r.category][r.stage_status] = Number(r.cnt);
      }

      const totals = {};
      for (const r of db
        .prepare("SELECT category, COUNT(*) AS cnt FROM photos GROUP BY category ORDER BY category ASC")
        .all()) {
        totals[r.category] = Number(r.cnt);
      }

      const decisions = {};
      const overall_decisions = { approved: 0, rejected: 0, pending: 0 };
      for (const r of db
        .prepare("SELECT category, human_decision, COUNT(*) AS cnt FROM photos GROUP BY category, human_decision")
        .all()) {
        decisions[r.category] ??= {};
        decisions[r.category][r.human_decision] = Number(r.cnt);
        if (r.human_decision in overall_decisions) {
          overall_decisions[r.human_decision] += Number(r.cnt);
        }
      }

      const api_usage = db
        .prepare(
          `SELECT stage, model,
                  COUNT(*) AS calls,
                  SUM(CASE WHEN status = 'ok' THEN 1 ELSE 0 END) AS ok_calls,
                  SUM(num_images) AS images_sent,
                  SUM(prompt_tokens) AS prompt_tokens,
                  SUM(completion_tokens) AS completion_tokens,
                  SUM(total_tokens) AS total_tokens,
                  AVG(latency_ms) AS avg_latency_ms
           FROM api_usage
           GROUP BY stage, model
           ORDER BY stage, model`
        )
        .all();

      const total_tokens = api_usage.reduce((acc, u) => acc + Number(u.total_tokens || 0), 0);
      const total_api_calls = api_usage.reduce((acc, u) => acc + Number(u.calls || 0), 0);
      const categories = Object.keys(totals).sort();

      return {
        categories,
        totals,
        total_photos: Object.values(totals).reduce((a, b) => a + b, 0),
        by_category_status,
        decisions,
        overall_decisions,
        api_usage,
        total_api_calls,
        total_tokens,
      };
    });

    if (res.missing) return emptyStats();
    if (!res.unavailable) return res.value;

    const py = resolvePython(this.projectRoot, this.configStore.load());
    if (!py) return emptyStats();
    const out = await runPythonJson(py, this.projectRoot, ["stats", "--db", this._dbPath()]);
    return out.envelope?.ok ? out.envelope.data : emptyStats();
  }

  async listPhotos({ view = "finalists", category = "all", limit = 300 } = {}) {
    const res = await this._withSqlite((db) => {
      let where = "stage_status = 'finalist'";
      let order = "COALESCE(mmr_rank, 9999) ASC, COALESCE(stage3_score, local_score, 0) DESC";
      if (view === "audited") {
        where = "stage_status IN ('finalist', 'stage3_audited')";
        order = "COALESCE(stage3_score, local_score, 0) DESC";
      } else if (view === "approved") {
        where = "human_decision = 'approved'";
        order = "category ASC, COALESCE(mmr_rank, 9999) ASC";
      } else if (view === "rejected") {
        where = "human_decision = 'rejected'";
        order = "category ASC, updated_at DESC";
      } else if (view === "privacy") {
        where = "stage_status = 'privacy_rejected'";
        order = "COALESCE(local_score, tech_score, 0) DESC";
      } else if (view === "top_local") {
        where =
          "stage_status IN ('finalist', 'stage3_audited', 'stage2_winner', 'stage2_candidate', 'stage1_scored')";
        order = "COALESCE(local_score, tech_score, 0) DESC";
      } else if (view === "all") {
        where = "1=1";
        order = "id DESC";
      }

      const params = [];
      if (category && category !== "all") {
        where += " AND category = ?";
        params.push(category);
      }
      params.push(Math.max(1, Math.min(1000, Number(limit) || 300)));
      const rows = db.prepare(`SELECT * FROM photos WHERE ${where} ORDER BY ${order} LIMIT ?`).all(...params);
      return rows.map(mapRow);
    });

    if (res.missing) return [];
    if (!res.unavailable) return res.value;

    const py = resolvePython(this.projectRoot, this.configStore.load());
    if (!py) return [];
    const out = await runPythonJson(py, this.projectRoot, [
      "photos",
      "--db",
      this._dbPath(),
      "--view",
      view,
      "--category",
      category,
      "--limit",
      String(limit),
    ]);
    return out.envelope?.ok ? out.envelope.data : [];
  }

  async updateDecisions(items) {
    const list = Array.isArray(items) ? items : [items];
    const allowed = [
      "human_decision",
      "title_en",
      "title_zh",
      "location_en",
      "location_zh",
      "caption_en",
      "caption_zh",
      "category",
    ];
    for (const item of list) {
      if ("human_decision" in item && !["pending", "approved", "rejected"].includes(item.human_decision)) {
        const err = new Error(`Invalid human_decision: ${item.human_decision}`);
        err.code = "INVALID_DECISION";
        throw err;
      }
    }

    const res = await this._withSqlite((db) => {
      let updated = 0;
      const now = Date.now() / 1000;
      db.exec("BEGIN");
      try {
        for (const item of list) {
          if (!item?.id) continue;
          const sets = [];
          const vals = [];
          for (const field of allowed) {
            if (field in item) {
              sets.push(`${field} = ?`);
              vals.push(item[field]);
            }
          }
          if (sets.length === 0) continue;
          sets.push("updated_at = ?");
          vals.push(now);
          vals.push(Number(item.id));
          db.prepare(`UPDATE photos SET ${sets.join(", ")} WHERE id = ?`).run(...vals);
          updated++;
        }
        db.exec("COMMIT");
      } catch (e) {
        db.exec("ROLLBACK");
        throw e;
      }
      return { updated };
    });

    if (res.missing) return { updated: 0 };
    if (!res.unavailable) return res.value;

    const py = resolvePython(this.projectRoot, this.configStore.load());
    if (!py) throw new Error("No SQLite backend or Python interpreter available.");
    const out = await runPythonJson(
      py,
      this.projectRoot,
      ["decision", "--db", this._dbPath(), "--payload-stdin"],
      { stdinText: JSON.stringify(list) }
    );
    if (!out.envelope?.ok) {
      throw new Error(out.envelope?.error?.message || "Failed to update decisions");
    }
    return out.envelope.data;
  }

  async listSheets(category = "all") {
    const res = await this._withSqlite((db) => {
      if (category && category !== "all") {
        return db
          .prepare(
            "SELECT sheet_id, category, round_num, image_path, model, created_at FROM contact_sheets WHERE category = ? ORDER BY created_at DESC"
          )
          .all(category);
      }
      return db
        .prepare(
          "SELECT sheet_id, category, round_num, image_path, model, created_at FROM contact_sheets ORDER BY created_at DESC"
        )
        .all();
    });

    if (res.missing) return [];
    if (!res.unavailable) return res.value;

    const py = resolvePython(this.projectRoot, this.configStore.load());
    if (!py) return [];
    const out = await runPythonJson(py, this.projectRoot, [
      "sheets",
      "--db",
      this._dbPath(),
      "--category",
      category,
    ]);
    return out.envelope?.ok ? out.envelope.data : [];
  }

  async getSheetImagePath(sheetId) {
    const res = await this._withSqlite((db) => {
      const row = db
        .prepare("SELECT image_path FROM contact_sheets WHERE sheet_id = ?")
        .get(sheetId);
      return row?.image_path || null;
    });
    if (!res.missing && !res.unavailable && res.value) {
      return res.value;
    }
    const candidate = `${this.configStore.getSheetsDir()}/${sheetId}.jpg`;
    return fs.existsSync(candidate) ? candidate : null;
  }
}
