---
name: suhan-paper-research
description: 普适性（领域无关）科研论文深度调研、3–4 个 2026 真实痛点硬支撑核验、顶会痛点审稿人委员会终审与全开源落地筛查技能（v1.7）。强制每次调研精准产出 3–4 个在 2026 年真实存在、由 2026 年正式顶会/顶刊论文正文实证支撑且通过 2026 存活反证查新的核心痛点（严守正式顶会与 2026 arXiv 预印本硬隔离）；内置独立「顶会痛点审稿人委员会」（4 位盲审官 + AC + 6 项一票否决硬红线 + 5 维评分 + 3–4 痛点数量门控）正面回答“调研痛点是否足以支撑发顶会”；严格执行面向用户的「顶会论文级通俗易懂中文表达铁律」（用顶会论文引言般清晰直白、外行易懂内行信服的学术通俗叙述讲清每个痛点的图 1 级场景画面、2026 失效因果与 3–4 痛点连贯串联段，人读 MD 与机读 JSON 分离、术语即现即译、公式必配大白话翻译、零裸露内部黑话与超长 JSON），配套纯标准库 `paper_scout.py`、`research_gate.py`、`audit_workspace_deliverables.py` 全链路门控与 `tmp/` 无损归档。每当用户要求调研任意科研大方向论文、挖掘 3–4 个 2026 年真实可发顶会的痛点、用论文通俗语言讲清痛点、用审稿人视角评估选题痛点够不够发顶会、做跨方向融合或顶会全开源方案筛查时触发。
---

# Suhan Paper Research（v1.7）— 3–4 个 2026 真实顶会痛点调研、论文级通俗阐释与顶会审稿充分性评判技能

版本：1.7，2026-12-31。作为 **Suhan Paper Trilogy（调研 → 实验 → 写作）** 的上游源头支柱，本 Skill 吸收 8 款科研深研框架（[references/benchmark_skills_analysis.md](references/benchmark_skills_analysis.md)）与多轮 CCF-A/B 选题实战（[references/redteam_audit_protocol.md](references/redteam_audit_protocol.md)、[references/painpoint_reviewer_protocol.md](references/painpoint_reviewer_protocol.md)），适用于**任意科研方向**（具身智能/VLN/VLA、世界模型、3DGS、多模态推理、强化学习、检测分割、系统优化等）。

> **v1.7 四大核心支柱**：
> 1. **精准聚焦 3–4 个 2026 核心痛点（不多不少，层层递进）**：每次调研必须产出 **3–4 个** 在 2026 年真实存在、互不重复、且能按因果或层次递进串成一篇完整顶会论文主线的核心痛点。不足 3 个须继续深挖 2026 顶会文献或细分失败机理补齐；超过 4 个须合并同类项或降级次要项，防止故事散架（由 `research_gate.py evaluate-review` 硬核校验 `3 <= 核心痛点数 <= 4`）。
> 2. **2026 真实痛点与 2026 正式顶会论文硬支撑**：拒绝把 2023–2024 老问题或已被 2026 最新论文解掉的“伪痛点”写进开题。每条核心痛点必须同时满足：**① 2026 正式顶会/顶刊论文正文实证支撑**（默认每条 `≥ 2` 篇经官方名录核验的 2026 正式顶会/顶刊论文；极小众细分方向须在机读裁决中显式举证并逐条点名适用痛点编号后最低 `≥ 1` 篇 2026 正式 + `≥ 1` 篇 2025 正式；**0 篇 2026 正式或未达适用篇数一票否决**，2026 arXiv 预印本仍硬隔离在撞车预警区）；**② 2026 存活反证查新**（明确回答“2026 最新 SOTA 和预印本做到哪一步了、为什么还没治好它”）；**③ 可直接写进顶会 Introduction 的科学立意**（配中英立意锚点句，剥离工程 Bug 与协议限制）。
> 3. **独立「顶会痛点审稿人委员会」终审（正面回答：调研痛点够不够发顶会？）**：在双路取证红队之后新增独立盲态审稿委员会（4 位专职审稿官 + 1 位领域主席 AC，推荐跨模型只读 `GPT-6.3-Astra high`），围绕「2026 真实性与存活」「顶会分量与故事天花板」「新颖性边界与防撞车」「可证伪与算力落地」「叙事证据完整度」五维评分并执行 **6 项一票否决硬红线** 与 **3–4 痛点数量门控**，直白给出三档结论（**足以支撑发顶会** / **方向有潜力但需补强或重塑** / **不足以发顶会建议重挖**）与会刊档次分级，由 `scripts/research_gate.py evaluate-review` 离线确定性验真。
> 4. **顶会论文级通俗易懂表达铁律（外行能看懂、内行能信服、直接可落稿引言）**：所有给用户看的 Markdown 文档（调研报告、方向决策手册、顶会痛点审稿报告）既不堆砌晦涩黑话，也不写轻佻口水话，而是采用 **CVPR / ICLR / NeurIPS 优秀论文 Introduction（引言）般的学术通俗叙述风格**——每条痛点按 **「一句话大白话定位（≤35 字）→ 论文图 1 级别的出错画面 → 一段连贯通俗的论文级解释（讲清 2026 现有方法做了什么、为何在这失效、带来什么后果，可直接改写进顶会引言）→ 2026 顶会实证与反证 → 中英引言立意句」** 呈现，并附一段将 **3–4 个痛点环环相扣串起来的完整论文引言通俗故事段**；专业词即现即译、核心公式紧跟“大白话翻译这个公式”、正文严禁贴 `>25` 行原始 JSON 或裸露内部状态码/字段名，交付前由 `scripts/research_gate.py check-report` 自动把关。

