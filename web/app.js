const I18N = {
  en: {
    brandSub: "Darkroom Curation Studio",
    navSetup: "Setup & Sources",
    navPipeline: "Pipeline Progress",
    navReview: "Review & Export",
    sourcesTitle: "Photo Source Folders",
    sourcesDesc: "Add one or more directories containing JPG, PNG, WebP, or HEIC photographs. Subfolders become album names automatically.",
    btnBrowseMulti: "+ Browse Folders",
    btnOsPicker: "OS Picker",
    btnPastePaths: "Paste Paths",
    apiTitle: "Vision LLM API & Scoring Mode",
    apiDesc: "Connect any OpenAI-compatible, Responses, Anthropic, Gemini, or local Ollama endpoint — or run completely offline with Local-Only mode.",
    btnTestApi: "Test Connection",
    quickPresets: "Presets:",
    presetLocalOnly: "Local-Only (0 Tokens)",
    lblApiFormat: "API Format",
    lblBaseUrl: "Base URL",
    lblApiKey: "API Key",
    btnClear: "Clear",
    lblStage2Model: "Stage 2 Contact-Sheet Model",
    lblStage3Model: "Stage 3 Audit & Caption Model",
    lblMaxImages: "Sheets Per Vision Call (1–8)",
    lblExtraHeaders: "Optional Custom Headers (JSON)",
    outputTitle: "Output Location & Export Rules",
    outputDesc: "Choose a dedicated folder outside your source photo directories where Accepted photos and manifest.json will be written.",
    lblOutputDir: "Output Folder Path",
    btnBrowse: "Browse",
    lblExportMode: "Export Format",
    optModeJpeg: "Processed Web JPEGs (EXIF stripped)",
    optModeCopy: "Copy Original Files (Lossless)",
    optModeManifest: "JSON Manifest Only",
    lblExportLayout: "Directory Layout",
    optLayoutCat: "Group by Category",
    optLayoutFlat: "Single Flat Folder",
    lblMaxEdge: "JPEG Max Edge (px)",
    lblQuality: "JPEG Quality",
    lblCleanStale: "Safely remove previously exported photos from earlier runs when re-exporting (never touches unrelated files)",
    advTitle: "Advanced Thresholds & Sampling Options",
    lblMinEdge: "Min Short Edge (px)",
    lblMinSharpness: "Min Sharpness",
    lblMmrLambda: "Diversity vs Score (MMR)",
    lblSampleLimit: "Sample Cap / Folder (blank = all)",
    lblEnableCaptions: "Generate bilingual (EN + ZH) titles & captions in Stage 3",
    lblPythonOverride: "Optional Python Executable Override",
    launchCardTitle: "Ready to Run",
    launchCardDesc: "Settings save locally in config.local.json. API keys stay masked across reloads.",
    metricFolders: "Configured Folders",
    metricApiMode: "Scoring Mode",
    metricDbPhotos: "Indexed Photos in DB",
    btnStartFull: "Start Curation Pipeline",
    btnStartLocal: "Run Local Stages Only (0 → 1)",
    btnSaveConfig: "Save Settings",
    pipelineTitle: "Live Pipeline Progress",
    pipelineIdle: "Configure sources in Tab 1 or trigger stages below.",
    btnResumeStage23: "Run VLM Stages (2 → 3)",
    btnRunAll: "Run Full Pipeline",
    btnCancelRun: "Cancel Run",
    btnGoReview: "Open Darkroom Review →",
    st0Name: "Scan & Hash",
    st1aName: "Quality & Privacy",
    st1bName: "CLIP Aesthetic",
    st1cName: "SemDeDup Pool",
    st2Name: "Contact Sheets",
    st3Name: "Finalists & Captions",
    funnelTitle: "Curation Funnel Breakdown",
    colCategory: "Category",
    colTotal: "Total",
    colPrivacy: "Privacy Rej",
    colStage2: "Stage 2 Pool",
    colFinalists: "Finalists",
    colAccepted: "Accepted",
    sheetPreviewTitle: "Latest Set-of-Mark Contact Sheet",
    noSheetYet: "Rendered 3×3 contact sheets appear here during Stage 2.",
    logsTitle: "Engine Output Log",
    btnRefresh: "Refresh Stats",
    viewFinalists: "Finalists (MMR)",
    viewAudited: "Stage 3 Audited",
    viewAccepted: "Accepted",
    viewDeclined: "Declined",
    viewPrivacy: "Privacy Rejected",
    viewTopLocal: "Top Local",
    viewSheets: "Contact Sheets",
    catAll: "All",
    btnAcceptAll: "Accept All Visible",
    lblDestShort: "Output:",
    btnChange: "Change",
    optShortJpeg: "Web JPEG",
    optShortCopy: "Copy Raw",
    optShortJson: "JSON Only",
    lblIncludeFinalists: "+ Finalists",
    btnExportNow: "Export Accepted",
    btnModalAccept: "Accept (A)",
    btnModalDecline: "Decline (X)",
    btnModalReset: "Reset (U)",
    btnSaveMeta: "Save Metadata Edits",
    dirPickerTitle: "Choose Folder(s)",
    btnDirUp: "Up ↑",
    btnGo: "Go",
    btnCancel: "Cancel",
    btnUseCurrentDir: "Select Current Folder",
    btnAddCheckedDirs: "Add Checked Folders",
    pasteTitle: "Batch Add Folder Paths",
    pasteDesc: "Paste one folder path per line (quotes are trimmed automatically).",
    lblPasteCat: "Default Category (blank = folder name)",
    lblPastePrivacy: "Privacy Rule",
    btnAddFolders: "Add Folders",
    emptySources: "No photo folders configured yet. Click '+ Browse Folders' or 'Paste Paths' above to add folders.",
    emptyGrid: "No photos match this filter yet. Run the pipeline first or switch filter tabs.",
    cardAccept: "Accept",
    cardDecline: "Decline",
  },
  zh: {
    brandSub: "暗房筛选与挑片工作台",
    navSetup: "配置与路径",
    navPipeline: "运行进度",
    navReview: "审片与导出",
    sourcesTitle: "照片源目录（支持多选）",
    sourcesDesc: "添加一个或多个存放 JPG / PNG / WebP / HEIC 的文件夹；子文件夹名称会自动识别为相册分组。",
    btnBrowseMulti: "+ 浏览多选目录",
    btnOsPicker: "系统目录弹窗",
    btnPastePaths: "批量粘贴路径",
    apiTitle: "视觉大模型 API 与评分模式",
    apiDesc: "支持 OpenAI 兼容、OpenAI Responses、Anthropic Claude、Google Gemini、本地 Ollama，或选择完全离线 Local-Only 模式。",
    btnTestApi: "测试连接",
    quickPresets: "快捷预设：",
    presetLocalOnly: "纯本地离线 (0 Token)",
    lblApiFormat: "接口格式",
    lblBaseUrl: "接口 Base URL",
    lblApiKey: "API Key 密钥",
    btnClear: "清空",
    lblStage2Model: "Stage 2 拼图粗筛模型",
    lblStage3Model: "Stage 3 终检与文案模型",
    lblMaxImages: "单次最多发送拼图数 (1–8)",
    lblExtraHeaders: "可选自定义请求头 (JSON)",
    outputTitle: "输出路径与导出规则",
    outputDesc: "选择一个独立于照片源文件夹之外的目录，用于保存 Accept 通过的照片与 manifest.json。",
    lblOutputDir: "输出目标文件夹",
    btnBrowse: "浏览选择",
    lblExportMode: "导出方式",
    optModeJpeg: "压缩网页 JPEG（去除 EXIF 隐私）",
    optModeCopy: "原图无损复制",
    optModeManifest: "仅导出 manifest.json",
    lblExportLayout: "输出目录结构",
    optLayoutCat: "按分类建立子目录",
    optLayoutFlat: "平铺在同一目录",
    lblMaxEdge: "JPEG 最大长边 (px)",
    lblQuality: "JPEG 画质",
    lblCleanStale: "重新导出时安全清理之前导出的旧图（仅删除本工具记录文件，绝不删其他文件）",
    advTitle: "高级阈值与采样参数",
    lblMinEdge: "最短边像素下限",
    lblMinSharpness: "最低清晰度阈值",
    lblMmrLambda: "高分与多样性权衡 (MMR)",
    lblSampleLimit: "每目录抽样上限（留空处理全部）",
    lblEnableCaptions: "在 Stage 3 自动生成中英双语标题与图注",
    lblPythonOverride: "可选 Python 解释器路径覆盖",
    launchCardTitle: "准备运行",
    launchCardDesc: "所有配置保存在本地 config.local.json，API 密钥在页面刷新后自动脱敏保存。",
    metricFolders: "已选照片目录数",
    metricApiMode: "当前评分模式",
    metricDbPhotos: "已入库照片数",
    btnStartFull: "保存并开始运行",
    btnStartLocal: "仅运行本地初筛 (0 → 1)",
    btnSaveConfig: "仅保存配置",
    pipelineTitle: "实时流水线监控",
    pipelineIdle: "请在“配置与路径”添加目录后启动，或直接在下方继续执行。",
    btnResumeStage23: "仅运行大模型阶段 (2 → 3)",
    btnRunAll: "运行全流程 (0 → 3)",
    btnCancelRun: "停止运行",
    btnGoReview: "进入暗房审片 →",
    st0Name: "扫描与哈希",
    st1aName: "画质与人脸隐私",
    st1bName: "CLIP 美学打分",
    st1cName: "语义去重收束",
    st2Name: "拼图对比筛选",
    st3Name: "终检与双语文案",
    funnelTitle: "各分类筛选漏斗统计",
    colCategory: "分类",
    colTotal: "总入库",
    colPrivacy: "隐私拦截",
    colStage2: "Stage 2 候选",
    colFinalists: "终选池",
    colAccepted: "已 Accept",
    sheetPreviewTitle: "最新 3×3 Set-of-Mark 拼图",
    noSheetYet: "运行 Stage 2 时会在这里实时预览生成的拼图。",
    logsTitle: "引擎实时日志",
    btnRefresh: "刷新统计",
    viewFinalists: "终选名单 (MMR)",
    viewAudited: "Stage 3 已终检",
    viewAccepted: "已 Accept",
    viewDeclined: "已 Decline",
    viewPrivacy: "隐私已拦截",
    viewTopLocal: "本地高分榜",
    viewSheets: "拼图总览",
    catAll: "全部",
    btnAcceptAll: "全部设为 Accept",
    lblDestShort: "输出：",
    btnChange: "更改",
    optShortJpeg: "网页 JPEG",
    optShortCopy: "原图复制",
    optShortJson: "仅 JSON",
    lblIncludeFinalists: "+ 未决终选图",
    btnExportNow: "导出 Accept 照片",
    btnModalAccept: "Accept 通过 (A)",
    btnModalDecline: "Decline 淘汰 (X)",
    btnModalReset: "重置待定 (U)",
    btnSaveMeta: "保存中英信息修改",
    dirPickerTitle: "选择本地文件夹",
    btnDirUp: "上级目录 ↑",
    btnGo: "跳转",
    btnCancel: "取消",
    btnUseCurrentDir: "选定当前所在目录",
    btnAddCheckedDirs: "添加所选目录",
    pasteTitle: "批量粘贴照片目录路径",
    pasteDesc: "每行粘贴一个文件夹路径（会自动去除首尾引号）。",
    lblPasteCat: "默认分类名（留空则取文件夹名）",
    lblPastePrivacy: "隐私人脸规则",
    btnAddFolders: "添加目录",
    emptySources: "尚未添加照片目录，请点击上方“+ 浏览多选目录”或“批量粘贴路径”。",
    emptyGrid: "当前筛选条件下暂无照片，请先运行流水线或切换顶部筛选页签。",
    cardAccept: "Accept",
    cardDecline: "Decline",
  },
};

