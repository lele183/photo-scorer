# Photo Scorer · 暗房智能选片工作室

[English](README.md) | **简体中文**

![Node >=20](https://img.shields.io/badge/node-%3E%3D20-339933?logo=node.js&logoColor=white)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Agent Contract v1](https://img.shields.io/badge/agent_contract-v1-D99B43)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)

一个本地优先、独立运行且对 **AI Agent 友好** 的智能选片 Web 应用与命令行工具。支持多目录照片导入、实时流水线进度、通用视觉大模型 API（以及零 Token 纯本地离线模式）、流畅的 **暗房键盘快审界面（Accept / Decline）** 与安全无损导出。

<p align="center">
  <img src="docs/images/pipeline-funnel-zh.svg" alt="四阶段智能选片漏斗" width="100%">
</p>

---

## 核心特性

- **本地优先的四阶段漏斗**：支持 JPG、PNG、WebP、HEIC 多目录扫描入库（`Stage 0`）；CPU 阶段完成清晰度/曝光质检、YuNet 正脸隐私拦截与连拍去重（`Stage 1A`）；GPU/CPU 自动回退执行 CLIP ViT-L-14 + LAION Aesthetic v2 美学与主题契合评分（`Stage 1B`）；语义近重合并与单相册配额封顶（`Stage 1C`）。
- **全链路视觉 Token 节省 98.96%**：本地 Stage 1 零 API 过滤 `97.5%` 照片；Stage 2 将每 9 张候选图打包为 `1152×1152` 3×3 Set-of-Mark 拼图（相比单图直调节省 `87.0%` Token），5.4 万张实测全库摊薄 **每千张原始图仅 8.60K tokens（单图 8.60）**，关闭配文仅 **每千张 4.69K（单图 4.69）**。
- **零 Token 纯本地模式（`local_only`）**：完全离线运行 `Stage 0 + Stage 1 + MMR` 多样性重排，不产生任何外部 API 调用与费用。
- **全格式视觉模型接入**：原生支持 `openai_compatible`、`openai_responses`、`anthropic`、`gemini`、`ollama` 及 `local_only`。
- **高效暗房审片台**：暗色调网格与全屏灯箱支持纯键盘快审（`A` 通过、`X` 淘汰、`Space` 灯箱、`E` 编辑中英双语标题与配文），流水线通过 SSE 实时推送阶段进度与拼图预览。
- **AI Agent 原生契约与安全边界**：全 CLI 支持 `--json` 标准信封输出（`{"contract": 1, "ok": ...}`）与 `--events-jsonl` 结构化事件流；API Key 脱敏返回；Windows 下自动以 `BelowNormal` 优先级运行并预留桌面核心；严格禁止将导出目录设为输入源目录或其子目录。

---

## 3×3 网格拼图与暗房审片流程

<p align="center">
  <img src="docs/images/contact-sheet-darkroom-zh.svg" alt="Stage 2 3x3 网格拼图与暗房审片台示意" width="100%">
</p>

---

## 实测性能、Token 成本与硬件要求

基于 **54,257 张真实照片图库（`80.20 GB`，3 个分类：`51,147` JPG + `2,211` PNG + `899` HEIC）** 在默认配置（`cpu_workers=12`、`gpu_batch_size=64` fp16、`stage2_workers=2`、`stage3_workers=4`、Windows `BelowNormal` 后台优先级）下于 **Intel Core i7-12700K + 48 GB 内存 + NVIDIA RTX 4070（12 GB 显存）** 实测：

<p align="center">
  <img src="docs/images/benchmark-metrics-zh.svg" alt="真实大图库性能、Token 成本与硬件基准（54,257 张）" width="100%">
</p>

### Token 消耗与漏斗收敛汇总（54,257 张原始照片）

| 阶段 / 模式 | 照片规模收敛 | 调用次数 / 模型档位 | 单张 / 单表实测消耗 | 全库摊薄（每千张 / 单图） |
|---|---|---|---|---|
| `Stage 0 + 1`（入库、隐私、CLIP/LAION、语义去重） | `54,257` → `1,354`（本地过滤 `97.5%`） | `0` 次 API 调用 | `0` | `0` |
| `Stage 2`（3×3 Set-of-Mark 拼图粗筛） | `1,354` 候选 → `163` 拼图 → `117` | `42` 次（`轻量视觉模型`） | `116.7` / 图（`969.7` / 拼图，较单图省 `87.0%`） | `2.91K / 2.91` |
| `Stage 3A`（`1024px` 原图高分终检） | `117` 审核 → `108` 通过 → `40` MMR 终选 | `117` 次（`轻量视觉模型`） | `825.7` / 图（`684.7` 输入 + `141.0` 输出） | `1.78K / 1.78` |
| `Stage 3C`（`1024px` 中英双语标题配文） | `40` 张终选（暗房人工最终采纳 `35` 张） | `40` 次（`高精细视觉模型`） | `5,294.9` / 图（若改用轻量模型约 `850–1,000`） | `3.90K / 3.90` |
| **合计 · 完整四阶段（Stage 0–3）** | **`54,257` → `40` 张终选** | **`199` 次调用（`466,459` tokens）** | **—** | **`8.60K / 8.60`（较逐张直调 `825.7K/千张` 省 `98.96%`）** |
| **合计 · 仅选片评分（关闭配文）** | **`54,257` → `40` 张终选** | **`159` 次调用（`254,661` tokens）** | **—** | **`4.69K / 4.69`（较逐张直调省 `99.43%`）** |
| **`local_only` 纯本地模式（Stage 0 + 1）** | **`54,257` → 本地 MMR 终选** | **`0` 次 API 调用** | **`0`** | **`0`** |

- **全库端到端实测耗时（54,257 张）**：`local_only` 纯本地模式 **`62.9 分钟`**（`14.38 img/s`，约 `1.16 分钟 / 千张`）；完整四阶段 VLM 模式 **`73.2 分钟`**（`12.36 img/s`，约 `1.35 分钟 / 千张`）。

### 各运行模式硬件配置要求

| 运行模式 | 核心组件 | 显卡 / 显存要求 | 系统内存（RAM） | 说明与实测占用 |
|---|---|---|---|---|
| **CPU 轻量降级模式** | NR-IQA + YuNet + 可选 VLM（免装 `torch`） | 无独显要求（核显即可） | **最低 `4 GB`** · 推荐 `8 GB+` | 12 并发 YuNet 进程常驻约 `534 MB` RSS |
| **GPU 完整美学模式（推荐）** | CLIP `ViT-L-14` + LAION v2（`fp16`） | **最低 `4 GB` CUDA**（`batch=16–32`）· **推荐 `6–8 GB+`**（`batch=64`） | **最低 `8 GB`** · 推荐 `16 GB+` | 默认 `batch=64` 显存峰值 `2.68 GB`，进程 RSS 峰值 `3.85 GB` |
| **CPU 完整美学模式** | PyTorch CPU 版 CLIP `ViT-L-14` + LAION v2 | 无独显要求 | **最低 `8 GB`** · 推荐 `16 GB` | 无 GPU 时自动回退，建议用于 `< 1,000` 张小图库 |

---

## 快速上手（个人用户）

1. 确保本机已安装 **Node.js `>=20`** 与 **Python `3.10+`**。
2. 首次初始化环境（创建 `.venv`、安装依赖并下载 YuNet 人脸检测与 LAION 美学权重）：
   ```sh
   npm run setup
   # 若配备 NVIDIA RTX 显卡，可安装 CUDA 版 PyTorch 加速 CLIP 推理
   npm run setup -- --cuda
   ```
3. 启动独立暗房工作室 Web 应用：
   ```sh
   npm start
   ```
   浏览器会自动打开本地暗房界面（默认 `http://127.0.0.1:8765`），包含三个核心工作区：
   - **Tab 1 · 目录与接口（Setup）**：通过内置目录浏览器、系统原生文件夹弹窗或批量粘贴路径添加多个照片目录；按目录单独配置分类名与隐私模式；选择并测试视觉 API 格式（`OpenAI-Compatible`、`OpenAI Responses`、`Anthropic Claude`、`Google Gemini`、`Ollama` 或 `Local-Only`）与导出目标目录。
   - **Tab 2 · 流水线进度（Pipeline）**：点击 **开始选片** 后实时查看 `Stage 0` → `Stage 1A/1B/1C` → `Stage 2 拼图初选` → `Stage 3 终检与配文` 各阶段进度、漏斗统计、Token 消耗及最新生成的 3×3 拼图。
   - **Tab 3 · 暗房审片与导出（Review & Export）**：在暗房网格与灯箱中快速审核终选照片，按需微调中英文标题/地点/配文，选择导出格式（`网页 JPEG`、`原图无损复制` 或 `仅 JSON 清单`），点击 **导出 Accept 照片** 即可完成输出。

如果数据库已存在，只想直接打开审片台：
```sh
npm run review
```

### 暗房审片快捷键

| 按键 | 功能 |
|---|---|
| `A` | Accept 通过当前照片 |
| `X` | Decline 淘汰当前照片 |
| `U` | 重置为待审核状态 |
| `←` / `K` | 上一张照片 |
| `→` / `J` | 下一张照片 |
| `Space` | 打开 / 关闭全屏大图灯箱 |
| `E` | 打开灯箱并聚焦中英双语标题配文编辑区 |
| `Esc` | 关闭灯箱（或退出当前输入框焦点） |

---

## 支持的视觉 API 格式

| 格式标识 | 接口路径风格 | 典型适用服务 |
|---|---|---|
| `openai_compatible` | `POST /v1/chat/completions` | OpenAI、DeepSeek、OpenRouter、vLLM、SiliconFlow、百炼 DashScope 等 |
| `openai_responses` | `POST /v1/responses` | OpenAI Responses API 及兼容网关 |
| `anthropic` | `POST /v1/messages` | Anthropic Claude |
| `gemini` | `POST /v1beta/models/{model}:generateContent` | Google Gemini API |
| `ollama` | `POST /api/chat` | 本地 Ollama 多模态模型（`qwen2.5vl`、`llama3.2-vision`、`gemma3` 等） |
| `local_only` | 纯本地离线（0 次 API 调用） | CPU 画质检测 + YuNet 隐私过滤 + CLIP/LAION 美学评分 + MMR 多样性终选 |

---

## 系统架构

```mermaid
flowchart LR
  UI["暗房 Web 界面 (web/)"] --> API["Node HTTP + SSE 服务 (server/app.mjs)"]
  CLI["Agent 与用户 CLI (bin/photo-scorer.mjs)"] --> API
  CLI --> PY["Python 选片引擎 (engine/photo_curator/)"]
  API --> CFG["ConfigStore 配置存储 (config.local.json)"]
  API --> JOB["JobManager 任务调度与 SSE 推送"]
  API --> DBB["DbBridge 数据库桥接 (node:sqlite)"]
  API --> THM["ThumbWorker 缩略图常驻进程"]
  JOB --> PY
  THM --> PY
  PY --> DB[("SQLite WAL 状态库 (data/curator.db)")]
  DBB --> DB
  PY --> SRC["输入照片目录 (只读)"]
  PY --> VLM["UniversalVisionClient 通用多模态客户端"]
  PY --> EXP["Safe Exporter 安全导出器 (JPEG / 原图 / JSON)"]
```

---

## AI Agent 自动化部署与工作流

```mermaid
sequenceDiagram
  actor Human as "人工复核用户"
  participant Agent as "AI Agent"
  participant CLI as "photo-scorer CLI"
  participant Engine as "Python 选片引擎"
  participant Studio as "暗房 Web 界面"

  Agent->>CLI: "doctor --json（探测 Python、GPU 与模型权重）"
  Agent->>CLI: "setup --json（按需自动安装虚拟环境与权重）"
  Agent->>CLI: "config set --stdin --json（写入目录与 API 配置）"
  Agent->>CLI: "test-api --json（可选：连通性冒烟测试）"
  Agent->>CLI: "run --stages 0,1,2,3 --events-jsonl data/run.jsonl --json"
  CLI->>Engine: "执行 Stage 0 -> 1 -> 2 -> 3"
  Engine-->>CLI: "返回漏斗汇总并写入 SQLite"
  Agent->>Studio: "启动 review --port 8765 并分享审片链接"
  Human->>Studio: "键盘 A 通过 / X 淘汰 并点击导出"
```

AI Agent 编程接入前请先阅读 [`AGENTS.md`](AGENTS.md)、[`docs/agent-contract.md`](docs/agent-contract.md) 与 [`skills/photo-scorer/SKILL.md`](skills/photo-scorer/SKILL.md)：

```sh
# 1. 检查运行环境与 GPU 就绪状态
node bin/photo-scorer.mjs doctor --json

# 2. 按需初始化运行环境与模型权重
node bin/photo-scorer.mjs setup --json

# 3. 通过 stdin JSON 写入目录、API 与导出配置
node bin/photo-scorer.mjs config set --stdin --json < my-config.json

# 4. 无头执行完整流水线并输出结构化 JSONL 事件
node bin/photo-scorer.mjs run --stages 0,1,2,3 --events-jsonl data/run.jsonl --json

# 5. 启动暗房 UI 交由用户终审，或直接通过 CLI 标记并导出
node bin/photo-scorer.mjs review --port 8765
node bin/photo-scorer.mjs export --output-dir /abs/output --mode jpeg --json
```

---

## 导出模式与安全机制

| 导出模式 | 输出内容 | 隐私与安全保护 |
|---|---|---|
| `jpeg` | 按 `maxEdge` 与 `quality` 重编码的网页 JPEG + `manifest.json` | 自动清除 EXIF 拍摄参数、GPS 等隐私元数据 |
| `copy` | 原文件无损复制 + `manifest.json` | 全程只读源目录，绝不覆写或修改原始文件 |
| `manifest` | 仅生成 `manifest.json` 元数据清单 | 零图片复制开销 |

- **输出目录防覆盖保护（`OUTPUT_INSIDE_INPUT`）**：禁止将 `export.outputDir` 设为任意输入源目录或其子目录。
- **归属清单安全清理（`--clean-stale`）**：仅通过 `.photo-scorer-export-manifest.json` 清理此前由本工具导出的陈旧图片，绝不误删用户自有文件。
- **密钥脱敏**：`config get --json` 与 `GET /api/config` 仅返回 `hasApiKey` 和 `apiKeyMasked`，不回显明文密钥。
- **本地桌面防卡顿**：在 Windows 上子进程默认降级为 `BelowNormal` 优先级并预留桌面逻辑核心。

---

## 目录结构

```text
photo-scorer/
├── bin/photo-scorer.mjs         # 统一 CLI 入口（serve / review / doctor / setup / run / export）
├── server/                      # 零外部依赖 Node.js HTTP + SSE 服务、SQLite 桥接与缩略图进程
├── engine/photo_curator/        # Python 四阶段流水线、YuNet/CLIP/LAION、通用 VLM 客户端与导出器
├── web/                         # 暗房工作室前端界面（支持中英文即时切换）
├── docs/                        # Agent Contract v1 契约文档与示意图
├── skills/photo-scorer/         # 面向 AI Agent 的标准 Skill 指南
├── tests/                       # Node HTTP 集成测试与 Python 引擎单元测试
├── AGENTS.md                    # AI Agent 操作规范
└── LICENSE                      # MIT 开源许可证
```

## 运行测试

```sh
# Node.js HTTP 服务、SSE 流水线、缩略图与导出集成测试
npm test

# Python 引擎单元测试（建议在 setup 后使用 .venv 中的 python）
python tests/engine.test.py -v
```

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