---

## 一、面向用户的通俗表达铁律（Plain-Language Iron Rule）

本 Skill 严格实行 **「人读大白话 Markdown」与「机读 JSON 契约」双层分离**（与下游 `suhan-paper-experiment v1.3` 一致）：

| 文档层级 | 典型文件 | 读者 | 强制表达规范 |
| :--- | :--- | :---: | :--- |
| **人读文档（论文级通俗中文）** | `survey_report_v1.xxxx.md`、`focus_direction_brief_v1.xxxx.md`（或 `选定方向精读与痛点解析手册_v1.xxxx.md`）、`painpoint_review_report_v1.xxxx.md` | 研究者 / 导师 | ① 全程采用**顶会论文引言般的通俗易懂中文**（逻辑严密却一看就懂，既无黑话堆砌也无轻佻口水话）；② 开篇先给 30 秒一页纸总览；③ 聚焦 **3–4 个核心痛点**，每条必写「一句话大白话（≤35 字）+ 论文图 1 级出错画面 + 连贯论文级通俗解释段 + 2026 顶会表号实证」，并在末尾提供把 3–4 个痛点连成一体的论文引言通俗串联段；④ 首次出现专业词/缩写当场解释，块级公式 `$$...$$` 下方紧跟“大白话翻译这个公式：……”；⑤ **禁止**贴 `>25` 行原始 JSON，**禁止**正文/标题裸露内部枚举与字段名 |
| **机读契约（严格 Schema）** | `papers_v1.xxxx.json`、`painpoint_review_verdict_v1.xxxx.json`、`references_v1.xxxx.bib` | Python 门控脚本与下游实验/写作 Skill | 严格遵循 [templates/painpoint-review-verdict.schema.json](templates/painpoint-review-verdict.schema.json) 字段、枚举与精确 URL/表号溯源 |

### 内部机读标识 → 面向用户“人话”翻译对照表

撰写面向用户的任何 `.md` 文档时，**正文和标题严禁裸露左侧内部标识**，必须翻译为右侧通俗中文（如需列机读路径或字段映射，仅允许放进文末 `## 附录：技术对照` 小节）：