const API_PRESETS = {
  local_only: { format: "local_only", baseUrl: "", stage2Model: "", stage3Model: "", maxImagesPerRequest: 4 },
  openai: { format: "openai_compatible", baseUrl: "https://api.openai.com/v1", stage2Model: "gpt-4o-mini", stage3Model: "gpt-4o", maxImagesPerRequest: 4 },
  deepseek: { format: "openai_compatible", baseUrl: "https://api.deepseek.com/v1", stage2Model: "deepseek-chat", stage3Model: "deepseek-chat", maxImagesPerRequest: 4 },
  anthropic: { format: "anthropic", baseUrl: "https://api.anthropic.com/v1", stage2Model: "claude-sonnet-4-20250514", stage3Model: "claude-sonnet-4-20250514", maxImagesPerRequest: 4 },
  gemini: { format: "gemini", baseUrl: "https://generativelanguage.googleapis.com/v1beta", stage2Model: "gemini-2.5-flash", stage3Model: "gemini-2.5-pro", maxImagesPerRequest: 4 },
  ollama: { format: "ollama", baseUrl: "http://127.0.0.1:11434", stage2Model: "qwen2.5vl:7b", stage3Model: "qwen2.5vl:7b", maxImagesPerRequest: 2 },
};

const state = {
  lang: localStorage.getItem("ps_lang") || (navigator.language?.startsWith("zh") ? "zh" : "zh"),
  activeTab: "setup",
  config: null,
  doctor: null,
  stats: null,
  runSnapshot: null,
  sse: null,
  reviewView: "finalists",
  reviewCat: "all",
  items: [],
  selectedIdx: 0,
  clearApiKeyPending: false,
  dirPicker: { mode: "sources", currentPath: "", checked: new Set() },
};

const $ = (id) => document.getElementById(id);

function escapeHtml(str) {
  return String(str ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function showToast(msg, ms = 3400) {
  const el = $("toast");
  el.textContent = msg;
  el.style.display = "block";
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    el.style.display = "none";
  }, ms);
}

function t(key) {
  return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
}

function applyTranslations() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n;
    if (key) el.textContent = t(key);
  });
  $("langToggleBtn").textContent = state.lang === "zh" ? "EN / 中文" : "中文 / EN";
  if (!state.doctor) {
    $("envStatusBtn").textContent = state.lang === "zh" ? "探测环境中..." : "Checking runtime...";
  }
  $("apiKey").placeholder =
    state.lang === "zh"
      ? "输入密钥（留空保留已保存密钥）"
      : "Enter key or leave blank to keep saved";
  $("optLimitPerSource").placeholder = state.lang === "zh" ? "处理全部照片" : "All photos";
  $("optPythonPath").placeholder =
    state.lang === "zh" ? "自动探测 (.venv / 系统 Python)" : "Auto-detect (.venv / system)";
  renderSources();
  renderGrid();
}

