# v1.7 — 2026-12-31

针对**「每次调研精准产出 3–4 个 2026 核心痛点」**与**「用顶会论文引言般通俗易懂的语言解释痛点」**两项核心体验需求，发布 **Suhan Paper Research（`v1.7`）**（旧版 `v1.6` 已带 `SHA256SUMS.txt` 无损归档至 `suhan-ai-toolkit/tmp/suhan-paper-research-v1.6-backup/`，门控脚本 100% 向后兼容 `v1.6` 裁决 JSON）：

- **3–4 个核心痛点数量门控（不多不少，撑起完整顶会主线）**：
  - 在 [SKILL.md](SKILL.md)、[references/painpoint_reviewer_protocol.md](references/painpoint_reviewer_protocol.md)、[references/output_template.md](references/output_template.md) 与 [scripts/research_gate.py](scripts/research_gate.py) 中固化 **3–4 个核心痛点**硬标准（`--min-core-painpoints 3 --max-core-painpoints 4`）：保留核心痛点少于 3 条则提示继续深挖 2026 论文补足，超过 4 条则提示合并/降级防故事散架，均路由至需补强/重塑而不盲目放行。
- **「顶会论文级通俗易懂解释」四步叙事与连贯引言串联段**：
  - 明确区分晦涩黑话与轻佻口水话，确立 **CVPR / ICLR / NeurIPS 优秀论文引言（Introduction）级通俗叙述**：每条痛点按「一句话大白话定位（≤35 字）→ 论文图 1 级别出错画面 → 一段连贯通俗的论文级解释（讲清 2026 现有方法进展、失效因果与实测后果，可直接改写进顶会引言）→ 2026 顶会证据与反证查新 → 中英引言立意句」书写，并在末尾附一段 **3–4 个痛点环环相扣的论文引言通俗串联段**。
  - 升级 [templates/painpoint-review-verdict.schema.json](templates/painpoint-review-verdict.schema.json)（支持 `schema_version: "1.7"` 兼容 `"1.6"`）：在 `v1.7` 强制每条痛点包含 `paper_style_explanation`（≥30 字论文级通俗解释段），并在 `top_venue_sufficiency` 强制包含 `paper_intro_motivation_zh`（≥40 字 3–4 痛点连贯论文引言串联段）。
  - 升级 [scripts/research_gate.py](scripts/research_gate.py)（`check-report` 自动检查论文级通俗解释板块与 3–4 核心痛点覆盖）、[scripts/paper_scout.py](scripts/paper_scout.py)（通俗骨架内置 3–4 痛点与论文级通俗解释占位区）、[scripts/audit_workspace_deliverables.py](scripts/audit_workspace_deliverables.py)（透传 `--min-core-painpoints` / `--max-core-painpoints`）与 59 项离线单元测试套件。

---

# v1.6 — 2026-12-31

围绕**「2026 真实可发顶会的痛点 + 2026 正式顶会论文硬支撑」「独立顶会痛点审稿人委员会（正面回答痛点够不够发顶会）」「全通俗易懂中文输出与自动化门控」**三大核心升级，发布 **Suhan Paper Research（`v1.6`）**（旧版 `v1.5` 已带 `SHA256SUMS.txt` 无损归档至 `suhan-ai-toolkit/tmp/suhan-paper-research-v1.5-backup/`）：

- **2026 真实痛点四条硬准入标准**：
  - 强制每条保留的核心痛点必须同时满足：① 默认 **≥ 2 篇经官方名录/DOI 核验的 2026 正式顶会/顶刊论文**正文实证支撑（极小众细分方向经显式举证后最低放宽为 ≥ 1 篇 2026 正式 + ≥ 1 篇 2025 正式；**0 篇 2026 正式论文一票否决**，2026 arXiv 预印本仍严格隔离在撞车预警区）；② 必经 **2026 存活反证查新**（明确回答 2026 最新 SOTA 与预印本为何仍未解决它）；③ 具备可直接写进顶会 Introduction 的科学立意（配中英立意锚点句，剔除工程 Bug 与协议限制）；④ 结合本地基线日志交叉锚定。
- **新增独立「顶会痛点审稿人委员会」终审体系**：
  - 新增 [references/painpoint_reviewer_protocol.md](references/painpoint_reviewer_protocol.md)、机读 Schema [templates/painpoint-review-verdict.schema.json](templates/painpoint-review-verdict.schema.json) 与通俗中文报告模板 [templates/painpoint-review-report-template.md](templates/painpoint-review-report-template.md)。
  - 设立 4 位独立盲态专职审稿官（2026 真实性与存活 / 顶会分量与故事天花板 / 新颖性边界与防撞车 / 可证伪与算力落地）+ 领域主席 AC，执行 **6 项一票否决硬红线** 与 **5 维百分制评分**，正面回答“调研痛点是否足以支撑发顶会”，并给出三档明确裁决、逐痛点去留、会刊档次分级与顶会 Introduction 故事线建议。
- **面向用户的通俗中文表达铁律与全面模板升级**：
  - 在 [SKILL.md](SKILL.md) 与 [references/output_template.md](references/output_template.md) 落地「人读大白话 MD」与「机读 JSON 契约」双层分离、内部标识人话翻译对照表、开篇 30 秒一页纸总览、痛点“一句话大白话 + 出错画面 + 2026 顶会证据”、术语即现即译、块级公式紧跟“大白话翻译这个公式”，禁止正文贴 `>25` 行原始 JSON 或裸露内部黑话。