| 内部机读标识（正文与标题禁止裸露） | 面向用户的规范“人话”表达 |
| :--- | :--- |
| `READY_FOR_TOP_VENUE` | **足以支撑发顶会，建议直接进入实验阶段** |
| `NEEDS_REFRAMING_OR_EVIDENCE` | **方向有潜力，但当前痛点/2026 证据还不够扎实，补强或重述主线后再定题** |
| `INSUFFICIENT_FOR_TOP_VENUE` | **当前痛点分量不足以支撑发顶会，建议打回重挖或切换切入方向** |
| `CCF_A_TOP_VENUE` / `CCF_B_OR_DOMAIN_TOP` / `NOT_READY_FOR_TOP_VENUE` | **够冲 CCF-A 顶会或顶刊** / **更适合 CCF-B 或领域顶会** / **暂未达到顶会门槛** |
| `KEEP_CORE` / `DOWNGRADE_OR_MERGE` / `DROP` | **保留为核心主痛点（顶会级）** / **降级为次痛点或合并** / **淘汰（已过时、分量不够或缺 2026 支撑）** |
| `VETO_NO_2026_FORMAL_SUPPORT` | **硬红线拦截：缺少 2026 正式顶会/顶刊论文支撑** |
| `VETO_SOLVED_OR_SCOOPED_IN_2026` | **硬红线拦截：该痛点在 2026 年已被解决或高度撞车** |
| `VETO_INSUFFICIENT_TOP_VENUE_SIGNIFICANCE` | **硬红线拦截：痛点分量过轻或属工程瑕疵，撑不起顶会** |
| `VETO_DISCONNECTED_PAINPOINTS` | **硬红线拦截：多条痛点彼此割裂，串不成一根完整顶会主线故事** |
| `VETO_DERIVATIVE_OR_BACKBONE_SWAP` | **硬红线拦截：高度疑似换新基座套壳或纯开源模块拼装** |
| `VETO_NO_FEASIBLE_OSS_OR_COMPUTE` | **硬红线拦截：缺少真实可用开源底座或当前显卡算力完全不可行** |
| `R1_2026_freshness` / `R2_top_venue_significance` / `R3_novelty_anti_scoop` / `R4_feasibility_falsifiability` | **2026 真实性与存活审查官** / **顶会分量与故事天花板审查官** / **新颖性边界与防撞车审查官** / **可证伪性与算力落地审查官** |
| `paper_style_explanation` / `paper_intro_motivation_zh` | **论文级通俗解释段（单条痛点为何在 2026 年仍失效）** / **把 3–4 个痛点串成顶会引言的通俗动机段** |
| `audit-painpoints` / `audit-oss-solutions` | **痛点与 2026 证据红队核验** / **开源源码逐仓一票否决核验** |

---

## 二、10 步标准化防幻觉调研、2026 痛点核验与顶会审稿闭环

每次接到用户的科研调研、2026 痛点挖掘、跨方向融合或选题顶会充分性审查需求，依次执行以下 10 步（不跳步、不编造）：

1. **确定范围、主线继承与 2026 锚点**：
   - 明确研究大方向、目标档次（默认按 **CCF-A 顶会/顶刊**标准严审，同时输出分档建议，可按用户指定调整）、硬件算力与仿真/真机约束，并锁定 **2026 锚定年份**（优先扫描 2026 全年顶会/顶刊 + 2024–2025 经典强基线）；若命中领域预设（如 VLN 21 篇偏数学化前沿库 [references/presets/vln_frontier_papers.md](references/presets/vln_frontier_papers.md)）一并加载。
   - **既有资产优先继承**：若工作区已有前期调研报告、痛点手册或本地基线复现日志，先完整读取继承，再按 2026 最新格局做增量更新与红队重校准。
2. **多源快速召回（引擎 1：`scripts/paper_scout.py`）**：
   运行内置纯 Python 3 标准库四源检索工具（arXiv + OpenAlex + Semantic Scholar + Crossref，零第三方依赖，新增 `--anchor-year 2026` 统计与通俗报告骨架）：
   ```bash
   python3 scripts/paper_scout.py \
     --topic "<用户研究大方向>" \
     --since 2024 \
     --anchor-year 2026 \
     --top 25 \
     --sources arxiv,openalex,s2,crossref \
     --format all \
     --out ./paper_survey_outputs
   ```
   - 可通过 `--taxonomy <taxonomy.json>` 传入 1–5 大类 × 小方向规则；
   - 自动按 `v1.0001`、`v1.0002`…（`--bump major` 升为 `v2.0000`）导出 `survey_report_v1.xxxx.md`、`papers_v1.xxxx.json`（含 `anchor_year_stats`）、`references_v1.xxxx.bib`，并将前代版本产物无损归档移入项目 `tmp/suhan-paper-research/`。