function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  $("viewSetup").classList.toggle("active", tabName === "setup");
  $("viewPipeline").classList.toggle("active", tabName === "pipeline");
  $("viewReview").classList.toggle("active", tabName === "review");
  $("kbdHintBar").classList.toggle("hidden", tabName !== "review");

  if (tabName === "review") {
    history.replaceState(null, "", "#review");
    loadReviewStatsAndItems();
  } else {
    history.replaceState(null, "", `#${tabName}`);
  }
  if (tabName === "pipeline") {
    loadStats();
  }
}

async function apiJson(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json();
  if (!res.ok || data.ok === false) {
    const msg = data?.error?.message || data?.message || `HTTP ${res.status}`;
    const err = new Error(msg);
    err.code = data?.error?.code;
    throw err;
  }
  return data;
}

async function loadDoctor() {
  try {
    const doc = await apiJson("/api/doctor");
    state.doctor = doc;
    const chip = $("envStatusBtn");
    if (doc.ready) {
      chip.className = "env-chip mono ready";
      chip.textContent = doc.gpu?.cuda
        ? `GPU: ${doc.gpu.device_name}`
        : `Python ${doc.python?.version || "OK"} · CPU`;
    } else {
      chip.className = "env-chip mono warn";
      chip.textContent = doc.python?.error ? "Setup Needed (Run npm run setup)" : "Runtime Warning";
    }
  } catch (err) {
    $("envStatusBtn").textContent = "Runtime Check Failed";
  }
}

async function loadConfig() {
  const res = await apiJson("/api/config");
  state.config = res.config;
  populateSetupForm(res.config);
}

function populateSetupForm(cfg) {
  $("apiFormat").value = cfg.api?.format || "openai_compatible";
  $("apiBaseUrl").value = cfg.api?.baseUrl || "";
  $("apiKey").value = "";
  state.clearApiKeyPending = false;
  const hasKey = Boolean(cfg.api?.hasApiKey);
  $("savedKeyBadge").textContent = hasKey ? `Saved (${cfg.api.apiKeyMasked})` : "";
  $("savedKeyBadge").classList.toggle("hidden", !hasKey);
  $("btnClearApiKey").classList.toggle("hidden", !hasKey);
  $("stage2Model").value = cfg.api?.stage2Model || "";
  $("stage3Model").value = cfg.api?.stage3Model || "";
  $("maxImagesPerReq").value = cfg.api?.maxImagesPerRequest || 4;
  $("extraHeadersJson").value = JSON.stringify(cfg.api?.extraHeaders || {});

  $("exportOutputDir").value = cfg.export?.outputDir || "";
  $("exportMode").value = cfg.export?.mode || "jpeg";
  $("exportLayout").value = cfg.export?.layout || "by_category";
  $("exportMaxEdge").value = cfg.export?.maxEdge || 2000;
  $("exportQuality").value = cfg.export?.quality || 88;
  $("exportCleanStale").checked = Boolean(cfg.export?.cleanStale);

  $("optMinEdge").value = cfg.options?.minShortEdge ?? 500;
  $("optMinSharpness").value = cfg.options?.minPatchSharpness ?? 22;
  $("optMmrLambda").value = cfg.options?.mmrLambda ?? 0.65;
  $("optLimitPerSource").value = cfg.options?.limitPerSource ?? "";
  $("optEnableCaptions").checked = cfg.options?.enableCaptions !== false;
  $("optPythonPath").value = cfg.pythonPath || "";
  $("advSummaryTag").textContent = `min_edge=${$("optMinEdge").value} · mmr=${$("optMmrLambda").value}`;

  $("reviewOutputPathDisplay").textContent = cfg.export?.outputDir || "./data/exports";
  $("reviewExportMode").value = cfg.export?.mode || "jpeg";
  $("reviewIncludeFinalists").checked = Boolean(cfg.export?.useFinalists);

  syncApiVisibility();
  renderSources();
  updateRailMetrics();
}

function syncApiVisibility() {
  const fmt = $("apiFormat").value;
  const isLocal = fmt === "local_only";
  document.querySelectorAll(".api-remote-field").forEach((el) => el.classList.toggle("hidden", isLocal));
  $("btnTestApi").classList.toggle("hidden", isLocal);
  document.querySelectorAll("#apiPresetBar .pill-chip").forEach((btn) => {
    const p = API_PRESETS[btn.dataset.preset];
    const match =
      p &&
      p.format === fmt &&
      (!p.baseUrl || $("apiBaseUrl").value.startsWith(p.baseUrl.slice(0, 18)));
    btn.classList.toggle("active", Boolean(match));
  });
  $("railApiMode").textContent = fmt;
}

function updateRailMetrics() {
  const count = (state.config?.sources || []).length;
  $("railSourceCount").textContent = String(count);
  $("railApiMode").textContent = $("apiFormat").value;
  if (state.stats) {
    $("railDbPhotos").textContent = String(state.stats.total_photos || 0);
  }
}