- **纯标准库自动化门控脚本与完整单测套件**：
  - 新增 [scripts/research_gate.py](scripts/research_gate.py)（`evaluate-review` 确定性验真 2026 正式论文支撑、防预印本伪装、6 项硬红线与顶会充分性裁决；`check-report` 自动检查通俗度、零黑话、零超长 JSON、公式大白话翻译、必选章节与裁决对齐）。
  - 向后兼容升级 [scripts/paper_scout.py](scripts/paper_scout.py)（新增 `--anchor-year 2026`、`anchor_year_stats` 与通俗报告骨架）与 [scripts/audit_workspace_deliverables.py](scripts/audit_workspace_deliverables.py)（新增 `--check-plain-language`、`--verdict`、`--anchor-year` 一站式串联门控）。
  - 新增 [scripts/tests/test_research_v16.py](scripts/tests/test_research_v16.py) 离线纯标准库单元测试套件（55 项单测全通过，含两轮 `GPT-6.3-Astra` 只读终审全部挡上线项回归用例）。

---

# v1.5 — 2026-12-31

面向冲刺 CCF-A 顶会的原创性把关需求，发布 **Suhan Paper Research（`v1.5`）**（旧版 `v1.4` 已带 `SHA256SUMS.txt` 无损归档至 `suhan-ai-toolkit/tmp/suhan-paper-research-v1.4-backup/`）：

- **新增「原创性边界与反套壳/换基座预检」并升至 8 大审稿防拒底线**：
  - 在 [SKILL.md](SKILL.md) 第 8 步决策卡与 [references/redteam_audit_protocol.md](references/redteam_audit_protocol.md) 第 6.2 节新增第 8 道防线：要求在开题调研阶段即对**最接近强基线前作**做出 3 维本质差异矩阵（严格区分「通用训练底座」vs「真正原创机理」）、审查核心创新的**算法耦合深度**（拒绝仅靠松散辅助头或纯推理后处理冲刺 CCF-A），并强制预留**同基座公平对照**剥离基座代差，与下游 `suhan-paper-experiment v1.2` 的 `VETO_INCREMENTAL_OR_DERIVATIVE` 硬闸门 1:1 衔接。

---

# v1.4 — 2026-12-30（原 v1.0004 统一版本号格式为 vX.Y）

> 版本号规范对齐：将本 Skill 版本号由 `v1.0001–v1.0004` 统一规范为 `v1.1–v1.4`，与 `suhan-paper-writing`（`v3.4`）、`suhan-ppt-skill`（`v1.2`）、`suhan-cvpr-fig`（`v1.2`）保持一致；`paper_scout.py` 导出调研报告产物的 `v1.xxxx` 文件名版本规则维持不变。

从多轮真实顶会科研选题、跨方向融合与双路红队审查实战中沉淀出领域无关的通用工程方法，全面升级本 Skill：

- **新增 [references/redteam_audit_protocol.md](references/redteam_audit_protocol.md)**：系统固化 6 大通用方法论——① 跨方向融合的“主线继承 + 增量破局”范式；② 顶刊顶会官方名录核验与「正式主证据 vs 预印本撞车预警」双区硬隔离；③「正式顶会 + 真实可运行算法源码」双一票否决与四级源码实证法（正文级 / 目录级 / 淘汰空壳与仅数据仓库 / 预印本备查）；④ 本地复现原始日志离线定量诊断（Empirical Baseline Forensics，杜绝几何/协议误归因与修辞夸大）；⑤ 双路并发 `ask-sol --fleet --max-parallel 2` 文献红队模板（`audit-painpoints` + `audit-oss-solutions`）；⑥ 硬件可行性分阶段账本、先最小证伪后重训闸门与 CCF-B+ 7 大审稿防拒底线。
- **新增 [scripts/audit_workspace_deliverables.py](scripts/audit_workspace_deliverables.py)**：纯 Python 3 标准库零依赖交付审计脚本，一键核查正式目录下所有 `.md` 零断链、JSON/BibTeX/正文零孤儿引用以及零滞留前代版本/历史废弃文件。
- **升级 [SKILL.md](SKILL.md) 与 [references/output_template.md](references/output_template.md)**：将上述方法论无缝融入 9 步防幻觉流程与标准模板，补充“概念直觉桥梁”通俗阐释规范，并修正遗留旧名（`internal-paper-writing-v2-1` → `suhan-paper-writing`、`Sol 深度核验` → `GPT-6.3-Astra 深度核验`）。

# v1.3 — 2026-12-28（原 v1.0003）

- 对齐 `suhan-ai-team v2.5.0` 多 Astra 并发编排（`ask-sol --fleet`）与项目 `tmp/suhan-paper-research/` 自动归档规范；更新 `paper_scout.py` 归档与版本历史读取逻辑。

# v1.2 — 2026-12-14（原 v1.0002）

- 强化“最优切入小方向决策卡”必交付项与专有名词通俗释义规范，补充 `references/benchmark_skills_analysis.md` 对标分析。

# v1.1 — 2026-12-12（原 v1.0001）

- 初始发布：9 步防幻觉文献调研流程、纯标准库四源检索工具 `scripts/paper_scout.py`、1–5 大类 × 小方向动态聚类、单篇 5 项硬性证据卡与内置 VLN 21 篇精读预设库。