3. **版本对齐与「2026 正式顶会/顶刊 vs 2026 预印本」硬隔离**：
   - 优先按 `DOI` / `arXiv ID` / 规范化标题对齐；
   - **正式录用官方核查**：严禁轻信飞书/Awesome 列表或作者自标会议标签；凡作为 2026 主痛点支撑或正式方案的论文，必须经 CVF OpenAccess、OpenReview、PMLR、ACL Anthology、AAAI OJS、NeurIPS/ECCV Accepted Papers、IEEE Xplore / 出版商 DOI 独立核验并附官方出处 URL。
   - **双区硬隔离**：未获官方证实的 `2026 arXiv preprint` **严禁**充当 2026 正式顶会痛点支撑，一律单列于「2026 最新预印本撞车预警与备查区」（专门用来排查是否已被抢发或被解决）。
4. **深度原文取证与双路并发红队审查（引擎 2：`suhan-ai-team` 的 GPT-6.3-Astra `high`）**：
   - **单路轻量核验**：补齐 2026 正式录用出处、源码、数据集与原文 Introduction/Limitations 证据，调用 `ask-sol --research --effort high --caller suhan-paper-research --json <project_dir>`；
   - **双路并发红队审查（推荐标准动作）**：按 [references/redteam_audit_protocol.md](references/redteam_audit_protocol.md) 用 `ask-sol --fleet --max-parallel 2` 并行派发两路只读正交 Astra (`high`)（提示词经 `gpt-prompt-architect` 编译）：
     - **路 1（痛点与 2026 证据红队）**：逐篇核验 2026 正式顶会/顶刊录用状态、执行 **2026 存活反证查新**（查 2026 顶会与最新预印本是否已解该痛点）、剔除预印本撑腰与过时老痛点，并结合本地基线日志做逐样本离线定量诊断；
     - **路 2（开源源码逐仓一票否决审计）**：严禁仅凭 HTTP 200 或项目主页放行，逐仓静态核查真实核心 `.py/.cpp` 源文件，输出入选表、淘汰名单与精确到文件/函数的最小参考实现蓝图。
5. **1–5 大类 → 小方向动态聚类**：
   - 按单一主轴（默认“解决的核心技术瓶颈”）聚为 **1–5 个大类**，每类拆 **2–4 个细分小方向**；每篇论文只有 **1 个主归属**（跨路线用次标签），用通俗易懂的语言讲清每条技术路线“在干什么、卡在哪”。
6. **单篇 5 项硬性证据卡 + 通俗化模块解析 + 复现雷达**：
   - 每篇论文必须逐项列出 **5 项硬性信息**（完整模板见 [references/output_template.md](references/output_template.md)）：① 论文官方/PDF 链接（明确标注是否 `2026 正式顶会/顶刊`）；② GitHub 源码链接与实证等级；③ 数据集官方链接；④ 通俗精炼中文摘要（含精确表号与关键定量结果）；⑤ 原文提到的全部创新点（区分 `原文 Introduction 核验` vs `仅摘要初提`）。
   - 若涉及核心数学公式解析，**每段块级公式 `$$...$$` 下方必须紧跟“大白话翻译这个公式：……”**，同时给出推理复跑与从头训练门槛评级。