function renderSources() {
  const list = $("sourceList");
  const sources = state.config?.sources || [];
  if (!sources.length) {
    list.innerHTML = `<div class="source-empty">${escapeHtml(t("emptySources"))}</div>`;
    return;
  }
  list.innerHTML = sources
    .map(
      (src, idx) => `
    <div class="source-row" data-idx="${idx}">
      <div class="source-row-top">
        <div class="mini-field">
          <span>${state.lang === "zh" ? "照片文件夹路径" : "Folder Path"}</span>
          <input class="mono src-path" data-idx="${idx}" value="${escapeHtml(src.path)}" />
        </div>
        <div class="mini-field">
          <span>${state.lang === "zh" ? "分类标签" : "Category"}</span>
          <input list="categorySuggestions" class="src-cat" data-idx="${idx}" value="${escapeHtml(src.category || "general")}" />
        </div>
        <div class="mini-field">
          <span>${state.lang === "zh" ? "隐私人脸规则" : "Privacy Rule"}</span>
          <select class="src-priv" data-idx="${idx}">
            <option value="strict" ${src.privacyMode === "strict" ? "selected" : ""}>${state.lang === "zh" ? "严格拦截清晰正脸" : "Strict (Reject Faces)"}</option>
            <option value="warn" ${src.privacyMode === "warn" ? "selected" : ""}>${state.lang === "zh" ? "仅警告标记" : "Warn Only"}</option>
            <option value="off" ${src.privacyMode === "off" ? "selected" : ""}>${state.lang === "zh" ? "关闭拦截（人像类）" : "Off (Allow Portraits)"}</option>
          </select>
        </div>
        <button class="btn-danger btn-xs src-remove" data-idx="${idx}" type="button" style="align-self:end;">✕</button>
      </div>
      <div class="source-row-bottom">
        <div class="mini-field">
          <span>${state.lang === "zh" ? "筛选偏好提示（可选，传给 CLIP 与视觉大模型）" : "Optional Curation Focus Prompt"}</span>
          <input class="src-hint" data-idx="${idx}" value="${escapeHtml(src.promptHint || "")}" placeholder="${state.lang === "zh" ? "例如：暖色美食特写、黄金时刻建筑、街头抓拍..." : "e.g. warm restaurant plating, golden hour skyline..."}" />
        </div>
        <div class="mini-field">
          <span>${state.lang === "zh" ? "Stage 2 上限" : "S2 Pool Cap"}</span>
          <input class="mono src-s2" data-idx="${idx}" type="number" min="1" value="${src.stage2Cap ?? 400}" />
        </div>
        <div class="mini-field">
          <span>${state.lang === "zh" ? "终选目标数" : "Finalists"}</span>
          <input class="mono src-fin" data-idx="${idx}" type="number" min="1" value="${src.finalistTarget ?? 25}" />
        </div>
        <div class="mini-field">
          <span>${state.lang === "zh" ? "同相册上限" : "Per-Album Cap"}</span>
          <input class="mono src-alb" data-idx="${idx}" type="number" min="1" value="${src.albumCap ?? 3}" />
        </div>
      </div>
    </div>`
    )
    .join("");

  list.querySelectorAll(".src-path").forEach((inp) => inp.addEventListener("change", (e) => {
    state.config.sources[Number(e.target.dataset.idx)].path = e.target.value.trim();
  }));
  list.querySelectorAll(".src-cat").forEach((inp) => inp.addEventListener("change", (e) => {
    state.config.sources[Number(e.target.dataset.idx)].category = e.target.value.trim() || "general";
  }));
  list.querySelectorAll(".src-priv").forEach((sel) => sel.addEventListener("change", (e) => {
    state.config.sources[Number(e.target.dataset.idx)].privacyMode = e.target.value;
  }));
  list.querySelectorAll(".src-hint").forEach((inp) => inp.addEventListener("change", (e) => {
    state.config.sources[Number(e.target.dataset.idx)].promptHint = e.target.value.trim();
  }));
  list.querySelectorAll(".src-s2").forEach((inp) => inp.addEventListener("change", (e) => {
    state.config.sources[Number(e.target.dataset.idx)].stage2Cap = Number(e.target.value) || 400;
  }));
  list.querySelectorAll(".src-fin").forEach((inp) => inp.addEventListener("change", (e) => {
    state.config.sources[Number(e.target.dataset.idx)].finalistTarget = Number(e.target.value) || 25;
  }));
  list.querySelectorAll(".src-alb").forEach((inp) => inp.addEventListener("change", (e) => {
    state.config.sources[Number(e.target.dataset.idx)].albumCap = Number(e.target.value) || 3;
  }));
  list.querySelectorAll(".src-remove").forEach((btn) => btn.addEventListener("click", (e) => {
    const idx = Number(e.currentTarget.dataset.idx);
    state.config.sources.splice(idx, 1);
    renderSources();
    updateRailMetrics();
  }));
}

function addSourcePaths(pathsList, categoryOverride = "", privacyOverride = "warn") {
  state.config.sources ??= [];
  const existing = new Set(state.config.sources.map((s) => s.path.toLowerCase()));
  let added = 0;
  for (const raw of pathsList) {
    const clean = raw.trim().replace(/^["']|["']$/g, "");
    if (!clean || existing.has(clean.toLowerCase())) continue;
    existing.add(clean.toLowerCase());
    const folderBase = clean.split(/[\\/]/).filter(Boolean).pop() || "general";
    state.config.sources.push({
      path: clean,
      category: categoryOverride && categoryOverride !== "auto" ? categoryOverride : folderBase,
      privacyMode: privacyOverride || "warn",
      promptHint: "",
      stage2Cap: 400,
      stage2AlbumCap: 30,
      finalistTarget: 25,
      albumCap: 3,
    });
    added++;
  }
  renderSources();
  updateRailMetrics();
  return added;
}

function collectSetupPayload() {
  let extraHeaders = {};
  const rawHeaders = $("extraHeadersJson").value.trim();
  if (rawHeaders) {
    try {
      extraHeaders = JSON.parse(rawHeaders);
    } catch {
      throw new Error("Custom Headers must be valid JSON");
    }
  }
  const limRaw = $("optLimitPerSource").value.trim();
  const payload = {
    pythonPath: $("optPythonPath").value.trim(),
    sources: (state.config?.sources || []).map((s) => ({ ...s })),
    api: {
      format: $("apiFormat").value,
      baseUrl: $("apiBaseUrl").value.trim(),
      stage2Model: $("stage2Model").value.trim(),
      stage3Model: $("stage3Model").value.trim() || $("stage2Model").value.trim(),
      captionModel: $("stage3Model").value.trim() || $("stage2Model").value.trim(),
      maxImagesPerRequest: Number($("maxImagesPerReq").value) || 4,
      extraHeaders,
    },
    export: {
      outputDir: $("exportOutputDir").value.trim() || "./data/exports",
      mode: $("exportMode").value,
      layout: $("exportLayout").value,
      maxEdge: Number($("exportMaxEdge").value) || 2000,
      quality: Number($("exportQuality").value) || 88,
      cleanStale: $("exportCleanStale").checked,
      useFinalists: $("reviewIncludeFinalists").checked,
    },
    options: {
      minShortEdge: Number($("optMinEdge").value) || 500,
      minPatchSharpness: Number($("optMinSharpness").value) ?? 22,
      mmrLambda: Number($("optMmrLambda").value) || 0.65,
      limitPerSource: limRaw ? Number(limRaw) : null,
      enableCaptions: $("optEnableCaptions").checked,
    },
  };

  const typedKey = $("apiKey").value.trim();
  if (state.clearApiKeyPending && !typedKey) {
    payload.api.clearApiKey = true;
  } else if (typedKey) {
    payload.api.apiKey = typedKey;
  }
  return payload;
}

async function saveCurrentConfig() {
  const payload = collectSetupPayload();
  const res = await apiJson("/api/config", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  state.config = res.config;
  populateSetupForm(res.config);
  return res.config;
}

async function testApiConnection() {
  const banner = $("apiTestBanner");
  banner.className = "api-test-banner";
  banner.textContent = state.lang === "zh" ? "正在发送测试图片验证视觉 API..." : "Sending test image probe...";
  banner.classList.remove("hidden");
  try {
    const payload = collectSetupPayload();
    const res = await apiJson("/api/config/test-api", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api: payload.api }),
    });
    const r = res.result;
    banner.className = "api-test-banner ok";
    banner.textContent = `✓ OK · ${r.format} · ${r.model} · ${r.latency_ms} ms — ${JSON.stringify(r.response)}`;
  } catch (err) {
    banner.className = "api-test-banner err";
    banner.textContent = `✕ ${err.message}`;
  }
}