7. **技术演进脉络 + 本地复现定量反证 + 2026 真实顶会痛点四条硬标准与硬件账本**：
   - 用 Mermaid 演进图梳理前序瓶颈 → 2026 机制演进（实线表直接继承，虚线表机制并行）；
   - **本地基线日志离线取证**：若工作区有基线评测日志（如 `records_*.jsonl`、`metrics.csv`），离线逐样本拆解可控失败池，彻底排除几何/协议硬不可达与代码 Bug 误归因；
   - **精准提炼 3–4 个「2026 真实可发顶会痛点」（数量与质量五条硬标准缺一不可）**：
     1. **3–4 个精准数量与递进结构**：最终保留的核心痛点必须刚好控制在 **3–4 个**（少于 3 个须继续深挖 2026 文献补足维度，多于 4 个须合并或降级防故事散架），且 3–4 个痛点之间必须有清晰的因果/层次递进关系，能自然串成一篇顶会论文的完整动机主线；
     2. **2026 正式顶会/顶刊论文硬支撑**：每条核心痛点默认需 **≥ 2 篇经官方核验的 2026 正式顶会/顶刊论文**正文实证（精确到 Limitations / Failure Analysis / 实验表号与具体掉点数据，不含非顶会 `Other`、Workshop 或在审稿）；极小众细分方向须在机读裁决中显式举证并逐条点名适用痛点编号（严禁一条举证让其他痛点搭便车），最低放宽为 **≥ 1 篇 2026 正式 + ≥ 1 篇 2025 正式**；**0 篇 2026 正式或未达适用篇数一律触发硬红线一票否决**；
     3. **2026 存活反证查新**：明确写清 2026 全年最新 SOTA 与最新 arXiv 预印本已做到哪一步、为何至今依然没有彻底解决该痛点；已被解决者直接淘汰或收窄边界；
     4. **可写进顶会 Introduction 的科学立意**：直指领域共性科学瓶颈而非单一仓库小 Bug，并附 1 句可直接改写进顶会 Introduction 的中英立意锚点句；
     5. **顶会论文级通俗易懂解释**：每条痛点必须按 **「一句话大白话定位（≤35 字）→ 论文图 1 级别的出错画面 → 连贯论文级通俗解释段（用像 CVPR/ICLR 优秀论文引言那样平实流畅、外行易懂内行信服的学术中文，讲清 2026 方法的进展、失效机理与实测后果，直接可落稿论文引言）」** 展开，并在 3–4 条痛点之后附一段 **“3–4 痛点论文引言通俗串联段”**；
   - **硬件可行性分阶段账本与算力红线**：按用户单卡物理安全水位（总显存减 2–3 GiB）列清各阶段显存/耗时与算力禁入红线。
8. **独立「顶会痛点审稿人委员会」终审（核心新增 · 正面回答“痛点够不够发顶会？”）**：
   - 详参 [references/painpoint_reviewer_protocol.md](references/painpoint_reviewer_protocol.md)！在定稿交付前，启动独立盲态审稿委员会（推荐跨模型只读 `ask-sol --review --effort high --ephemeral --caller suhan-paper-research`），由 **4 位专职审稿官**（2026 真实性与存活 / 顶会分量与故事天花板 / 新颖性边界与防撞车 / 可证伪与算力落地）独立评议，再由 **领域主席 AC** 执行 **6 项一票否决硬红线** 与 **5 维百分制评分**，正面回答：**“这些调研出来的痛点，到底足不足以支撑发一篇目标顶会？”**
   - 双层输出：
     - **人读版**：按 [templates/painpoint-review-report-template.md](templates/painpoint-review-report-template.md) 输出全程大白话中文的《顶会痛点审稿评估报告》（`painpoint_review_report_v1.xxxx.md`），并将核心结论嵌入主调研报告顶部与审稿专节；
     - **机读版**：按 [templates/painpoint-review-verdict.schema.json](templates/painpoint-review-verdict.schema.json) 输出 `painpoint_review_verdict_v1.xxxx.json`，立即运行确定性门控验真：
       ```bash
       python3 scripts/research_gate.py evaluate-review \
         --verdict "<painpoint_review_verdict_v1.xxxx.json>" \
         --papers-json "<papers_v1.xxxx.json>" \
         --anchor-year 2026 \
         --min-2026-formal 2 \
         --min-core-painpoints 3 --max-core-painpoints 4 \
         --json
       ```
   - **闭环流转**：仅当保留核心痛点数落在 **3–4 个**、0 项硬红线、总分 `>= 80`（CCF-A 严格线 `--strict-ccf-a` 为 `>= 85`）、5 维均 `>= 7.0` 且 `sufficient_for_top_venue == true` 时放行进入实验阶段；若判为“需补强/重塑”或“不足以发顶会”，必须如实向用户亮明短板并按审稿意见补查 2026 文献、补齐/合并至 3–4 个痛点或切换细分切口，**绝不粉饰放行**。