/* Directory Browser Modal */
async function openDirPicker(mode) {
  state.dirPicker.mode = mode;
  state.dirPicker.checked.clear();
  const isSources = mode === "sources";
  $("dirModalTitle").textContent = isSources
    ? state.lang === "zh"
      ? "浏览并多选照片源目录"
      : "Browse & Multi-Select Photo Folders"
    : state.lang === "zh"
    ? "选择输出目标目录"
    : "Choose Output Folder";
  $("btnAddCheckedDirs").classList.toggle("hidden", !isSources);
  $("dirModal").classList.remove("hidden");

  try {
    const rootsRes = await apiJson("/api/fs/roots");
    const rootsEl = $("dirRootsList");
    rootsEl.innerHTML = rootsRes.roots
      .map(
        (r) => `<button type="button" class="root-btn mono" data-path="${escapeHtml(r.path)}">${escapeHtml(r.label)}</button>`
      )
      .join("");
    rootsEl.querySelectorAll(".root-btn").forEach((b) =>
      b.addEventListener("click", () => browseInto(b.dataset.path))
    );
    const startPath =
      mode === "output" && $("exportOutputDir").value
        ? $("exportOutputDir").value
        : rootsRes.roots[0]?.path || "";
    await browseInto(startPath);
  } catch (err) {
    showToast(err.message);
  }
}

async function browseInto(dirPath) {
  try {
    const res = await apiJson(`/api/fs/browse?path=${encodeURIComponent(dirPath || "")}`);
    state.dirPicker.currentPath = res.path;
    $("dirPathInput").value = res.path;
    $("btnDirUp").disabled = !res.parent;
    $("btnDirUp").dataset.parent = res.parent || "";
    $("dirCurrentStats").textContent = `${res.directories.length} subfolder(s) · ${res.imageCount}${res.truncatedCount ? "+" : ""} images in this folder`;

    const isMulti = state.dirPicker.mode === "sources";
    const listEl = $("dirEntriesList");
    listEl.innerHTML = res.directories.length
      ? res.directories
          .map(
            (d) => `
        <div class="dir-entry" data-path="${escapeHtml(d.path)}">
          ${isMulti ? `<input type="checkbox" class="dir-chk" data-path="${escapeHtml(d.path)}" ${state.dirPicker.checked.has(d.path) ? "checked" : ""} />` : ""}
          <span>📁</span>
          <span class="dir-entry-name">${escapeHtml(d.name)}</span>
        </div>`
          )
          .join("")
      : `<div style="padding:18px;color:var(--muted);text-align:center;">No subdirectories</div>`;

    listEl.querySelectorAll(".dir-chk").forEach((chk) =>
      chk.addEventListener("click", (e) => {
        e.stopPropagation();
        const p = chk.dataset.path;
        if (chk.checked) state.dirPicker.checked.add(p);
        else state.dirPicker.checked.delete(p);
        updateDirSelectionSummary();
      })
    );
    listEl.querySelectorAll(".dir-entry").forEach((row) =>
      row.addEventListener("dblclick", () => browseInto(row.dataset.path))
    );
    // Single click navigates when in output mode or toggles when clicking directory row
    listEl.querySelectorAll(".dir-entry").forEach((row) =>
      row.addEventListener("click", (e) => {
        if (e.target.classList.contains("dir-chk")) return;
        browseInto(row.dataset.path);
      })
    );
    updateDirSelectionSummary();
  } catch (err) {
    showToast(err.message);
  }
}

function updateDirSelectionSummary() {
  const n = state.dirPicker.checked.size;
  $("dirSelectionSummary").textContent =
    state.dirPicker.mode === "sources" ? `${n} folder(s) checked` : state.dirPicker.currentPath;
  $("btnAddCheckedDirs").textContent =
    state.lang === "zh" ? `添加已选目录 (${n})` : `Add Checked (${n})`;
}

async function pickFolderViaOS(targetMode) {
  try {
    const res = await apiJson("/api/fs/pick-folder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: targetMode === "output" ? "Select Output Folder" : "Select Photo Folder" }),
    });
    if (res.cancelled) return;
    if (res.path) {
      if (targetMode === "sources") {
        addSourcePaths([res.path]);
      } else {
        $("exportOutputDir").value = res.path;
        $("reviewOutputPathDisplay").textContent = res.path;
        if (state.activeTab === "review") {
          await apiJson("/api/config", {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ export: { outputDir: res.path } }),
          });
        }
      }
      showToast(`Selected: ${res.path}`);
    }
  } catch (err) {
    showToast(`${err.message} — Opening built-in browser.`);
    openDirPicker(targetMode);
  }
}

/* Pipeline Execution & SSE */
async function startRun(stages = ["0", "1", "2", "3"]) {
  try {
    await saveCurrentConfig();
    if (!state.config?.sources?.length) {
      showToast(state.lang === "zh" ? "请先至少添加一个照片源目录" : "Add at least one photo folder first.");
      return;
    }
    switchTab("pipeline");
    await apiJson("/api/runs/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ stages }),
    });
    connectSse();
  } catch (err) {
    showToast(err.message, 5000);
  }
}

function connectSse() {
  if (state.sse) {
    state.sse.close();
  }
  const sse = new EventSource("/api/runs/stream");
  state.sse = sse;

  sse.addEventListener("snapshot", (e) => {
    state.runSnapshot = JSON.parse(e.data);
    renderPipelineSnapshot();
  });
  sse.addEventListener("stage", () => refreshRunSnapshot());
  sse.addEventListener("progress", (e) => {
    const p = JSON.parse(e.data);
    if (state.runSnapshot?.stages?.[p.stage]) {
      state.runSnapshot.activeStage = p.stage;
      Object.assign(state.runSnapshot.stages[p.stage], p);
      renderPipelineSnapshot();
    }
  });
  sse.addEventListener("sheet", (e) => {
    const sh = JSON.parse(e.data);
    if (state.runSnapshot) state.runSnapshot.latestSheet = sh;
    renderLatestSheet(sh);
  });
  sse.addEventListener("log", (e) => {
    const entry = JSON.parse(e.data);
    if (state.runSnapshot) {
      state.runSnapshot.logs ??= [];
      state.runSnapshot.logs.push(entry);
      renderLogs();
    }
  });
  sse.addEventListener("done", () => {
    loadStats();
    refreshRunSnapshot();
  });
}

async function refreshRunSnapshot() {
  try {
    const res = await apiJson("/api/runs/current");
    state.runSnapshot = res.run;
    renderPipelineSnapshot();
  } catch {}
}

function renderPipelineSnapshot() {
  const snap = state.runSnapshot;
  if (!snap) return;
  const isRunning = snap.status === "running" || snap.status === "cancelling";

  $("pipelineLiveDot").classList.toggle("hidden", !isRunning);
  $("btnCancelRun").classList.toggle("hidden", !isRunning);
  $("btnPipelineRerun").disabled = isRunning;
  $("btnRunStage23").disabled = isRunning;
  $("btnGoReviewAfterRun").classList.toggle("hidden", snap.status !== "completed" && !state.stats?.total_photos);

  const subtitle =
    snap.status === "running"
      ? `Running ${snap.activeStage || ""}...`
      : snap.status === "completed"
      ? state.lang === "zh"
        ? "全部选定阶段已完成！点击右侧按钮进入暗房 Accept / Decline 审片。"
        : "Pipeline completed! Click Open Darkroom Review to inspect and export."
      : snap.status === "failed"
      ? `Error: ${snap.error?.message || "Run failed"}`
      : t("pipelineIdle");
  $("pipelineSubtitle").textContent = subtitle;

  document.querySelectorAll("#stageStrip .stage-node").forEach((node) => {
    const stName = node.dataset.stage;
    const st = snap.stages?.[stName] || { status: "pending" };
    node.className = `stage-node ${st.status}`;
    node.querySelector(".stage-state").textContent =
      st.status === "running" && st.total ? `${st.current}/${st.total}` : st.status;
  });

  const activeKey = snap.activeStage || (snap.status === "completed" ? "stage3" : null);
  const activeObj = activeKey ? snap.stages?.[activeKey] : null;
  if (activeObj) {
    $("activeStageDetail").textContent = activeObj.detail || `${activeKey} · ${activeObj.status}`;
    $("activeStageCounter").textContent = `${Math.round(activeObj.percent || 0)}%`;
    $("activeStageBar").style.width = `${Math.round(activeObj.percent || 0)}%`;
  } else {
    $("activeStageDetail").textContent = snap.status === "idle" ? "Idle" : snap.status;
    $("activeStageCounter").textContent = snap.status === "completed" ? "100%" : "0%";
    $("activeStageBar").style.width = snap.status === "completed" ? "100%" : "0%";
  }

  if (snap.latestSheet) renderLatestSheet(snap.latestSheet);
  renderLogs();
}

function renderLatestSheet(sh) {
  if (!sh?.sheet_id) return;
  $("latestSheetMeta").textContent = `${sh.sheet_id} (${sh.model || ""})`;
  $("latestSheetBox").innerHTML = `<img src="/sheet/${encodeURIComponent(sh.sheet_id)}.jpg?t=${Date.now()}" alt="${escapeHtml(sh.sheet_id)}" onclick="window.open('/sheet/${encodeURIComponent(sh.sheet_id)}.jpg', '_blank')" />`;
}

function renderLogs() {
  const logs = state.runSnapshot?.logs || [];
  const el = $("logConsole");
  el.textContent = logs.length
    ? logs.map((l) => `[${l.stage || l.level}] ${l.message}`).join("\n")
    : "Ready.";
  el.scrollTop = el.scrollHeight;
}

async function loadStats() {
  try {
    const s = await apiJson("/api/stats");
    state.stats = s;
    updateRailMetrics();

    const cats = s.categories || [];
    const totalFin = cats.reduce((acc, c) => acc + Number(s.by_category_status?.[c]?.finalist || 0), 0);
    $("navReviewBadge").textContent = String(totalFin || s.total_photos || 0);

    $("pipelineTokensLine").textContent = `API calls: ${s.total_api_calls || 0} · Tokens: ${(s.total_tokens || 0).toLocaleString()}`;

    const tbody = $("funnelTableBody");
    if (!cats.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="empty-cell">No photos indexed yet.</td></tr>`;
    } else {
      tbody.innerHTML = cats
        .map((c) => {
          const st = s.by_category_status?.[c] || {};
          const priv = st.privacy_rejected || 0;
          const fin = st.finalist || 0;
          const s2Pool = (st.stage2_candidate || 0) + (st.stage2_winner || 0) + (st.stage2_eliminated || 0) + (st.stage3_audited || 0) + fin;
          const acc = s.decisions?.[c]?.approved || 0;
          return `<tr>
            <td class="mono">${escapeHtml(c)}</td>
            <td class="num">${s.totals?.[c] || 0}</td>
            <td class="num">${priv}</td>
            <td class="num">${s2Pool}</td>
            <td class="num accent-text">${fin}</td>
            <td class="num" style="color:var(--sage);">${acc}</td>
          </tr>`;
        })
        .join("");
    }

    const overall = s.overall_decisions || { approved: 0, rejected: 0, pending: 0 };
    $("decisionTally").innerHTML = `
      <span class="t-acc">Accepted: <b>${overall.approved}</b></span>
      <span class="t-dec">Declined: <b>${overall.rejected}</b></span>
      <span class="t-pen">Pending: <b>${overall.pending}</b></span>`;

    renderCategoryPills(cats);
  } catch {}
}

function renderCategoryPills(cats) {
  const container = $("catTabs");
  const validCats = new Set(["all", ...cats]);
  if (!validCats.has(state.reviewCat)) state.reviewCat = "all";

  container.innerHTML = [
    `<button class="pill ${state.reviewCat === "all" ? "active" : ""}" data-cat="all">${escapeHtml(t("catAll"))}</button>`,
    ...cats.map(
      (c) =>
        `<button class="pill ${state.reviewCat === c ? "active" : ""}" data-cat="${escapeHtml(c)}">${escapeHtml(c)}</button>`
    ),
  ].join("");

  container.querySelectorAll(".pill").forEach((btn) =>
    btn.addEventListener("click", () => {
      state.reviewCat = btn.dataset.cat;
      renderCategoryPills(cats);
      loadReviewItems();
    })
  );
}

/* Tab 3: Darkroom Review & Export */
async function loadReviewStatsAndItems() {
  await loadStats();
  await loadReviewItems();
}

async function loadReviewItems() {
  const grid = $("photoGrid");
  if (state.reviewView === "sheets") {
    const sheets = await apiJson(`/api/sheets?category=${encodeURIComponent(state.reviewCat)}`);
    state.items = [];
    grid.innerHTML = sheets.length
      ? sheets
          .map(
            (sh) => `
        <div class="photo-card" onclick="window.open('/sheet/${encodeURIComponent(sh.sheet_id)}.jpg', '_blank')">
          <div class="thumb-wrap" style="aspect-ratio:1/1">
            <img src="/sheet/${encodeURIComponent(sh.sheet_id)}.jpg" loading="lazy" alt="${escapeHtml(sh.sheet_id)}" />
            <span class="badge-tl mono">${escapeHtml(sh.category)} R${sh.round_num}</span>
          </div>
          <div class="card-body">
            <div class="card-title mono">${escapeHtml(sh.sheet_id)}</div>
            <div class="card-sub">${escapeHtml(sh.model || "")}</div>
          </div>
        </div>`
          )
          .join("")
      : `<div class="source-empty" style="grid-column:1/-1;">No contact sheets rendered yet.</div>`;
    return;
  }

  const items = await apiJson(
    `/api/photos?view=${encodeURIComponent(state.reviewView)}&category=${encodeURIComponent(state.reviewCat)}`
  );
  state.items = items;
  if (state.selectedIdx >= items.length) state.selectedIdx = Math.max(0, items.length - 1);
  renderGrid();
}

function renderGrid() {
  const grid = $("photoGrid");
  if (!grid || state.reviewView === "sheets") return;
  if (!state.items.length) {
    grid.innerHTML = `<div class="source-empty" style="grid-column:1/-1;">${escapeHtml(t("emptyGrid"))}</div>`;
    return;
  }
  grid.innerHTML = state.items
    .map((p, idx) => {
      const cls = [
        "photo-card",
        idx === state.selectedIdx ? "selected" : "",
        p.human_decision === "approved" ? "approved" : p.human_decision === "rejected" ? "rejected" : "",
      ]
        .filter(Boolean)
        .join(" ");
      const score =
        p.stage3_score != null
          ? Number(p.stage3_score).toFixed(1)
          : p.local_score != null
          ? Number(p.local_score).toFixed(2)
          : Number(p.tech_score || 0).toFixed(1);
      const title =
        (state.lang === "zh" ? p.title_zh || p.title_en : p.title_en || p.title_zh) ||
        p.album ||
        p.filename;
      const badge =
        p.human_decision !== "pending"
          ? `<span class="badge-bl mono ${p.human_decision}">${p.human_decision === "approved" ? "ACCEPTED" : "DECLINED"}</span>`
          : "";
      return `
      <div class="${cls}" data-idx="${idx}">
        <div class="thumb-wrap">
          <img src="/img/${p.id}?size=thumb" loading="lazy" alt="${escapeHtml(p.filename)}" />
          <span class="badge-tl mono">${escapeHtml(p.category)}</span>
          <span class="badge-tr mono">★ ${score}</span>
          ${badge}
        </div>
        <div class="card-body">
          <div class="card-title" title="${escapeHtml(title)}">${escapeHtml(title)}</div>
          <div class="card-sub">${escapeHtml(p.album)} · ${escapeHtml(p.date_str || p.reject_reason || p.stage_status)}</div>
          <div class="card-actions">
            <button type="button" class="btn-accept btn-xs act-acc" data-idx="${idx}">${escapeHtml(t("cardAccept"))}</button>
            <button type="button" class="btn-decline btn-xs act-dec" data-idx="${idx}">${escapeHtml(t("cardDecline"))}</button>
          </div>
        </div>
      </div>`;
    })
    .join("");

  grid.querySelectorAll(".photo-card").forEach((card) =>
    card.addEventListener("click", (e) => {
      if (e.target.closest(".card-actions")) return;
      state.selectedIdx = Number(card.dataset.idx);
      renderGrid();
      openModal();
    })
  );
  grid.querySelectorAll(".act-acc").forEach((b) =>
    b.addEventListener("click", (e) => {
      e.stopPropagation();
      setPhotoDecision(Number(b.dataset.idx), "approved");
    })
  );
  grid.querySelectorAll(".act-dec").forEach((b) =>
    b.addEventListener("click", (e) => {
      e.stopPropagation();
      setPhotoDecision(Number(b.dataset.idx), "rejected");
    })
  );
}

function openModal() {
  const p = state.items[state.selectedIdx];
  if (!p) return;
  $("lightboxModal").classList.remove("hidden");
  $("lightboxImg").src = `/img/${p.id}?size=full`;
  const sc =
    p.stage3_score != null
      ? `Stage3 ${Number(p.stage3_score).toFixed(1)}`
      : `Local ${Number(p.local_score ?? p.tech_score ?? 0).toFixed(2)}`;
  $("modalMeta").textContent = `#${p.id} · ${p.category.toUpperCase()} · ${sc} · ${p.human_decision.toUpperCase()}`;
  $("modalReason").textContent =
    p.stage3_reason || p.stage2_reason || p.reject_reason || `Stage status: ${p.stage_status}`;
  $("fTitleEn").value = p.title_en || "";
  $("fTitleZh").value = p.title_zh || "";
  $("fLocEn").value = p.location_en || "";
  $("fLocZh").value = p.location_zh || "";
  $("fCapEn").value = p.caption_en || "";
  $("fCapZh").value = p.caption_zh || "";
  $("modalFile").textContent = p.filepath;
}

function closeModal() {
  $("lightboxModal").classList.add("hidden");
}

async function setPhotoDecision(idx, decision) {
  const p = state.items[idx];
  if (!p) return;
  state.selectedIdx = idx;
  await apiJson("/api/decision", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: p.id, human_decision: decision }),
  });
  p.human_decision = decision;
  renderGrid();
  if (!$("lightboxModal").classList.contains("hidden")) openModal();
  loadStats();
}