9. **最优切入小方向决策卡（全程通俗中文，直连开题与下游实验）**：
   - 在主报告或独立手册（`选定方向精读与痛点解析手册_v1.xxxx.md` / `focus_direction_brief_v1.xxxx.md`）中交付：① 30 秒一页纸人话总览；② 锁定细分小方向与通俗直觉讲解；③ 3–4 个通过审稿委员会保留的 **2026 顶会核心痛点**；④ 痛点 → 正式顶会全开源参考方案映射表（含淘汰名单与 2026 预印本预警硬隔离区）；⑤ 审稿人 8 大高频拒稿防线与原创性边界预检（3 维差异矩阵 + 耦合深度 + 同基座对照底线）；⑥ 精选必精读论文清单（优先 2026 顶会核心论文）。
10. **交付前全链路自动化门控与 `tmp/` 无损归档**：
    - 新版本产物校验通过后，所有被替代的旧版报告、BibTeX、JSON、审稿记录与废弃文件**一律无损移入 `<project>/tmp/suhan-paper-research/`**（严禁永久删除，也不进系统废纸篓），并更新项目索引 `README.md`。
    - **交付前必须运行两道纯标准库确定性门控（均退出码 `0` 才交付）**：
      ```bash
      # 1. 通俗易懂可读性、公式白话翻译、必选章节与审稿裁决对齐检查
      python3 scripts/research_gate.py check-report \
        --report "<survey_report_or_brief_v1.xxxx.md>" \
        --verdict "<painpoint_review_verdict_v1.xxxx.json>" \
        --papers-json "<papers_v1.xxxx.json>" \
        --anchor-year 2026 --json

      # 2. 一站式工作区交付审计（零断链 + 零孤儿引用 + 零旧版残留 + 串联通俗度与审稿门控）
      python3 scripts/audit_workspace_deliverables.py \
        --project-dir "<项目正式目录>" \
        --papers-json "<papers_v1.xxxx.json>" \
        --bib "<references_v1.xxxx.bib>" \
        --verdict "<painpoint_review_verdict_v1.xxxx.json>" \
        --check-plain-language \
        --anchor-year 2026 --json
      ```
    - 最终向用户汇报时先用人话讲清结论：2026 正式顶会纳入数 vs 预印本数、保留的 2026 核心痛点数、**审稿人委员会裁决（够不够发顶会 & 适合什么档次）**、自动化审计与 `tmp/` 归档清单。

---

## 三、与其他独立 Skill 的解耦联动

本 Skill 保持完全独立，仅通过标准文件契约与 CLI 参数与其他组件按需联动：
- **向上/横向联动 `suhan-ai-team` (`ask-sol v2.5.0`)**：用 `--fleet --max-parallel 2` 并发双路红队核验 2026 录用与源码，用 `--review --effort high --ephemeral` 驱动异构跨模型执行独立「顶会痛点审稿人委员会」终审。
- **向下联动 `suhan-paper-experiment`（`v1.3`，论文三部曲中游）**：本 Skill 导出的通俗中文调研报告/决策手册、`papers_v1.xxxx.json`、通过顶会审稿终审的 `painpoint_review_verdict_v1.xxxx.json`、2026 痛点与双一票否决参考底座可直接导入 `experiment_charter.json`，驱动原创自研模块设计、数学解释、痛点可视化与完整全量训练闭环。
- **向下联动 `suhan-paper-writing`（`v3.4`）**：导出的 `references_v1.xxxx.bib`、`papers_v1.xxxx.json`、2026 痛点中英 Introduction 立意锚点句与 8 大审稿防拒实验底线可直接输入撰写 Introduction、Related Work 与全量 Google Scholar 引文核验。
- **向下联动 `suhan-ppt-skill`（`v1.2`） / `suhan-cvpr-fig`（`v1.2`）**：通俗化 2026 痛点表、演进脉络与审稿故事线可直接转为组会定题汇报 PPTX 与顶会级论文主图蓝图。