async function saveModalMetadata() {
  const p = state.items[state.selectedIdx];
  if (!p) return;
  const payload = {
    id: p.id,
    title_en: $("fTitleEn").value,
    title_zh: $("fTitleZh").value,
    location_en: $("fLocEn").value,
    location_zh: $("fLocZh").value,
    caption_en: $("fCapEn").value,
    caption_zh: $("fCapZh").value,
  };
  await apiJson("/api/decision", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  Object.assign(p, payload);
  renderGrid();
  showToast(state.lang === "zh" ? "元数据已保存。" : "Metadata edits saved.");
}

async function acceptAllVisible() {
  const pendingItems = state.items
    .filter((p) => p.human_decision === "pending")
    .map((p) => ({ id: p.id, human_decision: "approved" }));
  if (!pendingItems.length) {
    showToast(state.lang === "zh" ? "当前列表没有待定照片。" : "No pending photos in current view.");
    return;
  }
  await apiJson("/api/decisions/batch", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ items: pendingItems }),
  });
  state.items.forEach((p) => {
    if (p.human_decision === "pending") p.human_decision = "approved";
  });
  renderGrid();
  loadStats();
  showToast(`Accepted ${pendingItems.length} photo(s).`);
}

async function exportNow() {
  const banner = $("exportResultBanner");
  try {
    const res = await apiJson("/api/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        outputDir: $("exportOutputDir").value.trim(),
        mode: $("reviewExportMode").value,
        layout: $("exportLayout").value,
        maxEdge: Number($("exportMaxEdge").value) || 2000,
        quality: Number($("exportQuality").value) || 88,
        cleanStale: $("exportCleanStale").checked,
        useFinalists: $("reviewIncludeFinalists").checked,
        saveAsDefault: true,
      }),
    });
    banner.classList.remove("hidden");
    banner.textContent =
      state.lang === "zh"
        ? `✓ 已导出 ${res.total} 张照片与 manifest.json 至：${res.target_dir}`
        : `✓ Exported ${res.total} item(s) & manifest.json to: ${res.target_dir}`;
    showToast(`Exported ${res.total} item(s).`);
  } catch (err) {
    banner.classList.add("hidden");
    showToast(err.message, 5000);
  }
}

/* Wire Events */
function wireEvents() {
  document.querySelectorAll(".nav-tab").forEach((btn) =>
    btn.addEventListener("click", () => switchTab(btn.dataset.tab))
  );
  $("langToggleBtn").addEventListener("click", () => {
    state.lang = state.lang === "zh" ? "en" : "zh";
    localStorage.setItem("ps_lang", state.lang);
    applyTranslations();
  });
  $("envStatusBtn").addEventListener("click", async () => {
    await loadDoctor();
    const d = state.doctor;
    if (d) {
      showToast(
        `Node ${d.node?.version} · Python ${d.python?.version || "missing"} · GPU: ${
          d.gpu?.cuda ? d.gpu.device_name : "CPU"
        }`,
        4500
      );
    }
  });

  // Setup
  $("apiFormat").addEventListener("change", syncApiVisibility);
  document.querySelectorAll("#apiPresetBar .pill-chip").forEach((btn) =>
    btn.addEventListener("click", () => {
      const p = API_PRESETS[btn.dataset.preset];
      if (!p) return;
      $("apiFormat").value = p.format;
      $("apiBaseUrl").value = p.baseUrl;
      $("stage2Model").value = p.stage2Model;
      $("stage3Model").value = p.stage3Model;
      $("maxImagesPerReq").value = p.maxImagesPerRequest;
      syncApiVisibility();
    })
  );
  $("btnClearApiKey").addEventListener("click", () => {
    $("apiKey").value = "";
    state.clearApiKeyPending = true;
    $("savedKeyBadge").textContent = "Will clear on save";
  });
  $("btnTestApi").addEventListener("click", testApiConnection);
  $("btnBrowseSources").addEventListener("click", () => openDirPicker("sources"));
  $("btnPickSourceOS").addEventListener("click", () => pickFolderViaOS("sources"));
  $("btnBrowseOutput").addEventListener("click", () => openDirPicker("output"));
  $("btnPickOutputOS").addEventListener("click", () => pickFolderViaOS("output"));
  $("btnReviewPickOutput").addEventListener("click", () => openDirPicker("output"));

  $("btnPastePaths").addEventListener("click", () => {
    $("pastePathsText").value = "";
    $("pasteModal").classList.remove("hidden");
  });
  $("btnClosePasteModal").addEventListener("click", () => $("pasteModal").classList.add("hidden"));
  $("btnCancelPasteModal").addEventListener("click", () => $("pasteModal").classList.add("hidden"));
  $("btnConfirmPastePaths").addEventListener("click", () => {
    const lines = $("pastePathsText").value.split(/\r?\n/);
    const n = addSourcePaths(lines, $("pasteDefaultCat").value.trim(), $("pasteDefaultPrivacy").value);
    $("pasteModal").classList.add("hidden");
    showToast(`Added ${n} folder(s).`);
  });

  // Directory browser controls
  $("btnCloseDirModal").addEventListener("click", () => $("dirModal").classList.add("hidden"));
  $("btnCancelDirModal").addEventListener("click", () => $("dirModal").classList.add("hidden"));
  $("btnDirUp").addEventListener("click", (e) => {
    if (e.currentTarget.dataset.parent) browseInto(e.currentTarget.dataset.parent);
  });
  $("btnDirGo").addEventListener("click", () => browseInto($("dirPathInput").value));
  $("dirPathInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") browseInto($("dirPathInput").value);
  });
  $("btnUseCurrentDir").addEventListener("click", async () => {
    const cur = state.dirPicker.currentPath;
    if (!cur) return;
    if (state.dirPicker.mode === "sources") {
      addSourcePaths([cur]);
    } else {
      $("exportOutputDir").value = cur;
      $("reviewOutputPathDisplay").textContent = cur;
      await apiJson("/api/config", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ export: { outputDir: cur } }),
      });
    }
    $("dirModal").classList.add("hidden");
  });
  $("btnAddCheckedDirs").addEventListener("click", () => {
    const arr = Array.from(state.dirPicker.checked);
    const n = addSourcePaths(arr);
    $("dirModal").classList.add("hidden");
    showToast(`Added ${n} folder(s).`);
  });

  $("btnSaveConfigOnly").addEventListener("click", async () => {
    try {
      await saveCurrentConfig();
      showToast(state.lang === "zh" ? "配置已保存。" : "Settings saved.");
    } catch (err) {
      showToast(err.message, 4500);
    }
  });
  $("btnStartCuration").addEventListener("click", () => startRun(["0", "1", "2", "3"]));
  $("btnStartLocalOnly").addEventListener("click", () => startRun(["0", "1"]));

  // Pipeline buttons
  $("btnPipelineRerun").addEventListener("click", () => startRun(["0", "1", "2", "3"]));
  $("btnRunStage23").addEventListener("click", () => startRun(["2", "3"]));
  $("btnCancelRun").addEventListener("click", async () => {
    await apiJson("/api/runs/cancel", { method: "POST" });
  });
  $("btnGoReviewAfterRun").addEventListener("click", () => switchTab("review"));
  $("btnRefreshPipelineStats").addEventListener("click", () => loadStats());

  // Review buttons
  document.querySelectorAll("#viewTabs .pill").forEach((btn) =>
    btn.addEventListener("click", () => {
      document.querySelectorAll("#viewTabs .pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.reviewView = btn.dataset.view;
      loadReviewItems();
    })
  );
  $("btnAcceptAllVisible").addEventListener("click", acceptAllVisible);
  $("btnExportNow").addEventListener("click", exportNow);

  // Lightbox controls
  $("btnCloseModal").addEventListener("click", closeModal);
  $("lightboxModal").addEventListener("click", (e) => {
    if (e.target === $("lightboxModal")) closeModal();
  });
  $("btnPrevPhoto").addEventListener("click", () => {
    if (!state.items.length) return;
    state.selectedIdx = Math.max(0, state.selectedIdx - 1);
    renderGrid();
    openModal();
  });
  $("btnNextPhoto").addEventListener("click", () => {
    if (!state.items.length) return;
    state.selectedIdx = Math.min(state.items.length - 1, state.selectedIdx + 1);
    renderGrid();
    openModal();
  });
  $("btnModalAccept").addEventListener("click", () => setPhotoDecision(state.selectedIdx, "approved"));
  $("btnModalDecline").addEventListener("click", () => setPhotoDecision(state.selectedIdx, "rejected"));
  $("btnModalReset").addEventListener("click", () => setPhotoDecision(state.selectedIdx, "pending"));
  $("btnSaveMeta").addEventListener("click", saveModalMetadata);

  window.addEventListener("keydown", (e) => {
    if (state.activeTab !== "review") return;
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
      if (e.key === "Escape") document.activeElement.blur();
      return;
    }
    if (!state.items.length) return;
    const modalOpen = !$("lightboxModal").classList.contains("hidden");
    if (e.key === "Escape" && modalOpen) {
      closeModal();
      return;
    }
    if (e.key === "ArrowRight" || e.key.toLowerCase() === "j") {
      state.selectedIdx = Math.min(state.items.length - 1, state.selectedIdx + 1);
      renderGrid();
      if (modalOpen) openModal();
    } else if (e.key === "ArrowLeft" || e.key.toLowerCase() === "k") {
      state.selectedIdx = Math.max(0, state.selectedIdx - 1);
      renderGrid();
      if (modalOpen) openModal();
    } else if (e.key.toLowerCase() === "a") {
      setPhotoDecision(state.selectedIdx, "approved");
    } else if (e.key.toLowerCase() === "x") {
      setPhotoDecision(state.selectedIdx, "rejected");
    } else if (e.key.toLowerCase() === "u") {
      setPhotoDecision(state.selectedIdx, "pending");
    } else if (e.key === " ") {
      e.preventDefault();
      modalOpen ? closeModal() : openModal();
    } else if (e.key.toLowerCase() === "e") {
      e.preventDefault();
      if (!modalOpen) openModal();
      $("fTitleEn").focus();
    }
  });
}

async function boot() {
  wireEvents();
  applyTranslations();

  const initialHash = (location.hash || "").replace(/^#/, "");
  if (initialHash === "review" || initialHash === "pipeline" || initialHash === "setup") {
    switchTab(initialHash);
  }

  // Run slow Python/GPU doctor non-blockingly so UI & #review load in milliseconds
  loadDoctor();
  await Promise.all([loadConfig(), loadStats(), refreshRunSnapshot()]);
  if (state.activeTab === "review") {
    await loadReviewItems();
  }
  connectSse();
}

boot();
